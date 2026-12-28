"""The fixes of 0.5.1, one section for each: a server that takes a burst and can say what it did, a tune that
shows progress, an unsure result that explains itself, eval on columns with other names, one maths thread for
the batch commands, a tuned model that warns when asked something else, and clearer messages."""
import http.client
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import warnings

import pytest

import sparrow_decider
from sparrow_decider import Decider, choose, cli, connect, score, tuning, yes_no
from sparrow_decider import evaluate as ev
from sparrow_decider.server import BACKLOG, Server, make_server

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from labelled_rows import ANSWERS, QUESTION, rows, write_csv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = [sys.executable, "-m", "sparrow_decider.cli"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("SPARROW_", "_SPARROW_"))}
TEXTS, LABELS = [t for t, _ in rows()], [lb for _, lb in rows()]
TEAMS = {"billing": "charges, refunds", "travel": "flights, hotels"}
UNSURE = ("please add bulk edit for tags", "Which queue?",
          {"billing": "invoices and charges", "feature_request": "asking for a new feature", "bug": "something is broken"})
BODY = json.dumps({"state": "SECRET-TEXT I was charged twice", "questions": {
    "team": {"type": "choice", "instructions": "Which team?", "criteria": TEAMS}}})


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def run(*args, env=None, **kw):
    return subprocess.run([*CLI, *args], capture_output=True, text=True, timeout=180, env={**ENV, **(env or {})}, **kw)


def call(port, method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request(method, path, body, {"content-type": "application/json"} if body else {})
    r = c.getresponse()
    out = r.status, r.getheader("content-type"), r.read().decode()
    c.close()
    return out


@pytest.fixture()
def served(request):
    """A server in this process -> its port. `request.param` holds make_server's options."""
    srv = make_server(Decider.load(), port=0, **getattr(request, "param", {}))
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


# ---- 1. serve: a burst of connections, an access log, counts, a documented health check ----------------------

def test_the_listen_backlog_is_128_and_a_burst_of_50_connections_is_answered(served):
    assert Server.request_queue_size == BACKLOG == 128, "the standard library's 5 reset about half of 50 connections"
    results, gate = [], threading.Barrier(50)

    def one():
        gate.wait()
        try:
            results.append(call(served.server_port, "POST", "/v1/systemone", BODY)[0])
        except OSError as e:
            results.append(repr(e))

    threads = [threading.Thread(target=one) for _ in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert results == [200] * 50, [r for r in results if r != 200]


def test_the_server_is_silent_unless_the_access_log_is_asked_for(served, capfd):
    assert call(served.server_port, "POST", "/v1/systemone", BODY)[0] == 200
    assert capfd.readouterr().err == ""


@pytest.mark.parametrize("served", [{"access_log": True}], indirect=True)
def test_the_access_log_has_one_line_for_each_request_and_never_the_text(served, capfd):
    port = served.server_port
    assert call(port, "POST", "/v1/systemone", BODY)[0] == 200
    assert call(port, "GET", "/health")[0] == 200
    assert call(port, "POST", "/v1/systemone", "{nope")[0] == 400
    assert call(port, "GET", "/nope?token=SECRET-QUERY")[0] == 404
    lines = []
    for _ in range(200):                                       # a line is written just after its answer is sent
        lines += capfd.readouterr().err.splitlines()
        if len(lines) >= 4:
            break
        time.sleep(0.01)
    assert len(lines) == 4, lines
    shape = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4} 127\.0\.0\.1 (GET|POST) /\S* \d{3} \d+ \d+\.\dms")
    assert all(shape.fullmatch(x) for x in lines), lines
    assert [x.split()[2:5] for x in lines] == [["POST", "/v1/systemone", "200"], ["GET", "/health", "200"],
                                               ["POST", "/v1/systemone", "400"], ["GET", "/nope", "404"]]
    assert "SECRET" not in "\n".join(lines), "neither the text that was sent nor a query string is logged"


def test_metrics_count_requests_by_status(served):
    port = served.server_port
    call(port, "POST", "/v1/systemone", BODY)
    call(port, "POST", "/v1/systemone", BODY)
    call(port, "GET", "/nope")
    for _ in range(200):                                       # a request is counted just after its answer is sent
        if served.stats.by_status == {200: 2, 404: 1}:
            break
        time.sleep(0.01)
    assert served.stats.by_status == {200: 2, 404: 1}
    status, kind, text = call(port, "GET", "/metrics")
    assert status == 200 and kind.startswith("text/plain")
    assert 'sparrow_decider_requests_total{status="200"} 2' in text and 'sparrow_decider_requests_total{status="404"} 1' in text
    assert f'sparrow_decider_info{{version="{sparrow_decider.__version__}",model="sparrow-nano-general-v1.1"}} 1' in text
    assert re.search(r"^sparrow_decider_request_seconds_sum \d+\.\d+$", text, re.M)
    assert re.search(r"^sparrow_decider_uptime_seconds \d+\.\d+$", text, re.M)
    assert "SECRET" not in text


@pytest.mark.parametrize("method", ["PUT", "DELETE", "PATCH", "OPTIONS", "TRACE"])
def test_other_methods_get_a_json_error_not_an_html_page(served, method):
    status, kind, text = call(served.server_port, method, "/v1/systemone", BODY)
    assert status == 405 and kind == "application/json"
    assert json.loads(text)["error"]["code"] == "method_not_allowed" and "GET /health" in text


def test_a_405_names_the_methods_that_work_and_head_gets_one_with_no_body(served):
    c = http.client.HTTPConnection("127.0.0.1", served.server_port, timeout=10)
    c.request("PUT", "/health")
    r = c.getresponse()
    r.read()
    assert r.status == 405 and r.getheader("allow") == "GET, POST"
    c.close()
    c = http.client.HTTPConnection("127.0.0.1", served.server_port, timeout=10)
    c.request("HEAD", "/health")
    r = c.getresponse()
    assert r.status == 405 and r.getheader("content-type") == "application/json" and r.read() == b""
    c.close()
    assert served.stats.by_status == {405: 2}


def test_serve_access_log_from_the_command_and_one_process(tmp_path):
    p = subprocess.Popen([*CLI, "serve", "--port", "0", "--access-log"], stderr=subprocess.PIPE, text=True, env=ENV,
                         preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    try:
        port = int(re.search(r"http://127\.0\.0\.1:(\d+)", p.stderr.readline())[1])
        assert json.loads(call(port, "GET", "/health")[2])["status"] == "ok"
        assert re.search(r" 127\.0\.0\.1 GET /health 200 \d+ ", p.stderr.readline())
    finally:
        p.send_signal(signal.SIGINT)         # the process that was started is the server itself: no child is left behind
    assert p.wait(10) == 130
    with pytest.raises(OSError):
        call(port, "GET", "/health")


def test_health_metrics_and_the_service_guide_are_documented():
    help_text = run("serve", "--help").stdout
    for route in ("GET  /health", "GET  /metrics", "POST /v1/systemone", "--access-log"):
        assert route in help_text
    guide = read("docs", "guides", "run-as-a-service.md")
    for word in ("/health", "/metrics", "--access-log", "[Unit]", "ExecStart=", "FROM python:", "HEALTHCHECK", "no sign-in",
                 "no TLS", "proxy"):
        assert word.lower() in guide.lower(), word
    assert "/health" in read("README.md") and "/health" in read("docs", "quickstart", "python.md")
    assert "guides/run-as-a-service.md" in read("docs", "README.md")


# ---- 2. tune says what it is doing -------------------------------------------------------------------------------

def test_tune_prints_a_line_for_each_pass_on_stderr_and_json_stays_clean(tmp_path):
    f = tmp_path / "t.csv"
    write_csv(f)
    r = run("tune", str(f), "--out", str(tmp_path / "a.sparrow"), "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["after"]["right"] >= 0          # stdout is the report and nothing else
    lines = [x for x in r.stderr.splitlines() if x.startswith("tuning:")]
    assert lines[0].startswith("tuning: 80 rows, 4 answers, 6 passes")
    assert [x.split(" done")[0] for x in lines[1:]] == [f"tuning: pass {k} of 6" for k in range(1, 7)]
    assert all(re.search(r"\d+ s so far$", x) for x in lines[1:])
    quiet = run("tune", str(f), "--out", str(tmp_path / "b.sparrow"), "--quiet")
    assert quiet.returncode == 0 and "tuning:" not in quiet.stderr and "Saved:" in quiet.stdout


def test_tune_help_says_how_long_it_takes():
    text = run("tune", "--help").stdout
    assert "How long it takes" in text and "--quiet" in text and "seconds" in text
    assert "how long" in read("docs", "guides", "your-own-data.md").lower()


# ---- 3. an unsure result explains itself -------------------------------------------------------------------------

def test_printing_an_unsure_result_says_why_value_is_none_and_what_to_use():
    r = choose(*UNSURE)
    assert r.value is None and r.min_probability == 0.6
    text = str(r)
    assert text.splitlines()[0] == repr(r), "the first line is the result as before"
    assert "0.5305 is below the cut-off 0.6" in text and "value is None" in text
    assert ".best" in text and ".or_else(" in text and "min_probability=0" in text
    with pytest.raises(TypeError):
        f"{r.value:.2f}"                                      # the crash of a first script; print(r) now explains it
    for unsure in (yes_no("hmm", "Is the user upset?"), score("hmm", "How urgent?", ["can wait", "today", "now"], min_probability=0.99)):
        assert unsure.unsure and "value is None" in str(unsure) and f"cut-off {unsure.min_probability:g}" in str(unsure)


def test_a_sure_result_and_every_repr_are_as_before():
    sure = choose("I was charged twice", "Which team?", TEAMS)
    assert str(sure) == repr(sure) and "\n" not in str(sure) and "min_probability" not in repr(sure)
    assert sure.min_probability == 0.7
    assert repr(choose(*UNSURE)).startswith("Choice(value=None, probability=0.5305, best='feature_request', unsure=True, probabilities={")
    assert choose(*UNSURE) == choose(*UNSURE, min_probability=0.9), "the cut-off is not part of the answer when two results are compared"
    assert sparrow_decider.Choice("a", 0.9, "a", False, {"a": 0.9, "b": 0.1}).min_probability is None       # built as in 0.5.0


def test_the_default_cutoff_is_where_a_first_reader_looks():
    top = run("--help").stdout
    assert "default cut-off" in top and "r.value is None" in top and "r.best" in top
    first_example = read("README.md").split("```python")[1].split("```")[0]
    assert "None" in first_example and "cut-off" in first_example
    guide_example = read("docs", "quickstart", "python.md").split("## Ask one question")[1].split("```")[1]
    assert "None" in guide_example and "cut-off" in guide_example
    for cls in (sparrow_decider.Choice, sparrow_decider.YesNo, sparrow_decider.Score):
        assert "None" in cls.__doc__ and "cut-off" in cls.__doc__
    assert "print(r)" in read("docs", "quickstart", "python.md")


def test_a_cutoff_that_is_not_a_number_is_a_clear_error():
    for bad in ("x", True, [0.5], float("nan")):
        with pytest.raises(ValueError, match="min_probability must be a number between 0 and 1"):
            choose("hi", "Which team?", TEAMS, min_probability=bad)


# ---- 4. eval and tune on columns with other names ----------------------------------------------------------------

def test_eval_reads_columns_named_by_the_flags(tmp_path):
    f, plain = tmp_path / "mail.csv", tmp_path / "plain.csv"
    write_csv(plain)
    write_csv(f, [(lb, "x", t) for t, lb in rows()], header=("Bucket", "id", "Body"))
    opts = [x for k, v in ANSWERS.items() for x in ("-o", f"{k}={v}")]
    want = json.loads(run("eval", str(plain), *opts, "--json").stdout)
    got = run("eval", str(f), *opts, "--json", "--text-column", "body", "--label-column", "bucket")
    assert got.returncode == 0, got.stderr
    got = json.loads(got.stdout)
    assert got["always_answering"] == want["always_answering"] and got["rows"] == 80


def test_a_file_with_other_column_names_is_told_which_columns_it_has_and_which_flags_to_use(tmp_path):
    f = tmp_path / "mail.csv"
    write_csv(f, [(t, lb) for t, lb in rows()], header=("body", "bucket"))
    r = run("eval", str(f))
    assert r.returncode == 2 and "Its first row is: body, bucket" in r.stderr
    assert "--text-column NAME and --label-column NAME" in r.stderr and "Traceback" not in r.stderr
    half = run("eval", str(f), "--text-column", "body")
    assert half.returncode == 2 and "--label-column NAME" in half.stderr and "--text-column NAME" not in half.stderr
    wrong = run("eval", str(f), "--text-column", "nope", "--label-column", "bucket")
    assert wrong.returncode == 2 and "has no column called 'nope' (--text-column). Its columns are: body, bucket" in wrong.stderr
    same = run("eval", str(f), "--text-column", "body", "--label-column", "body")
    assert same.returncode == 2 and "cannot be the same column" in same.stderr


def test_notes_above_the_header_row_are_skipped_and_row_numbers_stay_those_of_the_file(tmp_path):
    f = tmp_path / "notes.csv"
    f.write_text("# exported on Monday\n# vendor mail\ntext,label\nI was charged twice,billing\n,billing\nWhere is my parcel,shipping\n")
    texts, labels, left = ev.read_rows(f)
    assert texts == ["I was charged twice", "Where is my parcel"] and labels == ["billing", "shipping"]
    assert left == {"no_text": 1, "no_label": 0, "row_numbers": [4, 6]}
    only = tmp_path / "only.csv"
    only.write_text("# nothing else\n")
    with pytest.raises(ValueError, match="needs a header row"):
        ev.read_rows(only)


def test_tune_takes_the_column_flags_too(tmp_path):
    f = tmp_path / "mail.csv"
    write_csv(f, header=("body", "bucket"))
    r = run("tune", str(f), "--out", str(tmp_path / "m.sparrow"), "--text-column", "body", "--label-column", "bucket", "--quiet")
    assert r.returncode == 0 and "80 with a text and a label" in r.stdout, r.stderr


def test_a_missing_file_is_named_in_plain_words(tmp_path):
    r = run("eval", str(tmp_path / "gone.csv"))
    assert r.returncode == 2 and "there is no file at" in r.stderr and "Errno" not in r.stderr
    with pytest.raises(FileNotFoundError):
        ev.read_rows(tmp_path / "gone.csv")


# ---- 5. maths threads ----------------------------------------------------------------------------------------------

def test_eval_tune_and_serve_start_with_one_maths_thread_unless_the_user_set_a_limit():
    for cmd in ("eval", "tune", "serve"):
        env = cli.one_thread_env(cmd, {"HOME": "/h"})
        assert env["HOME"] == "/h" and all(env[v] == "1" for v in sparrow_decider.THREAD_VARS)
        assert cli.one_thread_env(cmd, {"OMP_NUM_THREADS": "8"}) is None, "a limit the user set is kept"
        assert cli.one_thread_env(cmd, {"OPENBLAS_NUM_THREADS": "4"}) is None
    for cmd in ("ask", "demo", "doctor", "models", "mcp", "bench"):
        assert cli.one_thread_env(cmd, {}) is None


def test_the_command_starts_itself_again_with_the_limit(monkeypatch, tmp_path):
    for v in sparrow_decider.THREAD_VARS:
        monkeypatch.delenv(v, raising=False)
    seen = {}

    def execve(program, args, env):
        seen.update(program=program, args=args, env=env)
        raise SystemExit(0)

    monkeypatch.setattr(os, "execve", execve)
    # python -W error -X dev -m sparrow_decider eval ...: the same interpreter, flags and arguments again
    main_py = os.path.join(os.path.dirname(cli.__file__), "__main__.py")
    monkeypatch.setattr(sys, "argv", [main_py, "eval", "rows.csv", "--json"])
    monkeypatch.setattr(sys, "orig_argv", ["python", "-W", "error", "-X", "dev", "-m", "sparrow_decider", "eval", "rows.csv", "--json"])
    with pytest.raises(SystemExit):
        cli.command()
    assert seen["program"] == sys.executable
    assert seen["args"] == [sys.executable, "-W", "error", "-X", "dev", "-m", "sparrow_decider", "eval", "rows.csv", "--json"]
    assert seen["env"]["OPENBLAS_NUM_THREADS"] == "1" and seen["env"]["OMP_NUM_THREADS"] == "1"
    # the installed script: that file itself is started, so the process keeps the name sparrow-decider
    script = tmp_path / "sparrow-decider"
    script.write_text("#!/bin/sh\n")
    script.chmod(0o755)
    seen.clear()
    monkeypatch.setattr(sys, "argv", [str(script), "serve", "--port", "0"])
    monkeypatch.setattr(sys, "orig_argv", [sys.executable, str(script), "serve", "--port", "0"])
    with pytest.raises(SystemExit):
        cli.command()
    if os.name == "posix":
        assert seen["program"] == str(script) and seen["args"] == [str(script), "serve", "--port", "0"]
    assert "-c" not in seen["args"]
    seen.clear()
    monkeypatch.setenv("OPENBLAS_NUM_THREADS", "4")
    monkeypatch.setattr(sys, "argv", ["sparrow-decider", "eval", str(tmp_path / "gone.csv")])
    assert cli.command() == 2 and not seen, "with a limit set the command runs in this process"
    seen.clear()
    monkeypatch.delenv("OPENBLAS_NUM_THREADS")
    assert cli.main(["eval", str(tmp_path / "gone.csv")]) == 2 and not seen, "a program that calls main([...]) is never replaced"
    assert cli.main() == 2 and not seen, "nor is a program that sets sys.argv and calls main()"


def test_a_program_that_calls_main_keeps_running_after_it(tmp_path):
    """0.5.1's first build replaced the caller: the lines after main(), its finally blocks and its exit handlers
    never ran. They ran on 0.5.0."""
    f = tmp_path / "t.csv"
    write_csv(f)
    code = ("import atexit, sys\n"
            "atexit.register(lambda: print('exit handler ran', file=sys.stderr))\n"
            f"sys.argv = ['x', 'eval', {str(f)!r}, '--json']\n"
            "from sparrow_decider.cli import main\n"
            "try:\n    rc = main()\nfinally:\n    print('finally ran', file=sys.stderr)\n"
            "print('after main', rc, file=sys.stderr)\n")
    bare = {k: v for k, v in ENV.items() if k not in sparrow_decider.THREAD_VARS}
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=180, env=bare)
    assert r.returncode == 0 and json.loads(r.stdout)["rows"]
    assert r.stderr.splitlines()[-3:] == ["finally ran", "after main 0", "exit handler ran"]


@pytest.mark.skipif(os.name != "posix", reason="needs ps")
def test_the_restarted_server_keeps_its_name_and_its_process_id(tmp_path):
    """After the restart ps, pgrep -f and systemctl status must still show `sparrow-decider serve`, not python -c."""
    import shutil
    script = os.path.join(os.path.dirname(sys.executable), "sparrow-decider")
    if not os.path.isfile(script) or not shutil.which("ps") or "cli:command" not in read("pyproject.toml"):
        pytest.skip("needs the installed sparrow-decider command and ps")
    with open(script, encoding="utf-8") as f:
        if "command" not in f.read():
            pytest.skip("the installed command was made by an older build: pip install -e . again")
    bare = {k: v for k, v in ENV.items() if k not in sparrow_decider.THREAD_VARS}
    p = subprocess.Popen([script, "serve", "--port", "0"], stderr=subprocess.PIPE, text=True, env=bare)
    try:
        port = int(re.search(r"http://127\.0\.0\.1:(\d+)", p.stderr.readline())[1])
        assert json.loads(call(port, "GET", "/health")[2])["status"] == "ok"
        shown = subprocess.run(["ps", "-ww", "-o", "args=", "-p", str(p.pid)], capture_output=True, text=True).stdout
        assert "sparrow-decider serve --port 0" in shown and " -c " not in shown, shown
        if os.path.exists(f"/proc/{p.pid}/comm"):
            with open(f"/proc/{p.pid}/comm") as f:
                assert f.read().strip() == "sparrow-decider"
            with open(f"/proc/{p.pid}/environ") as f:
                assert "OPENBLAS_NUM_THREADS=1" in f.read()
    finally:
        p.terminate()
    assert p.wait(10) == -signal.SIGTERM


@pytest.mark.skipif(os.name != "posix", reason="needs POSIX signals")
def test_serve_stops_at_once_on_sigterm_and_ends_as_a_program_stopped_by_it():
    """serve handles SIGTERM itself, because process 1 of a container gets no default action: docker stop waited
    10 s and killed it. Outside a container the end is the same as before: stopped by signal 15."""
    p = subprocess.Popen([*CLI, "serve", "--port", "0"], stderr=subprocess.PIPE, text=True, env=ENV)
    port = int(re.search(r"http://127\.0\.0\.1:(\d+)", p.stderr.readline())[1])
    assert call(port, "GET", "/health")[0] == 200
    started = time.monotonic()
    p.send_signal(signal.SIGTERM)
    assert p.wait(10) == -signal.SIGTERM and time.monotonic() - started < 3
    assert "Traceback" not in p.stderr.read()
    src = read("python", "sparrow_decider", "cli.py")
    assert "signal.signal(signal.SIGTERM, stop)" in src and "return 143" in src       # the process-1 path: see DEV-NOTES round 2


def test_the_restarted_command_gives_the_same_report(tmp_path):
    f = tmp_path / "t.csv"
    write_csv(f)
    bare = {k: v for k, v in ENV.items() if k not in sparrow_decider.THREAD_VARS}
    a = subprocess.run([*CLI, "eval", str(f), "--json"], capture_output=True, text=True, timeout=120, env=bare)
    b = subprocess.run([*CLI, "eval", str(f), "--json"], capture_output=True, text=True, timeout=120,
                       env={**bare, "OPENBLAS_NUM_THREADS": "2"})
    assert a.returncode == b.returncode == 0 and a.stderr == b.stderr == ""
    assert json.loads(a.stdout)["always_answering"] == json.loads(b.stdout)["always_answering"]


def test_the_larger_models_say_how_to_limit_threads_on_a_machine_with_many_cores(tmp_path, monkeypatch):
    from test_corrections import renamed
    name = "sparrow-tiny-general-v1.0"
    path = renamed(tmp_path / f"{name}.sparrow", name)
    for v in sparrow_decider.THREAD_VARS:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(os, "cpu_count", lambda: 14)
    monkeypatch.setattr(sparrow_decider, "_warned", set())
    with pytest.warns(UserWarning, match="OPENBLAS_NUM_THREADS=1") as caught:
        Decider.load(path)
    assert "14 cores" in str(caught[0].message) and "docs/models.md#maths-threads" in str(caught[0].message)
    monkeypatch.setattr(sparrow_decider, "_warned", set())
    monkeypatch.setenv("OPENBLAS_NUM_THREADS", "1")
    with pytest.warns(UserWarning, match="experimental") as caught:
        Decider.load(path)
    assert "OPENBLAS_NUM_THREADS" not in str(caught[0].message), "nothing to say once a limit is set"
    assert "\n## Maths threads\n" in read("docs", "models.md") and "OPENBLAS_NUM_THREADS" in read("docs", "models.md")
    assert "maths threads" in run("doctor").stdout


# ---- 6. a tuned model asked something else -----------------------------------------------------------------------

@pytest.fixture(scope="module")
def tuned(tmp_path_factory):
    path = tmp_path_factory.mktemp("tuned") / "desk-v1.sparrow"
    tuning.tune_rows(TEXTS, LABELS, path, ANSWERS, question=QUESTION)
    return str(path)


def test_a_tuned_model_is_quiet_on_its_own_question(tuned):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        d = Decider.load(tuned)
        assert d.choose("my card was charged twice", QUESTION, ANSWERS).best == "billing"
        d.choose("where is my parcel", f"  {QUESTION} ", dict(reversed(ANSWERS.items())))     # the same answers in another order
        d.choose("where is my parcel", QUESTION, list(ANSWERS))                                # names alone
        assert ev.evaluate(TEXTS[:8], LABELS[:8], model=tuned)["tuned_model"]                  # eval takes the stored question


@pytest.mark.parametrize("ask,what", [
    (lambda d: d.choose("I forgot my password", "Which team?", {"x": "y", "z": "w"}), "gives it other answers"),
    (lambda d: d.choose("I forgot my password", "Is this spam or not?", ANSWERS), "asks another question"),
    (lambda d: d.yes_no("I forgot my password", "Is the user upset?"), "asks a yes/no question"),
    (lambda d: d.score("I forgot my password", "How urgent?", ["can wait", "today", "now"]), "asks for a score")])
def test_a_tuned_model_warns_once_when_it_is_asked_something_else(tuned, ask, what):
    d = Decider.load(tuned)
    with pytest.warns(UserWarning, match="was tuned for one question") as caught:
        ask(d)
    text = str(caught[0].message)
    assert f"This call {what}," in text and QUESTION in text and "billing, shipping, sign-in, returns" in text
    assert "sparrow-nano-general-v1.1 for anything else" in text
    assert caught[0].filename == __file__, "the warning points at the caller's line"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        ask(d)                                                 # once for each loaded model, not on every call


def test_the_models_that_ship_never_give_that_warning(recwarn):
    warnings.simplefilter("always")
    connect().choose("x", "Which team?", TEAMS)
    connect("nano-robot").yes_no("battery: 5%", "Is the battery low?")
    assert not [w for w in recwarn if "tuned" in str(w.message)]


def test_tuning_a_tuned_model_again_says_so(tuned, tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("error")                         # the new question is not the misuse the warning is for
        r = tuning.tune_rows(TEXTS, LABELS, tmp_path / "again.sparrow", ["billing", "shipping", "sign-in", "returns"],
                             question="Which queue?", model=tuned)
    assert r["started_from_tuned"] is True and "It was tuned before" in tuning.render(r)
    first = tuning.tune_rows(TEXTS, LABELS, tmp_path / "first.sparrow", ANSWERS, question=QUESTION)
    assert first["started_from_tuned"] is False and "It was tuned before" not in tuning.render(first)


# ---- 7 is in test_integrations.py: an MCP tool error carries its reason ------------------------------------------

def test_the_mcp_tools_turn_a_refused_request_into_a_tool_error_with_the_reason():
    pytest.importorskip("mcp")
    from sparrow_decider.integrations import mcp as m
    tool = m._with_reason(lambda **kw: connect().choose("x", "Which?", kw["options"]))
    with pytest.raises(m.ToolError, match="at least 2"):
        tool(options={"only": "one"})
    assert tool(options=TEAMS).best in TEAMS


# ---- 8. smaller corrections ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("verb", ["bench", "tune"])
def test_help_does_not_list_a_flag_the_command_refuses(verb):
    text = run(verb, "--help").stdout
    assert "--url" not in text and "--model" in text
    extra = ["x.csv", "--out", "y"] if verb == "tune" else []
    r = run(verb, *extra, "--url", "http://127.0.0.1:9")
    assert r.returncode == 2 and "cannot take --url" in r.stderr     # still refused in plain words


def test_the_ask_examples_do_not_teach_the_yes_no_question_that_answers_wrongly():
    text = run("ask", "--help").stdout
    assert "Is this about a refund?" not in text and "weak at yes/no" in text
    assert text.count("--choice") >= 2


@pytest.mark.parametrize("args,why", [
    (["ask", "text", "--yes-no", ""], '--yes-no needs a question, such as --yes-no "Is the user upset?"'),
    (["ask", "text", "--choice", " ", "-o", "a=x", "-o", "b=y"], "--choice needs a question"),
    (["ask", "text", "--choice", "Which?", "-o", "a=x", "-o", "a=y"], "the option 'a' is given twice"),
    (["ask", "text", "--choice", "Which?", "-o", "=x", "-o", "b=y"], "an option needs a name"),
    (["ask", "text", "--yes-no", "ok?", "--url", "notaurl"], "--url takes a server address that starts with http://")])
def test_ask_names_the_real_fault(args, why):
    r = run(*args)
    assert r.returncode == 2 and why in r.stderr and "Traceback" not in r.stderr, r.stderr


def test_python_errors_name_the_real_fault():
    with pytest.raises(ValueError, match="http:// or https://"):
        connect("ftp://example.com/model")
    with pytest.raises(ValueError, match="not None"):
        choose("x", "Which?", None)
    with pytest.raises(ValueError, match="empty name"):
        choose("x", "Which?", {"": "charges", "b": "c"})
    with pytest.raises(ValueError) as e:
        choose("x", "Which?", {"only": "one"})
    assert "'q'" not in str(e.value) and "at least 2" in str(e.value)
    with pytest.raises(ValueError) as e:
        yes_no("x", "")
    assert str(e.value) == "the question needs instructions: the question to answer"
    with pytest.raises(ValueError, match="question 'team'"):           # ask() still names the question the caller wrote
        connect().ask("x", {"team": {"type": "choice", "instructions": "Which?", "criteria": {"only": "one"}}})


def test_docs_say_what_uninstall_leaves_and_that_a_leading_number_can_change_the_pick():
    assert "pip uninstall" in read("docs", "models.md") and "~/.cache/sparrow-decider" in read("docs", "models.md")
    assert "leading number" in read("docs", "limits.md").lower()


def test_the_guides_the_testers_looked_for_are_there_and_linked():
    index = read("docs", "README.md")
    for name, words in (("run-as-a-service.md", ["systemd", "HEALTHCHECK"]),
                        ("offline-install.md", ["pip download", "--no-index", "--require-hashes", "no model download"]),
                        ("langgraph.md", ["add_conditional_edges", "LangGraph"])):
        text = read("docs", "guides", name)
        assert f"guides/{name}" in index
        for w in words:
            assert w.lower() in text.lower(), (name, w)


# ---- round 2: what the independent QA pass found when it followed the guides literally ------------------------

def _blocks(page):
    return re.findall(r"```\w*\n(.*?)```", page, re.S)


def test_the_langgraph_page_holds_the_whole_example_so_a_copy_of_it_prints(tmp_path):
    """The page used to show the graph without its imports and without the loop that prints."""
    page = read("docs", "guides", "langgraph.md")
    block = next(b for b in _blocks(page) if "add_conditional_edges" in b)
    example = read("examples", "langgraph_routing.py").split('"""', 2)[2]
    assert block.splitlines() == [line for line in example.splitlines() if line.strip()]
    printed = next(b for b in _blocks(page) if b.startswith("billing takes:"))
    pytest.importorskip("langgraph")
    f = tmp_path / "copied_from_the_page.py"
    f.write_text(block)
    r = subprocess.run([sys.executable, str(f)], capture_output=True, text=True, timeout=120, env=ENV)
    assert r.returncode == 0 and r.stdout == printed


@pytest.mark.parametrize("served", [{"allow_hosts": ["desk"]}], indirect=True)
def test_the_health_check_works_with_allow_host_and_the_guide_says_so(served):
    """The guide said to add --allow-host 127.0.0.1 or the health check gets 421. It gets 200 without it."""
    assert call(served.server_port, "GET", "/health")[0] == 200            # Host: 127.0.0.1:port
    c = http.client.HTTPConnection("127.0.0.1", served.server_port, timeout=10)
    c.request("GET", "/health", headers={"Host": "other.example"})
    assert c.getresponse().status == 421
    c.close()
    guide = read("docs", "guides", "run-as-a-service.md")
    assert "refused with 421" not in guide and "`127.0.0.1` and `localhost` are always answered" in guide


def test_the_service_guide_says_what_was_found_when_it_was_followed():
    guide = read("docs", "guides", "run-as-a-service.md")
    for words in ("docker stop sparrow", "exit code 143", "process 1", "Start the server in one terminal", "leave out `sudo`",
                  "Allow: GET, POST", "pgrep -f 'sparrow-decider serve'"):
        assert words in guide, words
    offline = read("docs", "guides", "offline-install.md")
    assert "resolve/main/sparrow-micro-general-v1.1.sparrow" in offline and "older numpy" in offline


def test_the_package_states_its_claim_narrowly():
    """The chair's ruling: where a 30 MB table or torch cannot go, with a few rows per answer; not 'any software'."""
    project, readme = read("pyproject.toml"), read("README.md")
    assert "any software" not in project and "any software" not in readme
    assert "30 MB embedding table or torch cannot go" in project and "rows per answer" in project
    for words in ("30 MB embedding table or torch cannot go", "5 rows per answer", "65.2%", "57.3%", "90.2% to 87.7%", "414 to 428"):
        assert words in readme, words

