"""The default cut-off of choose(), `sparrow-decider eval` and `sparrow-decider tune`.

eval and tune are for a reader with a file of labelled rows and no wish to write code. The tests hold them to
that: coverage always beside accuracy, the word-count classifier on the same held-apart rows, and no dependency
beyond numpy."""
import hashlib
import json
import os
import subprocess
import sys
import threading
import zipfile

import numpy as np
import pytest

import sparrow_decider
from sparrow_decider import Decider, _resolve, choose, connect, evaluate as ev, score, tuning, yes_no
from sparrow_decider._wordcount import WordCounts
from sparrow_decider.results import default_min_probability
from sparrow_decider.server import make_server

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from labelled_rows import ANSWERS, MESSAGES, QUESTION, rows, write_csv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = [sys.executable, "-m", "sparrow_decider.cli"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith("SPARROW_")}
TEXTS, LABELS = [t for t, _ in rows()], [lb for _, lb in rows()]
UNSURE = ("please add bulk edit for tags", "Which queue?",
          {"billing": "invoices and charges", "feature_request": "asking for a new feature", "bug": "something is broken"})


def run(*args, env=None):
    return subprocess.run([*CLI, *args], capture_output=True, text=True, timeout=180, env={**ENV, **(env or {})})


@pytest.fixture()
def models(tmp_path, monkeypatch):
    """An empty folder where tuned models are saved and found by name."""
    folder = tmp_path / "models"
    monkeypatch.setenv("SPARROW_MODELS", str(folder))
    sparrow_decider._named.cache_clear()
    yield folder
    sparrow_decider._named.cache_clear()


@pytest.fixture(scope="module")
def tuned(tmp_path_factory):
    """One tuning run on the 80 role-played rows, shared by the tests that only read it."""
    folder = tmp_path_factory.mktemp("tuned")
    report = tuning.tune_rows(TEXTS, LABELS, folder / "desk-v1.sparrow", ANSWERS, question=QUESTION)
    return report, str(folder / "desk-v1.sparrow")


# ---- 1. the default cut-off ----------------------------------------------------------------------------------

def test_with_no_cutoff_passed_a_weak_answer_has_no_value_and_best_holds_the_top_pick():
    r = choose(*UNSURE)
    assert r.value is None and r.unsure and r.best == "feature_request"
    assert r.probability < default_min_probability(3) == 0.6
    assert r.or_else("ask a person") == "ask a person"
    always = choose(*UNSURE, min_probability=0)
    assert always.value == "feature_request" and not always.unsure          # 0 always answers
    assert [default_min_probability(n) for n in (2, 3, 4)] == [0.7, 0.6, 0.55]


def test_the_default_behaviour_did_not_change():
    r = choose("User: I was charged twice for order 1182, I want my money back", "Which tool fits this request?",
               {"flights": "search and book flights", "refunds": "refund a payment", "weather": "forecasts for a city",
                "calendar": "create or move meetings"})
    assert (r.value, r.probability, r.unsure) == ("refunds", 0.9795, False)


@pytest.mark.parametrize("doc", [sparrow_decider.choose.__doc__, Decider.choose.__doc__])
def test_the_docstrings_say_that_value_can_be_none_and_name_best(doc):
    assert "value` is None" in doc and "`best`" in doc and "0.70 for two" in doc and "min_probability" in doc


def test_the_command_line_help_says_it_too():
    assert "value=None" in run("ask", "--help").stdout and "0.60 for three" in run("ask", "--help").stdout
    demo = run("demo").stdout
    assert "r.best" in demo and "default cut-off" in demo and "sparrow-decider eval" in demo


def test_the_guides_say_it_and_show_how_to_handle_the_unsure_case():
    for path in ("README.md", "docs/quickstart/python.md"):
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            text = f.read()
        assert ".unsure:" in text and ".best, " in text and "0.55 for four" in text and "even when you pass no cut-off" in text, path


def test_one_line_calls_take_a_model(tmp_path):
    robot = {"continue": "keep driving toward the goal", "dock": "go back to the charging dock"}
    assert choose("battery: 5%\nfront_obstacle_m: 6.0\npath: clear", "What next?", robot, model="nano-robot").best == "dock"
    d = connect("nano-robot")
    assert choose("battery: 5%\npath: clear", "What next?", robot, model=d).best == "dock"
    assert yes_no("x", "Is this a refund?", model="nano-general").best in (True, False)
    assert score("x", "How urgent?", ["can wait", "now"], model="nano-general").level in (0, 1)
    with pytest.raises(FileNotFoundError, match="no model"):
        choose("x", "?", ["a", "b"], model="no-such-model")


# ---- 2. the file and the answers -----------------------------------------------------------------------------

def test_read_rows_takes_the_usual_spreadsheet_shapes(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text('\ufeffLabel ; Text ;note\nbilling;"charged; twice";x\n;no label here;\nshipping;;\n\nshipping;"where is\nmy parcel";y\n',
                 encoding="utf-8")
    texts, labels, left = ev.read_rows(p)
    assert texts == ["charged; twice", "where is\nmy parcel"] and labels == ["billing", "shipping"]
    assert left == {"no_text": 1, "no_label": 1, "row_numbers": [2, 5]}
    write_csv(tmp_path / "desk.csv", [("hello", "A")], header=("message", "team"))        # what the support desk exports
    assert ev.read_rows(tmp_path / "desk.csv")[:2] == (["hello"], ["A"])


@pytest.mark.parametrize("content,why", [
    ("", "is empty"), ("words,tag\nhello,a\n", "needs a header row with the columns text and label. Its first row is: words, tag"),
    ("text,label\n,\n", "no row with both"), (b"text,label\n\xff\xfe,a\n", "not UTF-8")])
def test_read_rows_says_what_to_fix(tmp_path, content, why):
    p = tmp_path / "bad.csv"
    p.write_bytes(content if isinstance(content, bytes) else content.encode())
    with pytest.raises(ValueError, match=why):
        ev.read_rows(p)
    with pytest.raises(ValueError, match="is a folder"):
        ev.read_rows(tmp_path)


def test_read_options_from_flags_and_from_both_kinds_of_file(tmp_path):
    want = {"billing": "charges, refunds = money", "other": ""}
    assert ev.read_options(["billing = charges, refunds = money", "other"]) == want
    (tmp_path / "a.json").write_text(json.dumps({"billing": "charges, refunds = money", "other": None}))
    (tmp_path / "a.txt").write_text("# the two teams\nbilling=charges, refunds = money\n\nother\n")
    assert ev.read_options(file=tmp_path / "a.json") == ev.read_options(file=tmp_path / "a.txt") == want
    assert ev.read_options() == {}
    (tmp_path / "list.json").write_text('{"billing": 3}')
    for kw, why in (({"given": ["a=1"], "file": tmp_path / "a.txt"}, "not both"), ({"given": ["=x"]}, "needs a name"),
                    ({"given": ["a", "a=again"]}, "given twice"), ({"file": tmp_path / "none.txt"}, "cannot read"),
                    ({"file": tmp_path / "list.json"}, "one JSON object")):
        with pytest.raises(ValueError, match=why):
            ev.read_options(**kw)


def test_answers_come_from_the_labels_unless_given_and_a_stray_label_is_refused():
    assert ev.settle_options(None, ["b", "a", "b"]) == ({"b": "", "a": ""}, "labels")
    assert ev.settle_options({"a": "x", "b": None, "c": "unused"}, ["b", "a"]) == ({"a": "x", "b": "", "c": "unused"}, "given")
    assert ev.settle_options(["a", "b"], ["a"])[0] == {"a": "", "b": ""}
    with pytest.raises(ValueError, match=r"'Billing' \(did you mean 'billing'\?\).*Labels must match a name exactly"):
        ev.settle_options({"billing": "", "shipping": ""}, ["billing", "Billing"])
    with pytest.raises(ValueError, match="holds one value only"):
        ev.settle_options(None, ["a", "a"])


# ---- 3. eval -------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def report():
    return ev.evaluate(TEXTS, LABELS, ANSWERS, question=QUESTION)


def test_eval_counts_are_the_ones_choose_gives(report):
    d = connect()
    picks = [d.choose(t, QUESTION, ANSWERS, min_probability=0) for t in TEXTS]
    right = [p.best == lb for p, lb in zip(picks, LABELS)]
    assert report["rows"] == 80 and report["always_answering"] == {"answered": 80, "right": sum(right)}
    assert report["default_cutoff"] == 0.55 and [c["cutoff"] for c in report["cutoffs"]] == [0.5, 0.55, 0.7, 0.9]
    for c in report["cutoffs"]:                              # coverage beside accuracy, at every cut-off
        kept = [r for p, r in zip(picks, right) if p.probability >= c["cutoff"]]
        assert (c["answered"], c["right"], c["wrong"]) == (len(kept), sum(kept), len(kept) - sum(kept))
    at_default = sum(not d.choose(t, QUESTION, ANSWERS).unsure for t in TEXTS)      # the default rule itself
    assert next(c["answered"] for c in report["cutoffs"] if c["cutoff"] == 0.55) == at_default
    assert sum(b["rows"] for b in report["by_answer"]) == 80 and sum(b["right"] for b in report["by_answer"]) == sum(right)
    assert sum(b["picked"] for b in report["by_answer"]) == 80


def test_confident_mistakes_are_wrong_and_at_070_or_more(report):
    m = report["confident_mistakes"]
    d = connect()
    want = [(i + 1, p.best) for i, (t, lb) in enumerate(zip(TEXTS, LABELS))
            for p in [d.choose(t, QUESTION, ANSWERS)] if p.probability >= 0.7 and p.best != lb]
    assert m["probability"] == 0.7 and m["count"] == len(want) == len(m["rows"])
    assert sorted((r["row"], r["picked"]) for r in m["rows"]) == sorted(want)
    assert all(r["probability"] >= 0.7 and r["picked"] != r["label"] and r["text"] == TEXTS[r["row"] - 1] for r in m["rows"])
    names_only = ev.evaluate(TEXTS, LABELS)                 # names only: a harder job, so there is something to list
    assert names_only["answers_from"] == "labels" and names_only["descriptions"] == 0
    assert all(r["probability"] >= 0.7 for r in names_only["confident_mistakes"]["rows"])


def test_the_word_count_classifier_is_scored_on_the_same_held_apart_rows(report):
    w = report["word_count"]
    y = np.array([list(ANSWERS).index(x) for x in LABELS])
    held = ev.hold_out(y)
    assert (held == ev.hold_out(y)).all() and (held != ev.hold_out(y, seed=1)).any()         # the seed picks the rows
    assert w["held_apart"] == held.sum() == 20 and w["learned_from"] == 60
    assert [int(held[y == k].sum()) for k in range(4)] == [5, 5, 5, 5]                      # spread over the labels
    learn = [i for i in range(80) if not held[i]]
    model = WordCounts().fit([TEXTS[i] for i in learn], y[learn], 4)
    assert w["word_count_right"] == int((model.predict([TEXTS[i] for i in np.where(held)[0]]) == y[held]).sum())
    d = connect()
    assert w["sparrow_right"] == sum(d.choose(TEXTS[i], QUESTION, ANSWERS).best == LABELS[i] for i in np.where(held)[0])
    assert w["ahead"] in ("sparrow", "word-count classifier", "level")


def test_too_few_rows_to_hold_some_apart_says_so():
    r = ev.evaluate(TEXTS[:39], LABELS[:39], ANSWERS)
    assert r["word_count"] is None and "39 labelled rows are too few" in r["word_count_note"] and "needs 40" in r["word_count_note"]
    assert "Not run: 39 labelled rows are too few" in ev.render(r)
    assert ev.evaluate(TEXTS[:40], LABELS[:40], ANSWERS)["word_count"]["held_apart"] == 10


def test_compare_names_the_one_ahead_and_whether_the_gap_is_clear():
    a = np.array([True] * 30 + [False] * 10)
    assert ev.compare(a, a) == ("level", False)
    assert ev.compare(a, np.zeros(40, bool)) == ("first", True) and ev.compare(np.zeros(40, bool), a) == ("second", True)
    b = a.copy()
    b[0] = False
    assert ev.compare(a, b) == ("first", False)             # one row apart: not a finding


def test_eval_text_report_puts_coverage_beside_accuracy(tmp_path):
    f = write_csv(tmp_path / "tickets.csv")
    opts = [x for k, v in ANSWERS.items() for x in ("-o", f"{k}={v}")]
    r = run("eval", f, *opts, "--question", QUESTION)
    out = r.stdout
    assert r.returncode == 0 and r.stderr == "", r.stderr
    j = json.loads(run("eval", f, *opts, "--question", QUESTION, "--json").stdout)
    assert j["file"] == f and j["rows_left_out"] == {"no_text": 0, "no_label": 0}
    assert f"always answering     {j['always_answering']['right']} of 80 right" in out
    assert "cut-off           answered      right   wrong" in out and "0.55 (default)" in out
    for c in j["cutoffs"]:
        assert f"{c['answered']} of 80" in out
    assert "choose() returns value=None" in out and ".best still holds the top answer" in out
    assert f"Confident mistakes: {j['confident_mistakes']['count']} wrong at a probability of 0.70 or more" in out
    w = j["word_count"]
    assert f"20 of the 80 rows were held apart" in out and "learned from the other 60 rows" in out
    assert f"Sparrow                  {w['sparrow_right']:>5} of 20 right" in out
    assert f"word-count classifier    {w['word_count_right']:>5} of 20 right" in out
    assert "No network was used" in out and "writing-good-answers" in out
    assert out.isascii() and "calibrat" not in out.lower() and " ms" not in out            # no timings: this is not bench


def test_eval_names_only_says_that_descriptions_help_and_lists_rows_by_spreadsheet_number(tmp_path):
    f = write_csv(tmp_path / "tickets.csv")
    out = run("eval", f).stdout
    assert "These are names only, taken from the label column." in out and '-o "name=description" or --options FILE' in out
    j = json.loads(run("eval", f, "--json", "--cutoff", "0", "--cutoff", "0.8").stdout)
    assert [c["cutoff"] for c in j["cutoffs"]] == [0.0, 0.55, 0.8]
    assert j["cutoffs"][0]["answered"] == 80 and j["cutoffs"][0]["right"] == j["always_answering"]["right"]
    for m in j["confident_mistakes"]["rows"]:
        assert m["text"] == TEXTS[m["row"] - 2]              # row 1 is the header
        assert f"row {m['row']}" in out


def test_eval_through_a_server_gives_the_same_counts(tmp_path, report):
    srv = make_server(Decider.load(), port=0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_port}"
        remote = ev.evaluate(TEXTS, LABELS, ANSWERS, question=QUESTION, model=url)
    finally:
        srv.shutdown()
        srv.server_close()
    assert remote["model"] == url and "No network was used" not in ev.render(remote)
    assert all(remote[k] == report[k] for k in ("always_answering", "cutoffs", "word_count"))


@pytest.mark.parametrize("args,why", [
    (["eval", "no-such.csv"], "there is no file at no-such.csv"), (["eval", "{f}", "-o", "billing=x", "-o", "shipping=y"], "not one of the answers"),
    (["eval", "{f}", "--cutoff", "1.5"], "between 0 and 1"), (["eval", "{f}", "--model", "nope"], "no model 'nope'"),
    (["tune", "{f}", "--out", "sparrow-mine"], "kept for the released models"),
    (["tune", "{f}", "--out", "my model"], "cannot be a model name"),
    (["tune", "{f}", "--out", "nano-general"], "already loads"),
    (["tune", "{f}", "--out", "x", "--url", "http://127.0.0.1:9"], "cannot take --url"),
    (["tune", "{f}", "--out", "x", "--model", "nano-robot"], "cannot be tuned here"),
    (["tune", "{small}", "--out", "x"], "at least 40 labelled rows"),
    (["tune", "{f}"], "--out")])
def test_errors_are_one_line_and_nothing_is_saved(tmp_path, args, why):
    f, small = write_csv(tmp_path / "t.csv"), write_csv(tmp_path / "small.csv", rows()[:39])
    r = run(*[a.format(f=f, small=small) for a in args], env={"SPARROW_MODELS": str(tmp_path / "models")})
    assert r.returncode == 2 and why in r.stderr and "Traceback" not in r.stderr, r.stderr
    assert r.stdout == "" and not os.path.exists(tmp_path / "models")


# ---- 4. tune -------------------------------------------------------------------------------------------------

def test_tune_reports_before_and_after_beside_the_word_count_classifier_on_the_same_rows(tuned):
    r, path = tuned
    y = np.array([list(ANSWERS).index(x) for x in LABELS])
    held = ev.hold_out(y)
    apart = [TEXTS[i] for i in np.where(held)[0]]
    assert (r["rows"], r["learned_from"], r["held_apart"]) == (80, 60, 20) and r["started_from"] == "sparrow-nano-general-v1.1"
    start, after = connect(), connect(path)
    assert r["before"]["right"] == sum(start.choose(t, QUESTION, ANSWERS).best == lb for t, lb in zip(apart, np.array(LABELS)[held]))
    assert r["after"]["right"] == sum(after.choose(t, QUESTION, ANSWERS).best == lb for t, lb in zip(apart, np.array(LABELS)[held]))
    assert r["word_count"]["right"] == ev.evaluate(TEXTS, LABELS, ANSWERS, question=QUESTION)["word_count"]["word_count_right"]
    assert r["after"]["right"] >= r["before"]["right"] and r["after"]["right"] >= 15          # these rows are easy to learn
    assert r["tuning_helped"] == (r["after"]["right"] > r["before"]["right"])
    for c in r["after"]["cutoffs"] + r["before"]["cutoffs"]:
        assert c["answered"] == c["right"] + c["wrong"] <= 20
    assert r["ahead"] == ("level" if r["after"]["right"] == r["word_count"]["right"] else
                          "tuned model" if r["after"]["right"] > r["word_count"]["right"] else "word-count classifier")


def test_the_tuned_model_is_an_ordinary_model_file_that_remembers_its_question(tuned):
    r, path = tuned
    assert r["saved"] == path and r["saved_bytes"] == os.path.getsize(path) and not os.path.exists(path + ".part")
    with zipfile.ZipFile(path) as z:
        cfg = json.loads(z.read("config.json"))
    assert cfg["name"] == "desk-v1" and cfg["tuned_from"] == "sparrow-nano-general-v1.1"
    assert cfg["tuned"]["question"] == QUESTION and cfg["tuned"]["options"] == ANSWERS and cfg["tuned"]["rows"] == 60
    again = ev.evaluate(TEXTS, LABELS, model=path)          # no question and no answers given: the model's own are used
    assert again["question"] == QUESTION and again["answers"] == ANSWERS and again["tuned_model"]
    assert "A tuned model scores too well on the rows it learned from" in ev.render(again)
    assert again["word_count"]["sparrow_right"] == r["after"]["right"]       # the same seed holds the same rows apart


def test_tuning_leaves_the_model_it_started_from_alone(tmp_path):
    source = _resolve(None)
    with open(source, "rb") as f:
        before = hashlib.sha256(f.read()).hexdigest()
    tuning.tune_rows(TEXTS[:48], LABELS[:48], tmp_path / "t.sparrow", ANSWERS)
    with open(source, "rb") as f:
        assert hashlib.sha256(f.read()).hexdigest() == before
    assert choose("User: I was charged twice for order 1182, I want my money back", "Which tool fits this request?",
                  {"flights": "search and book flights", "refunds": "refund a payment", "weather": "forecasts for a city",
                   "calendar": "create or move meetings"}).probability == 0.9795


def test_tune_command_saves_under_a_name_that_model_and_choose_load(tmp_path, models):
    f = write_csv(tmp_path / "tickets.csv")
    env = {"SPARROW_MODELS": str(models)}
    opts = tmp_path / "answers.json"
    opts.write_text(json.dumps(ANSWERS))
    r = run("tune", f, "--out", "desk-v1", "--options", str(opts), "--question", QUESTION, env=env)
    out = r.stdout
    assert r.returncode == 0, r.stderr
    saved = str(models / "desk-v1.sparrow")
    assert os.path.isfile(saved) and f"Saved: {os.path.abspath(saved)}" in out
    assert "60 to learn from, 20 held apart and never used in tuning" in out
    assert "before tuning" in out and "after tuning" in out and "word-count classifier" in out and "of 20" in out
    assert "learned from the same 60 rows" in out and "0.55 (default)" in out
    assert "sparrow-decider eval other-rows.csv --model desk-v1" in out and "model='desk-v1')" in out
    assert "tuned for this one question with these answers" in out and "Score it only on rows it did not learn from" in out
    assert out.isascii() and "calibrat" not in out.lower() and " ms" not in out
    # by name: from Python, from --model, and listed
    text = "Hello, the tracking page has not moved for a week"
    assert choose(text, QUESTION, ANSWERS, model="desk-v1").best == connect("desk-v1").choose(text, QUESTION, ANSWERS).best
    assert connect("desk-v1").name == "desk-v1" and _resolve("desk-v1") == saved
    ask = run("ask", text, "--model", "desk-v1", "--choice", QUESTION, *[x for k, v in ANSWERS.items() for x in ("-o", f"{k}={v}")], env=env)
    assert json.loads(ask.stdout)["choice"] == "shipping"
    assert "desk-v1" in run("models", env=env).stdout.split()
    assert json.loads(run("eval", f, "--model", "desk-v1", "--json", env=env).stdout)["question"] == QUESTION
    # a second run does not replace it unless asked
    again = run("tune", f, "--out", "desk-v1", "--options", str(opts), env=env)
    assert again.returncode == 2 and "is already there. Pass --overwrite" in again.stderr
    j = json.loads(run("tune", f, "--out", "desk-v1", "--options", str(opts), "--question", QUESTION, "--overwrite", "--json", env=env).stdout)
    assert j["saved"] == os.path.abspath(saved) and j["loads_by_name"] and j["name"] == "desk-v1" and j["file"] == f
    assert {"before", "after", "word_count", "ahead", "gap_is_clear", "tuning_helped", "rows_left_out"} <= set(j)


def _tune_report(before, after, wc, clear=False):
    return {"package": "0.5.0", "file": "t.csv", "saved": "/x/desk.sparrow", "name": "desk", "loads_by_name": True, "saved_bytes": 2_200_000,
            "started_from": "sparrow-nano-general-v1.1", "question": "Q?", "answers": {"a": "", "b": ""}, "rows": 80,
            "learned_from": 60, "held_apart": 20, "before": {"right": before, "cutoffs": []},
            "after": {"right": after, "cutoffs": [{"cutoff": 0.7, "answered": 9, "right": 8, "wrong": 1}]},
            "word_count": {"right": wc}, "default_cutoff": 0.7, "tuning_helped": after > before,
            "ahead": "level" if after == wc else "tuned model" if after > wc else "word-count classifier", "gap_is_clear": clear}


def test_tune_says_plainly_when_the_word_count_classifier_is_ahead_or_tuning_did_not_help():
    out = tuning.render(_tune_report(10, 14, 17))
    assert "The word-count classifier is ahead of the tuned model on these rows: 17 right against 14." in out
    assert "With 20 rows a gap of this size can be chance" in out
    assert "a word-count classifier is the better tool for this job" in out and "Tuning did not help" not in out
    clear = tuning.render(_tune_report(10, 6, 19, clear=True))
    assert "The word-count classifier is ahead" in clear and "can be chance" not in clear
    assert "Tuning did not help on these rows: 6 right after, 10 before." in clear
    assert "nothing here says it is" in clear and "9 of 20" in clear
    ahead = tuning.render(_tune_report(10, 18, 15))
    assert "The tuned model is ahead of the word-count classifier on these rows: 18 right against 15." in ahead
    assert "level on these rows: 15 right each" in tuning.render(_tune_report(10, 15, 15))


def test_eval_says_plainly_when_the_word_count_classifier_is_ahead(report):
    r = {**report, "word_count": {"held_apart": 20, "learned_from": 60, "sparrow_right": 9, "word_count_right": 18,
                                  "ahead": "word-count classifier", "gap_is_clear": True, "seed": 0}}
    out = ev.render(r).split("Beside a lookup")[0]           # the word-count section; the sections after it have their own tests
    assert "The word-count classifier is ahead on these rows." in out and "can be chance" not in out
    assert "a word-count classifier is the better tool for this job" in out
    r["word_count"].update(sparrow_right=18, word_count_right=17, ahead="sparrow", gap_is_clear=False)
    out = ev.render(r).split("Beside a lookup")[0]
    assert "Sparrow is ahead on these rows." in out and "With 20 rows a gap of this size can be chance" in out


def test_a_name_saved_by_tune_is_found_exactly_and_released_names_still_resolve(models):
    models.mkdir()
    for stem in ("desk", "desk-v2", "sparrow-desk-v9"):
        with open(_resolve("nano-robot"), "rb") as src, open(models / f"{stem}.sparrow", "wb") as dst:
            dst.write(src.read())
    assert _resolve("desk") == str(models / "desk.sparrow")                  # not the newest file that starts with sparrow-desk
    assert _resolve("desk-v2.sparrow") == str(models / "desk-v2.sparrow")
    assert os.path.basename(_resolve("nano-robot")) == "sparrow-nano-robot-v1.2.sparrow"
    assert os.path.basename(_resolve("sparrow-nano-general-v1.1")) == "sparrow-nano-general-v1.1.sparrow"
    assert tuning.target_path("desk-v3") == (str(models / "desk-v3.sparrow"), "desk-v3", True)
    assert tuning.target_path(str(models / "sub" / "m"))[::2] == (str(models / "sub" / "m.sparrow"), False)


# ---- 5. no new dependency, and the example uses the package --------------------------------------------------

def test_eval_and_tune_import_nothing_beyond_numpy_and_the_standard_library():
    code = ("import sys; import sparrow_decider.evaluate, sparrow_decider.tuning, sparrow_decider._wordcount; "
            "std = set(sys.stdlib_module_names) | {'numpy', 'sparrow_decider', 'regex'}; "     # regex: the optional `fast` extra
            
            "print(sorted({m.split('.')[0] for m in sys.modules} - std - {'_distutils_hack', 'sitecustomize', 'usercustomize'}))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=ENV)
    extra = [m for m in json.loads(r.stdout.replace("'", '"')) if not m.startswith(("_", "__editable"))]
    assert r.returncode == 0 and extra == [], (extra, r.stderr)
    with open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8") as f:
        assert 'dependencies = ["numpy>=1.22"]' in f.read()


def test_the_support_desk_example_tunes_through_the_package():
    sys.path.insert(0, os.path.join(ROOT, "examples", "support-desk"))
    import tune
    import wordcount
    assert tune.Trainer is tuning.Trainer and tune.tune is tuning.tune and tune.save is tuning.save
    assert wordcount.WordCounts is WordCounts


def test_the_guide_has_the_before_and_after_and_says_what_rewording_does_to_the_test():
    with open(os.path.join(ROOT, "docs", "guides", "your-own-data.md"), encoding="utf-8") as f:
        text = f.read()
    assert "## Writing good answers" in text and "14 of 32" in text and "23 of 32" in text
    assert "overstated" in text and "sparrow-decider eval" in text and "sparrow-decider tune" in text
    assert ev.ANSWERS_DOC.endswith("docs/guides/your-own-data.md#writing-good-answers")
