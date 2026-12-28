"""The command line: ask, demo, doctor, serve, pipes and error messages."""
import json
import os
import re
import signal
import subprocess
import sys

import pytest

CLI = [sys.executable, "-m", "sparrow_decider.cli"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith("SPARROW_")}


def run(*args, **kw):
    return subprocess.run([*CLI, *args], capture_output=True, text=True, timeout=60, env=kw.pop("env", ENV), **kw)


@pytest.fixture(scope="module")
def server():
    # a shell's background jobs ignore SIGINT and pass that on; undo it so the test means the same there
    p = subprocess.Popen([*CLI, "serve", "--model", "nano-robot", "--port", "0"], stderr=subprocess.PIPE, text=True,
                         env=ENV, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
    url = re.search(r"http://[\d.:]+", p.stderr.readline()).group()
    yield url
    p.send_signal(signal.SIGINT)
    assert p.wait(10) == 130
    assert "Traceback" not in p.stderr.read()


ASK = ["battery: 5%\nfront_obstacle_m: 6.0\npath: clear", "--choice", "What next?",
       "-o", "continue=keep driving toward the goal", "-o", "dock=go back to the charging dock"]


@pytest.mark.parametrize("args", [["--model", "nano-robot", "ask", *ASK], ["ask", *ASK, "--model", "nano-robot"]])
def test_model_flag_works_on_both_sides(args):
    r = run(*args)
    out = json.loads(r.stdout)
    assert r.returncode == 0 and out["choice"] == "dock" and out["unsure"] is False


def test_ask_server_and_stdin(server):
    r = run("ask", "-", *ASK[1:], "--url", server, input=ASK[0])
    assert json.loads(r.stdout)["choice"] == "dock", r.stderr


def test_literal_backslash_n_gets_a_note():
    r = run("ask", r"battery: 5%\npath: clear", *ASK[1:])
    assert r.returncode == 0 and "literal" in r.stderr and json.loads(r.stdout)


@pytest.mark.parametrize("args,text", [
    (["ask", "x", "--choice", "?", "-o", "a"], "at least two options"),
    (["ask", "x", "--score", "?"], "2-10 levels"),
    (["ask", "x", "--noul", "?", "-o", "a"], "takes no options"),
    (["--model", "nope", "ask", "x", "--noul", "?"], "available: sparrow-nano-general"),
    (["--model", "no/such.sparrow", "ask", "x", "--noul", "?"], "no model file"),
    (["ask", "x", "--noul", "?", "--url", "http://127.0.0.1:9"], "cannot reach"),
    (["--model", "nano-robot", "ask", "x", "--noul", "?", "--url", "http://127.0.0.1:9"], "not both")])
def test_errors_are_one_line(args, text):
    r = run(*args)
    assert r.returncode == 2 and text in r.stderr and "Traceback" not in r.stderr and not r.stdout


def test_port_in_use_is_a_clear_error(server):
    r = run("serve", "--port", server.rsplit(":", 1)[1])
    assert r.returncode == 2 and "cannot listen" in r.stderr and "Traceback" not in r.stderr


def test_demo():
    r = run("demo")
    assert r.returncode == 0 and "-> refunds (p = " in r.stdout and "-> dock (p = " in r.stdout and "unsure" in r.stdout
    assert r.stdout.isascii()


def test_doctor(server):
    r = run("doctor", "--url", server)
    assert r.returncode == 0 and "All required checks passed" in r.stdout and "serves sparrow-nano-robot" in r.stdout
    r = run("doctor", "--url", "http://127.0.0.1:9")
    assert r.returncode == 1 and "[FAIL] server" in r.stdout


@pytest.mark.skipif(os.name == "nt", reason="POSIX pipes")
@pytest.mark.parametrize("args", [["models"], ["demo"], ["doctor"], ["--help"], ["ask", "x", "--noul", "?"]])
def test_closed_pipe_is_quiet(args):
    # The reader is gone before the first write: what `| head -0` or a quit pager does.
    r, w = os.pipe()
    os.close(r)
    try:
        p = subprocess.run([*CLI, *args], stdout=w, stderr=subprocess.PIPE, text=True, timeout=60, env=ENV)
    finally:
        os.close(w)
    assert p.stderr == "" and p.returncode == 141


@pytest.mark.parametrize("verb", ["ask", "demo", "bench", "eval", "tune", "sort", "doctor", "serve", "mcp", "models"])
def test_every_verb_has_examples(verb):
    r = run(verb, "--help")
    assert r.returncode == 0 and "examples:\n  " in r.stdout and f"sparrow-decider {verb}" in r.stdout.split("examples:")[1]


def test_json_output():
    assert "sparrow-nano-general-v1.1" in json.loads(run("models", "--json").stdout)
    r = run("doctor", "--json")
    out = json.loads(r.stdout)
    assert r.returncode == 0 and out["ok"] and {c["status"] for c in out["checks"]} <= {"ok", "optional"}
    r = run("doctor", "--json", "--url", "http://127.0.0.1:9")
    assert r.returncode == 1 and not json.loads(r.stdout)["ok"]


def test_a_typo_gets_the_closest_name():
    r = run("sevre")
    assert r.returncode == 2 and "serve" in r.stderr.split("meant" if "meant" in r.stderr else "mean", 1)[1]
    for typo in ("nano-robt", "sparrow-nano-robot-v12"):
        assert "did you mean" in run("ask", "x", "--noul", "?", "--model", typo).stderr
    assert "did you mean" not in run("ask", "x", "--noul", "?", "--model", "zzz").stderr


def test_a_refused_connection_names_the_command():
    assert "sparrow-decider serve" in run("ask", "x", "--noul", "?", "--url", "http://127.0.0.1:9").stderr
