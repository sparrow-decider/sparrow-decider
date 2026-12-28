"""0.5.1, third round: what six more blind testers asked for.

1. `ask` takes the flag names of `eval` and `tune`, and a flag a command does not have is answered with the nearest
   one it does have.
2. `sparrow-decider sort`: an unlabelled CSV file in, the same file out with answer, probability and unsure.
3. An experimental lookup in the model file's own embedding table: a row in `eval`, and `choose(method="lookup")`.
   Without `method`, choose() is what it was.
4. `eval` ends by naming the best arm and the smallest one near it, and says how far to trust that.
5. Small wording faults.
"""
import csv
import importlib.machinery
import json
import os
import subprocess
import sys
import threading
import types
import warnings

import numpy as np
import pytest

import sparrow_decider
from sparrow_decider import Decider, choose, connect, evaluate as ev, lookup as lk, sorting, tuning
from sparrow_decider import _bench_massive as bm
from sparrow_decider.server import make_server

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from labelled_rows import ANSWERS, QUESTION, rows, write_csv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = [sys.executable, "-m", "sparrow_decider.cli"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith("SPARROW_")}
TEXTS, LABELS = [t for t, _ in rows()], [lb for _, lb in rows()]
OPTS = [x for k, v in ANSWERS.items() for x in ("-o", f"{k}={v}")]


def run(*args, env=None, **kw):
    return subprocess.run([*CLI, *args], capture_output=True, text=True, timeout=180, env={**ENV, **(env or {})}, **kw)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


@pytest.fixture()
def answers_file(tmp_path):
    p = tmp_path / "answers.txt"
    p.write_text("".join(f"{k}={v}\n" for k, v in ANSWERS.items()))
    return str(p)


@pytest.fixture()
def inbox(tmp_path):
    """Rows with no label: an id, the text and a note that must come through untouched."""
    p = tmp_path / "inbox.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "text", "note"])
        w.writerows([i, t, f"n{i}"] for i, t in enumerate(TEXTS[:30]))
    return str(p)


@pytest.fixture(scope="module")
def tuned(tmp_path_factory):
    folder = tmp_path_factory.mktemp("tuned3")
    tuning.tune_rows(TEXTS, LABELS, folder / "desk-v3.sparrow", ANSWERS, question=QUESTION)
    return str(folder / "desk-v3.sparrow")


@pytest.fixture()
def fresh_warning():
    """The one-time lookup warning, as in a new process."""
    sparrow_decider._warned.discard("lookup")
    yield
    sparrow_decider._warned.discard("lookup")


# ---- 1. the same flag names everywhere, and the nearest flag after a wrong one ----------------------------------

ASK = ["I was charged twice for the same order"]


def _answer(r):
    out = json.loads(r.stdout)
    out.pop("latency_ms")
    return out


def test_ask_takes_question_and_options_file_as_eval_and_tune_do(answers_file, tmp_path):
    want = run("ask", *ASK, "--choice", QUESTION, *OPTS)
    assert want.returncode == 0, want.stderr
    for args in (["--question", QUESTION, *OPTS], ["--choice", QUESTION, "--options", answers_file],
                 ["--question", QUESTION, "--options", answers_file]):
        got = run("ask", *ASK, *args)
        assert got.returncode == 0 and _answer(got) == _answer(want), (args, got.stderr)
    (tmp_path / "a.json").write_text(json.dumps(ANSWERS))
    assert _answer(run("ask", *ASK, "--question", QUESTION, "--options", str(tmp_path / "a.json"))) == _answer(want)
    text = run("ask", "--help").stdout
    assert "--question" in text and "--options FILE" in text


@pytest.mark.parametrize("args,why", [
    (["--choice", "Which?", "--options", "{f}", "-o", "a=b"], "not both"),
    (["--score", "How urgent?", "--options", "{f}"], "give --score its levels with -o"),
    (["--yes-no", "Is it?", "--options", "{f}"], "takes no options"),
    (["--choice", "Which?", "--options", "{gone}"], "cannot read the options file"),
    (["--yes-no", "Is it?", "--method", "lookup"], "--method lookup is for a --choice question")])
def test_ask_refuses_the_mixes_that_make_no_sense(args, why, answers_file, tmp_path):
    r = run("ask", "x", *[a.format(f=answers_file, gone=tmp_path / "gone.txt") for a in args])
    assert r.returncode == 2 and why in r.stderr and "Traceback" not in r.stderr and not r.stdout, r.stderr


def test_eval_tune_and_sort_take_choice_as_ask_calls_it(tmp_path, inbox, answers_file):
    f = write_csv(tmp_path / "t.csv")
    assert json.loads(run("eval", f, "--choice", "Which desk?", "--json").stdout)["question"] == "Which desk?"
    r = run("sort", inbox, "--choice", "Which desk?", "--options", answers_file, "--out", str(tmp_path / "o.csv"), "--json")
    assert json.loads(r.stdout)["question"] == "Which desk?"
    assert "--choice" in run("tune", "--help").stdout
    assert json.loads(run("eval", f, "--quest", "Which desk?", "--json").stdout)["question"] == "Which desk?"   # a shortened flag still works


@pytest.mark.parametrize("args,nearest", [
    (["eval", "x.csv", "--chioce", "Which?"], "sparrow-decider eval has no flag --chioce. Did you mean --choice?"),
    (["eval", "x.csv", "--labels", "bucket"], "Did you mean --label-column?"),
    (["ask", "x", "--choise", "Which?", "-o", "a=b", "-o", "c=d"], "sparrow-decider ask has no flag --choise. Did you mean --choice?"),
    (["ask", "x", "--choice", "Which?", "--optoins", "f.txt"], "Did you mean --options?"),
    (["serve", "--prot", "80"], "sparrow-decider serve has no flag --prot. Did you mean --port?"),
    (["sort", "x.csv", "--output", "y.csv"], "Did you mean --out?"),
    (["tune", "x.csv", "--out", "m", "--cutoff", "0.5"], "--cutoff is a flag of sparrow-decider eval and sort. Its nearest flag is"),
    (["sort", "x.csv", "--out", "y.csv", "--label-column", "b"], "--label-column is a flag of sparrow-decider eval and tune"),
    (["ask", "x", "--yes-no", "ok?", "--zzz"], "Its nearest flag is --"),
    (["--frob", "demo"], "sparrow-decider demo has no flag --frob"),
    (["bench", "--josn"], "Did you mean --json?")])
def test_a_flag_the_command_does_not_have_is_answered_with_the_nearest_one(args, nearest):
    r = run(*args)
    assert r.returncode == 2 and nearest in r.stderr and "Traceback" not in r.stderr and not r.stdout, r.stderr


def test_a_far_off_flag_also_gets_the_list_and_a_right_command_gets_no_hint(tmp_path):
    r = run("ask", "x", "--yes-no", "ok?", "--zzz")
    assert "The flags of sparrow-decider ask are: --model, --url" in r.stderr and "--question" in r.stderr
    ok = run("ask", "-", "--choice", "Which?", "-oa=first", "-ob=second", input="text with --dashes inside -5 and -x")
    assert ok.returncode == 0 and ok.stderr == ""                    # stdin, a short flag with its value attached
    missing = run("tune", write_csv(tmp_path / "t.csv"))             # a missing flag is not a wrong flag
    assert missing.returncode == 2 and "--out" in missing.stderr and "has no flag" not in missing.stderr
    assert "has no flag" not in run("eval", "x.csv", "--cutoff", "-1").stderr


# ---- 2. sort ---------------------------------------------------------------------------------------------------

def test_sort_adds_the_answer_its_probability_and_unsure_to_every_row(inbox, answers_file, tmp_path):
    out = tmp_path / "sorted.csv"
    r = run("sort", inbox, "--options", answers_file, "--question", QUESTION, "--out", str(out))
    assert r.returncode == 0 and r.stderr == "", r.stderr
    with open(inbox, newline="", encoding="utf-8") as f:
        before = list(csv.reader(f))
    with open(out, newline="", encoding="utf-8") as f:
        after = list(csv.reader(f))
    assert after[0] == ["id", "text", "note", "answer", "probability", "unsure"]
    assert [a[:3] for a in after] == before                           # every row, in order, with its other columns
    d = connect()
    for row in after[1:]:
        c = d.choose(row[1], QUESTION, ANSWERS)                       # the same call a program makes
        assert row[3:] == [c.best, f"{c.probability:.4f}", "yes" if c.unsure else "no"]
    answered = sum(row[5] == "no" for row in after[1:])
    assert 0 < answered <= 30
    text = r.stdout
    assert f"answered              {answered:>6}" in text and f"left for a person     {30 - answered:>6}" in text
    assert "Columns added: answer, probability, unsure." in text and "cut-off   0.55, the default for 4 answers" in text
    assert "An answered row can still be wrong" in text and "No network was used" in text and text.isascii()
    assert "calibrat" not in text.lower()


def test_sort_summary_adds_up_and_a_cutoff_of_your_own_moves_rows(inbox, answers_file, tmp_path):
    j = json.loads(run("sort", inbox, "--options", answers_file, "--out", str(tmp_path / "a.csv"), "--json").stdout)
    assert j["rows"] == 30 == j["answered"] + j["unsure"] + j["no_text"] and j["left_for_a_person"] == j["unsure"] + j["no_text"]
    assert sum(b["answered"] for b in j["by_answer"]) == j["answered"] and sum(b["unsure"] for b in j["by_answer"]) == j["unsure"]
    assert j["cutoff"] == 0.55 and j["cutoff_is_default"] and j["columns_added"] == ["answer", "probability", "unsure"]
    assert j["method"] == "model" and j["experimental"] is False
    high = json.loads(run("sort", inbox, "--options", answers_file, "--out", str(tmp_path / "b.csv"), "--cutoff", "0.99", "--json").stdout)
    zero = json.loads(run("sort", inbox, "--options", answers_file, "--out", str(tmp_path / "c.csv"), "--cutoff", "0", "--json").stdout)
    assert high["answered"] < j["answered"] < zero["answered"] == 30 and not high["cutoff_is_default"]


def test_sort_keeps_notes_the_delimiter_and_rows_with_no_text(tmp_path, answers_file):
    f = tmp_path / "mail.csv"
    f.write_text('# exported on Monday\nid;Body\n1;"I was charged twice; refund me"\n2;\n3;where is my parcel\n4\n', encoding="utf-8")
    out = tmp_path / "o.csv"
    r = run("sort", str(f), "--options", answers_file, "--text-column", "body", "--out", str(out))
    assert r.returncode == 0, r.stderr
    lines = read(out).splitlines()
    assert lines[0] == "# exported on Monday" and lines[1] == "id;Body;answer;probability;unsure"
    assert lines[2].startswith('1;"I was charged twice; refund me";billing;0.') and lines[2].endswith(";no")
    assert lines[3] == "2;;;;yes" and lines[5] == "4;;;;yes" and lines[4].startswith("3;where is my parcel;shipping;")
    assert "(0 below the cut-off, 2 with no text)" in r.stdout


def test_sort_with_a_tuned_model_needs_no_answers(inbox, tuned, tmp_path):
    out = tmp_path / "o.csv"
    r = run("sort", inbox, "--model", tuned, "--out", str(out))
    assert r.returncode == 0 and r.stderr == "", r.stderr                  # its own question: no warning
    assert "a tuned model" in r.stdout and "from the tuned model" in r.stdout and f'question  "{QUESTION}"' in r.stdout
    d = connect(tuned)
    with open(out, newline="", encoding="utf-8") as f:
        got = list(csv.DictReader(f))
    assert [g["answer"] for g in got] == [d.choose(t, QUESTION, ANSWERS).best for t in TEXTS[:30]]
    assert sum(g["answer"] == lb for g, lb in zip(got, LABELS)) >= 27      # it learned most of these rows
    assert f"sparrow-decider sort new-rows.csv --model" in tuning.render(tuning.tune_rows(
        TEXTS, LABELS, tmp_path / "again.sparrow", ANSWERS, question=QUESTION))


@pytest.mark.parametrize("args,why", [
    (["{inbox}", "--out", "{new}"], "sort needs the answers to choose from"),
    (["{inbox}", "--options", "{answers}", "--out", "{there}"], "is already there. Pass --overwrite"),
    (["{inbox}", "--options", "{answers}", "--out", "{inbox}", "--overwrite"], "--out is the file being read"),
    (["{inbox}", "--options", "{answers}", "--out", "{new}", "--cutoff", "1.5"], "--cutoff must be between 0 and 1"),
    (["{inbox}", "--options", "{answers}", "--out", "{new}", "--text-column", "body"], "has no column called 'body' (--text-column). Its columns are: id, text, note"),
    (["{other}", "--options", "{answers}", "--out", "{new}"], "needs a header row with a column called text. Its first row is: id, body"),
    (["{inbox}", "-o", "only=one", "--out", "{new}"], "a choice needs 2 to 255 answers; there is 1"),
    (["{inbox}", "--options", "{answers}", "--out", "{new}", "--examples", "{inbox}"], "needs a header row with the columns text and label"),
    (["{gone}", "--options", "{answers}", "--out", "{new}"], "there is no file at"),
    (["{inbox}", "--options", "{answers}", "--out", "{new}", "--method", "lookup", "--url", "http://127.0.0.1:9"], "cannot take --url"),
    (["{inbox}", "--options", "{answers}"], "--out")])
def test_sort_says_what_to_fix_and_writes_nothing(args, why, inbox, answers_file, tmp_path):
    there, other, new = tmp_path / "there.csv", tmp_path / "other.csv", tmp_path / "new.csv"
    there.write_text("mine\n")
    other.write_text("id,body\n1,hello\n")
    fill = dict(inbox=inbox, answers=answers_file, there=there, other=other, new=new, gone=tmp_path / "gone.csv")
    r = run("sort", *[a.format(**fill) for a in args])
    assert r.returncode == 2 and why in r.stderr and "Traceback" not in r.stderr and not r.stdout, r.stderr
    assert not new.exists() and there.read_text() == "mine\n" and sorted(os.listdir(tmp_path)) == sorted(
        ["answers.txt", "inbox.csv", "there.csv", "other.csv"])


def test_sort_overwrites_only_when_told_and_examples_need_the_lookup(inbox, answers_file, tmp_path):
    out = tmp_path / "o.csv"
    out.write_text("old\n")
    assert run("sort", inbox, "--options", answers_file, "--out", str(out), "--overwrite").returncode == 0
    assert read(out).startswith("id,text,note,answer,probability,unsure\n")
    with pytest.raises(ValueError, match="--examples is read by --method lookup only"):
        sorting.sort_file(inbox, tmp_path / "p.csv", ANSWERS, method="model", examples={"billing": ["x"]})


def test_sort_to_the_terminal_keeps_the_file_and_the_summary_apart(inbox, answers_file):
    r = run("sort", inbox, "--options", answers_file, "--out", "-")
    assert r.returncode == 0 and r.stdout.startswith("id,text,note,answer,probability,unsure\n") and len(r.stdout.splitlines()) == 31
    assert "sparrow-decider sort: inbox.csv -> the terminal" in r.stderr and "left for a person" in r.stderr


def test_sort_renames_its_columns_when_the_file_has_them_already(tmp_path, answers_file):
    f = tmp_path / "in.csv"
    f.write_text("text,Answer\nI was charged twice,by hand\n")
    r = run("sort", str(f), "--options", answers_file, "--out", str(tmp_path / "o.csv"))
    assert read(tmp_path / "o.csv").splitlines()[0] == "text,Answer,sparrow_answer,sparrow_probability,sparrow_unsure"
    assert "already had a column called answer, so the new ones start with sparrow_" in r.stdout


def test_sort_through_a_server_gives_the_same_file(inbox, tmp_path):
    srv = make_server(Decider.load(), port=0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        remote = sorting.sort_file(inbox, tmp_path / "remote.csv", ANSWERS, model=f"http://127.0.0.1:{srv.server_port}")
    finally:
        srv.shutdown()
        srv.server_close()
    local = sorting.sort_file(inbox, tmp_path / "local.csv", ANSWERS)
    assert read(tmp_path / "remote.csv") == read(tmp_path / "local.csv") and remote["answered"] == local["answered"]
    assert "No network was used" not in sorting.render(remote) and "No network was used" in sorting.render(local)


def test_sort_is_a_command_like_the_others():
    from sparrow_decider import cli
    assert "sort" in cli.VERBS and "sort" in cli.ONE_THREAD and "sort" in run("--help").stdout
    text = run("sort", "--help").stdout
    assert "examples:\n  sparrow-decider sort" in text and "unsure        yes when the probability is below the cut-off" in text
    assert "EXPERIMENTAL" in text and "--text-column" in text and "--label-column" not in text


# ---- 3. the experimental lookup ------------------------------------------------------------------------------------

def _massive():
    names = list(bm.QUESTION["criteria"])
    return names, [t for _, t in bm.CASES], np.array([names.index(c) for c, _ in bm.CASES])


def test_the_lookup_gives_the_measured_counts_on_the_benchmark_rows(fresh_warning):
    names, texts, y = _massive()
    q, opts = bm.QUESTION["instructions"], bm.QUESTION["criteria"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        picks = [choose(t, q, opts, method="lookup", min_probability=0.9) for t in texts]
    right = [p.best == names[k] for p, k in zip(picks, y)]
    assert sum(right) == 365                                               # the model as shipped: 300 (test_bench)
    kept = [r for p, r in zip(picks, right) if not p.unsure]
    assert (len(kept), sum(kept)) == (118, 115)
    assert all(abs(sum(p.probabilities.values()) - 1) < 1e-3 and p.value in (None, p.best) for p in picks)


def _draw(y, k, seed, leave=2):
    rng, ex = np.random.default_rng(seed), []
    for c in np.unique(y):
        rows_ = rng.permutation(np.where(y == c)[0])
        ex += list(rows_[:max(min(k, len(rows_) - leave), 0)])
    ex = np.array(sorted(ex), dtype=int)
    return ex, np.setdiff1d(np.arange(len(y)), ex)


@pytest.mark.parametrize("k,want", [(2, 64.9), (5, 68.1), (10, 71.2)])
def test_examples_without_training_give_the_measured_means(k, want):
    names, texts, y = _massive()
    table = lk.Lookup.of(connect())
    x = table.encode(texts).astype(np.float64)
    accs = []
    for seed in range(10):
        ex, rest = _draw(y, k, seed)
        vectors, temp = lk.answer_vectors(table, bm.QUESTION["criteria"], example_vectors=[x[ex][y[ex] == c] for c in range(len(names))])
        accs.append(float((lk.probabilities(x[rest], vectors, temp).argmax(1) == y[rest]).mean()))
    assert round(100 * float(np.mean(accs)), 1) == want
    assert temp == (lk.T_FEW if k == 2 else lk.T_MORE) and lk.temperature(0) == lk.T_NONE


def test_without_method_choose_is_what_it_was_and_the_lookup_is_never_touched(recwarn):
    d = Decider.load()
    q = {"type": "choice", "instructions": QUESTION, "criteria": dict(ANSWERS)}
    for t in TEXTS[:20]:
        ans = d.ask(t, {"q": q})["q"]
        r, same = d.choose(t, QUESTION, ANSWERS), d.choose(t, QUESTION, ANSWERS, method="model")
        assert r == same and r.best == ans["choice"] and r.probability == ans["probabilities"][ans["choice"]]
        assert r.probabilities == ans["probabilities"]
    assert d._lookup is None and not [w for w in recwarn if "lookup" in str(w.message)]
    r = choose("I was charged twice for order 1182, I want my money back", "Which tool fits this request?",
               {"flights": "search and book flights", "refunds": "refund a payment", "weather": "forecasts for a city",
                "calendar": "create or move meetings"})
    assert (r.value, r.probability) == ("refunds", 0.9782)                 # the README's first example, as in 0.5.0


def test_the_lookup_warns_once_and_says_it_is_experimental(fresh_warning):
    two = {"billing": "charges, refunds", "travel": "flights, hotels"}
    with pytest.warns(UserWarning, match="experimental.*the model is not run.*365 of 600") as caught:
        r = choose("I was charged twice", "Which team?", two, method="lookup")
    assert len(caught) == 1 and "limits.md#the-experimental-lookup" in str(caught[0].message)
    assert r.best == "billing" and type(r) is type(choose("I was charged twice", "Which team?", two))
    with warnings.catch_warnings():
        warnings.simplefilter("error")                                     # a second call is quiet
        again = connect("nano-robot").choose("I was charged twice", "Which team?", two, method="lookup")
        assert again.best in two and choose("I was charged twice", "Another question", two, method="lookup") == r   # the question is not read
    anchors = [line for line in read(os.path.join(ROOT, "docs", "limits.md")).splitlines() if line == "## The experimental lookup"]
    assert anchors and sparrow_decider.LOOKUP_URL.endswith("docs/limits.md#the-experimental-lookup")


def test_examples_move_the_answer_with_no_training_and_no_file(fresh_warning, tmp_path, monkeypatch):
    monkeypatch.setenv("SPARROW_MODELS", str(tmp_path / "models"))
    opts = {"alpha": "the first team", "beta": "the second team"}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        a = choose("my parcel is late again", "Which?", opts, method="lookup", examples={"alpha": ["the parcel has not arrived", "a late delivery"]})
        b = choose("my parcel is late again", "Which?", opts, method="lookup", examples={"beta": ["the parcel has not arrived", "a late delivery"]})
    assert (a.best, b.best) == ("alpha", "beta") and not os.path.exists(tmp_path / "models")


def test_the_lookup_refuses_what_it_cannot_do(fresh_warning):
    two = {"a": "one", "b": "two"}
    for kw, why in (({"method": "nearest"}, 'method must be "lookup" or left out'),
                    ({"examples": {"a": ["x"]}}, 'examples are read by method="lookup" only'),
                    ({"method": "lookup", "examples": {"zz": ["x"]}}, "which is not one of the answers: a, b"),
                    ({"method": "lookup", "examples": {"a": "one text"}}, "must be a list of texts"),
                    ({"method": "lookup", "examples": ["x"]}, "examples must be a dict")):
        with pytest.raises(ValueError, match=why), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            choose("x", "Which?", two, **kw)
    with pytest.raises(ValueError, match="at least 2"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        choose("x", "Which?", {"a": "one"}, method="lookup")               # the same refusal as without the lookup
    srv = make_server(Decider.load(), port=0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        with connect(f"http://127.0.0.1:{srv.server_port}") as remote:
            with pytest.raises(ValueError, match="cannot be used through a server"):
                remote.choose("x", "Which?", two, method="lookup")
            assert remote.choose("x", "Which?", two, min_probability=0).value in two
    finally:
        srv.shutdown()
        srv.server_close()
    with pytest.raises(ValueError, match="tiny and small do not"):
        lk.Lookup.of(types.SimpleNamespace(name="sparrow-tiny-general-v1.0", static=None))


def test_ask_and_sort_can_use_the_lookup_and_say_that_it_is_experimental(inbox, answers_file, tmp_path):
    r = run("ask", *ASK, "--question", QUESTION, "--options", answers_file, "--method", "lookup")
    out = json.loads(r.stdout)
    assert r.returncode == 0 and out["method"] == "lookup" and out["experimental"] is True and out["choice"] == "billing"
    assert r.stderr.startswith("sparrow-decider: note: method=\"lookup\" is experimental")
    labelled = write_csv(tmp_path / "labelled.csv")
    s = run("sort", inbox, "--options", answers_file, "--out", str(tmp_path / "o.csv"), "--method", "lookup", "--examples", labelled)
    assert s.returncode == 0 and "experimental: the model is not run" in s.stdout and "is experimental" in s.stderr
    with open(tmp_path / "o.csv", newline="", encoding="utf-8") as f:
        got = [g["answer"] for g in csv.DictReader(f)]
    assert sum(g == lb for g, lb in zip(got, LABELS)) >= 27                # its examples hold these very rows


# ---- 3b and 4. the arms in eval, and the closing advice ---------------------------------------------------------------

@pytest.fixture(scope="module")
def report():
    return ev.evaluate(TEXTS, LABELS, ANSWERS, question=QUESTION)


def test_eval_scores_the_lookup_with_the_call_a_program_makes(report, fresh_warning):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        picks = [choose(t, QUESTION, ANSWERS, method="lookup") for t in TEXTS]
    right = [p.best == lb for p, lb in zip(picks, LABELS)]
    look = report["lookup"]
    assert look["experimental"] is True and look["table"] == "sparrow-nano-general-v1.1"
    assert (look["rows"], look["right"], look["sparrow_right"]) == (80, sum(right), report["always_answering"]["right"])
    plain = ev.evaluate(TEXTS, LABELS, ANSWERS)                             # the default question, as `eval FILE.csv -o ...` asks it
    assert (plain["lookup"]["right"], plain["always_answering"]["right"]) == (64, 74)      # the counts the README and the limits page give
    assert look["right"] == 64                                              # the lookup does not read the question
    for c in look["cutoffs"]:
        kept = [r for p, r in zip(picks, right) if p.probability >= c["cutoff"]]
        assert abs(c["answered"] - len(kept)) <= 1 and c["answered"] == c["right"] + c["wrong"]      # choose() rounds to 4 places
    assert ev.evaluate(TEXTS, LABELS)["lookup"]["right"] == 48 and ev.evaluate(TEXTS, LABELS)["always_answering"]["right"] == 51


def test_eval_puts_every_arm_on_the_same_held_apart_rows(report):
    c = report["comparison"]
    y = np.array([list(ANSWERS).index(x) for x in LABELS])
    held = ev.hold_out(y)
    arms = {a["arm"]: a for a in c["arms"]}
    assert list(arms) == ["sparrow", "word_count", "lookup", "lookup_examples"]          # no model2vec here: it is not installed
    assert c["held_apart"] == 20 and c["learned_from"] == 60 and "model2vec_note" not in report
    assert arms["sparrow"]["right"] == report["word_count"]["sparrow_right"]
    assert arms["word_count"]["right"] == report["word_count"]["word_count_right"]
    table = lk.Lookup.of(connect())
    x = table.encode(TEXTS).astype(np.float64)
    plain, temp = lk.answer_vectors(table, ANSWERS)
    assert arms["lookup"]["right"] == int((lk.probabilities(x[held], plain, temp).argmax(1) == y[held]).sum())
    learn = np.where(~held)[0]
    with_examples, temp = lk.answer_vectors(table, ANSWERS, examples={
        name: [TEXTS[i] for i in learn if LABELS[i] == name] for name in ANSWERS})      # texts in, as a user gives them
    assert arms["lookup_examples"]["right"] == int((lk.probabilities(x[held], with_examples, temp).argmax(1) == y[held]).sum())
    assert [arms[k]["labels_used"] for k in arms] == [0, 60, 0, 60]
    assert [arms[k]["experimental"] for k in arms] == [False, False, True, True]
    size = os.path.getsize(sparrow_decider._resolve(None))
    assert arms["sparrow"]["bytes"] == arms["lookup"]["bytes"] == size < arms["lookup_examples"]["bytes"] < size + 10_000
    assert 1_000 < arms["word_count"]["bytes"] < 200_000
    assert arms["lookup"]["name"] == "lookup in the same model file, no training"


def test_the_best_arm_and_the_smallest_within_two_points():
    def arm(name, right, size, experimental=False):
        return {"arm": name, "right": right, "bytes": size, "experimental": experimental}
    same = {k: np.ones(100, bool) for k in ("sparrow", "a", "b", "c")}
    c = ev.comparison([arm("sparrow", 80, 2_200_000), arm("a", 90, 30_000_000, True), arm("b", 88, 40_000), arm("c", 87, 10)], same, 100)
    assert c["best"] == ["a"] and c["best_right"] == 90 and c["smallest_within_2_points"] == "b"       # c is 3 points behind
    c = ev.comparison([arm("sparrow", 90, 2_200_000), arm("a", 90, 2_200_000, True), arm("b", 70, 10)], same, 100)
    assert c["best"] == ["sparrow", "a"] and c["smallest_within_2_points"] == "sparrow"                # a tie in size: not the experimental one
    c = ev.comparison([arm("sparrow", 18, None), arm("b", 19, 5_000)], {"sparrow": same["a"][:20], "b": same["a"][:20]}, 20)
    assert c["best"] == ["b"] and c["smallest_within_2_points"] == "b"     # 1 row of 20 is 5 points; a size that is not known is never "smallest"
    assert "13 of 14 small sets" in c["caveat"] and c["within_points"] == 2.0


def test_eval_ends_by_naming_the_best_arm_and_saying_how_far_to_trust_it(tmp_path, report):
    out = run("eval", write_csv(tmp_path / "tickets.csv"), *OPTS, "--question", QUESTION).stdout
    tail = out.split("All arms on the 20 held-apart rows")[1]
    c, arms = report["comparison"], {a["arm"]: a for a in report["comparison"]["arms"]}
    for a in c["arms"]:
        assert f"{a['name']}" in tail and f"{a['right']:>5} of 20" in tail
    assert "Best on these rows" in tail and all(arms[k]["name"] in tail.split("Best on these rows")[1] for k in c["best"])
    small = arms[c["smallest_within_2_points"]]
    assert f"Smallest arm within 2 points of the best: {small['name']}, {small['right']} of 20, " in tail
    assert "This is a prompt to look, not a guarantee." in tail
    assert "did not beat simply tuning the default model on 13 of 14 small sets" in tail
    assert "sparrow-decider tune FILE.csv --out NAME" in tail and "Tuning is not in this table." in tail
    assert tail.count("experimental") >= 2 and "Beside a lookup in the same model file (experimental)" in out
    assert "lookup                      64 of 80 right, always answering" in out
    assert out.isascii() and "calibrat" not in out.lower() and " ms" not in out
    assert max(len(line) for line in out.splitlines()) <= 125


def test_with_too_few_rows_the_lookup_is_still_beside_the_model_and_no_arm_is_named_best():
    r = ev.evaluate(TEXTS[:39], LABELS[:39], ANSWERS)
    assert r["comparison"] is None and r["lookup"]["rows"] == 39
    text = ev.render(r)
    assert "Beside a lookup in the same model file (experimental)" in text and "All arms" not in text and "Best on" not in text


def test_eval_through_a_server_or_with_a_tuned_model_says_what_the_lookup_can_and_cannot_tell(tuned):
    srv = make_server(Decider.load(), port=0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        remote = ev.evaluate(TEXTS, LABELS, ANSWERS, question=QUESTION, model=f"http://127.0.0.1:{srv.server_port}")
    finally:
        srv.shutdown()
        srv.server_close()
    assert remote["lookup"] is None and "on a server" in remote["lookup_note"]
    assert [a["arm"] for a in remote["comparison"]["arms"]] == ["sparrow", "word_count"]
    assert remote["comparison"]["arms"][0]["bytes"] is None and remote["comparison"]["smallest_within_2_points"] == "word_count"
    assert "Not run: the model is on a server" in ev.render(remote)
    t = ev.evaluate(TEXTS, LABELS, model=tuned)
    text = ev.render(t)
    assert "tuning changes the table too" in text and "Sparrow here is your tuned model" in text
    assert "Tuning is not in this table" not in text and "To see a tuned model" not in text
    assert [a["labels_used"] for a in t["comparison"]["arms"]] == [None, 60, None, 60]


def _fake_model2vec(monkeypatch):
    """A stand-in for the model2vec package: the arm must work with whatever that package's encode() returns."""
    class StaticModel:
        loaded = []

        @classmethod
        def from_pretrained(cls, folder):
            cls.loaded.append(folder)
            return cls()

        def encode(self, texts):
            out = np.zeros((len(texts), 64), np.float32)
            for i, t in enumerate(texts):
                for w in t.lower().replace(":", " ").replace(",", " ").split():
                    out[i, sum(map(ord, w)) % 64] += 1.0
            return out + 1e-6
    module = types.ModuleType("model2vec")
    module.StaticModel = StaticModel
    module.__spec__ = importlib.machinery.ModuleSpec("model2vec", None)
    monkeypatch.setitem(sys.modules, "model2vec", module)
    return StaticModel


def test_someone_elses_embeddings_are_a_row_only_when_installed_and_already_on_disk(monkeypatch, tmp_path):
    monkeypatch.delenv("SPARROW_MODEL2VEC", raising=False)
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "empty-cache"))
    assert lk.model2vec_table() == (None, "")                              # not installed: no row and nothing said
    fake = _fake_model2vec(monkeypatch)
    table, why = lk.model2vec_table()                                      # installed, but the table is not on this computer
    assert table is None and "eval fetches nothing" in why and "StaticModel.from_pretrained('minishlab/potion-base-8M')" in why
    r = ev.evaluate(TEXTS, LABELS, ANSWERS)
    assert [a["arm"] for a in r["comparison"]["arms"]] == ["sparrow", "word_count", "lookup", "lookup_examples"]
    assert "eval fetches nothing" in r["model2vec_note"] and "eval fetches nothing" in " ".join(ev.render(r).split())
    assert fake.loaded == []
    folder = tmp_path / "empty-cache" / "models--minishlab--potion-base-8M" / "snapshots" / "abc"
    folder.mkdir(parents=True)
    (folder / "model.safetensors").write_bytes(b"x" * 3000)
    (folder / "tokenizer.json").write_text("{}")
    r = ev.evaluate(TEXTS, LABELS, ANSWERS)                                 # found in the cache the Hugging Face tools keep
    arms = {a["arm"]: a for a in r["comparison"]["arms"]}
    assert list(arms)[-2:] == ["model2vec", "model2vec_examples"] and fake.loaded == [str(folder)] and "model2vec_note" not in r
    assert "someone else's embeddings" in arms["model2vec"]["name"] and "someone else's embeddings" in arms["model2vec_examples"]["name"]
    assert arms["model2vec"]["experimental"] and arms["model2vec"]["bytes"] == 3002 and 0 <= arms["model2vec"]["right"] <= 20
    assert "lookup in potion-base-8M (someone else's embeddings, through model2vec)" in ev.render(r)
    monkeypatch.setenv("SPARROW_MODEL2VEC", str(tmp_path / "nowhere"))    # a folder you name wins, and a wrong one is not searched around
    assert lk.model2vec_table()[0] is None
    monkeypatch.setenv("SPARROW_MODEL2VEC", str(folder))
    assert lk.model2vec_table()[0].name == "minishlab/potion-base-8M"


def test_the_new_modules_import_nothing_beyond_numpy_and_bench_is_as_it_was():
    code = ("import sys; import sparrow_decider.lookup, sparrow_decider.sorting, sparrow_decider.evaluate; "
            "std = set(sys.stdlib_module_names) | {'numpy', 'sparrow_decider', 'regex'}; "
            "print(sorted({m.split('.')[0] for m in sys.modules} - std - {'_distutils_hack', 'sitecustomize', 'usercustomize'}))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=ENV)
    extra = [m for m in json.loads(r.stdout.replace("'", '"')) if not m.startswith(("_", "__editable"))]
    assert r.returncode == 0 and extra == [], (extra, r.stderr)
    assert 'dependencies = ["numpy>=1.22"]' in read(os.path.join(ROOT, "pyproject.toml"))
    bench = read(os.path.join(ROOT, "python", "sparrow_decider", "bench.py"))
    assert "lookup" not in bench and '"sparrow-nano-general-v1.1": 300' in bench


# ---- 5. small wording faults, and the pages that show the new command ---------------------------------------------------

def test_the_docs_show_sort_where_they_show_eval_and_tune():
    for path in ("README.md", "docs/guides/your-own-data.md", "docs/quickstart/python.md"):
        text = read(os.path.join(ROOT, path))
        assert "sparrow-decider eval" in text and "sparrow-decider tune" in text, path
        assert "sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv" in text, path
        assert "--question" in text and "--options" in text, path
    guide = read(os.path.join(ROOT, "docs", "guides", "your-own-data.md"))
    assert "## Sort new rows: `sparrow-decider sort`" in guide and "| `unsure` | `yes` when the probability is below the cut-off" in guide
    assert "prompt to look, not a guarantee" in guide and "13 of the 14" in guide and "someone else's embeddings" in guide
    assert "sort-new-rows-sparrow-decider-sort" in read(os.path.join(ROOT, "docs", "README.md"))


def test_the_limits_page_gives_the_lookups_numbers_with_their_losses():
    text = " ".join(read(os.path.join(ROOT, "docs", "limits.md")).split())
    for claim in ("| Lookup in its own table, no labels | 365 | 115 of 118 right |", "64.9% with 2 examples for each answer, 68.1% with 5, 71.2% with 10",
                  "the lookup is right on 64 and the model on 74", "It does not read the question", "It can be wrong with a high probability",
                  "**experimental**", "406 to 365", "gives the answers it gave in 0.5.0"):
        assert claim in text, claim
    readme = " ".join(read(os.path.join(ROOT, "README.md")).split())
    assert "365 where the model as shipped is right on 300" in readme and "it is behind, 64 to 74" in readme
    assert "prompt to look, not a guarantee" in readme and "13 of 14 small sets" in readme


def test_serve_is_described_the_same_way_everywhere():
    """A tester read "for development" on one page and "run it as a service" in serve --help."""
    for path in ("docs/quickstart/python.md", "site/content/guide.md", "site/www/guide/index.html", "README.md"):
        text = read(os.path.join(ROOT, path))
        assert "for development" not in text, path
        assert "un it as a service" in text, path
    assert "Strands Decider's contract of that" in read(os.path.join(ROOT, "docs", "quickstart", "python.md"))   # why /v1/systemone
    assert "docs/guides/run-as-a-service.md" in run("serve", "--help").stdout and "$SPARROW_MODELS" in run("serve", "--help").stdout


def test_small_things_the_testers_could_not_find_are_now_said(tmp_path):
    ask = run("ask", "--help").stdout
    assert '"confidence" is that value on another scale' in ask and "no cut-off reads it" in ask
    tune = run("tune", "--help").stdout
    assert "$SPARROW_MODELS" in tune and "the held-apart rows are not in it" in tune and "sparrow-decider sort FILE.csv --model NAME" in tune
    r = tuning.render(tuning.tune_rows(TEXTS, LABELS, tmp_path / "m.sparrow", ANSWERS, question=QUESTION))
    assert "It learned from the 60 rows only: the 20 held-apart rows are not in it." in r
    doctor = run("doctor").stdout
    assert "extra fast" in doctor and "the regex package" in doctor and "nano and micro do not use it" in doctor
    guide = read(os.path.join(ROOT, "docs", "guides", "your-own-data.md"))
    assert "A new answer means tuning again" in guide and "learned from three rows in four" in guide


@pytest.mark.parametrize("path", ["README.md", "CHANGELOG.md", "docs/limits.md", "docs/guides/your-own-data.md", "docs/quickstart/python.md",
                                  "python/sparrow_decider/lookup.py", "python/sparrow_decider/sorting.py",
                                  "python/sparrow_decider/evaluate.py"])
def test_the_words_we_do_not_use_stay_out_of_what_this_round_wrote(path):
    import re
    text = read(os.path.join(ROOT, path))
    if path == "CHANGELOG.md":                                             # an older entry quotes one of the words to withdraw it
        text = text.split("## 0.5.1")[1].split("\n## ")[0]
    for word in (r"\bcalibrated\b", r"\bfastest\b", r"\bplatform\b", r"production-ready", r"enterprise-ready"):
        found = re.search(word, text, re.I)
        assert not found, f"{path} says {found.group()!r}"


def test_the_changelog_has_the_round_under_051():
    text = read(os.path.join(ROOT, "CHANGELOG.md"))
    entry = text.split("## 0.5.1")[1].split("\n## ")[0]
    for word in ("sparrow-decider sort", 'method="lookup"', "experimental", "--question", "nearest", "model2vec", "prompt to look"):
        assert word in entry, word
