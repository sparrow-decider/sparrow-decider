"""0.5.1, sixth round: what three final blind testers found.

1. A tuned model marks off-topic text as sure. The `tune` report says so in plain words, `tune` and `eval` take
   `--off-topic FILE.csv` and count the off-topic rows that come back sure at each cut-off, and the docs no longer
   call unsure "your none of these" without saying how far that holds.
2. The README and the home page no longer tell a reader of `sort` to "expect many rows marked unsure".
3. The routing docs say that the default cut-off is too low for picking a tool, and `eval` explains what to do
   with a label that is not an answer ("handover").
Nothing changes when the new option is not used.
"""
import json
import os
import subprocess
import sys

import numpy as np
import pytest

from sparrow_decider import choose, connect
from sparrow_decider import evaluate as ev
from sparrow_decider.results import default_min_probability
from sparrow_decider.tuning import tune_rows

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from labelled_rows import ANSWERS, QUESTION, rows, write_csv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = [sys.executable, "-m", "sparrow_decider.cli"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith("SPARROW_")}
ROWS = rows()
OFF = ["happy birthday Meera, cake is in the kitchen", "what is the lunch menu today", "who won the cricket match last night",
       "the plants by the window need watering", "what is the capital of Australia", "write me a poem about autumn",
       "the lift is stuck between floors again", "can we move the team dinner to Thursday"]


def run(*args, cwd=None):
    return subprocess.run([*CLI, *map(str, args)], capture_output=True, text=True, env=ENV, timeout=300, cwd=cwd)


def flat(text):
    return " ".join(text.split())


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    d = tmp_path_factory.mktemp("round6")
    (d / "answers.txt").write_text("".join(f"{k}={v}\n" for k, v in ANSWERS.items()))
    write_csv(d / "learn.csv", ROWS[:48])
    write_csv(d / "test.csv", ROWS[48:])
    write_csv(d / "few.csv", ROWS[:20])
    with open(d / "off.csv", "w", encoding="utf-8") as f:
        f.write("id,Message\n" + "".join(f'{i},"{t}"\n' for i, t in enumerate(OFF)) + '99,""\n')
    return d


@pytest.fixture(scope="module")
def tuned(files):
    """One tuning with --off-topic, as text and as JSON (the second from the Python call, same seed)."""
    r = run("tune", files / "learn.csv", "--test", files / "test.csv", "--options", files / "answers.txt",
            "--off-topic", files / "off.csv", "--out", files / "desk.sparrow", "--quiet")
    assert r.returncode == 0, r.stderr
    texts, labels = [t for t, _ in ROWS[:48]], [x for _, x in ROWS[:48]]
    report = tune_rows(texts, labels, files / "desk2.sparrow", ANSWERS, test_texts=[t for t, _ in ROWS[48:]],
                       test_labels=[x for _, x in ROWS[48:]], off_topic=OFF, off_topic_source="off.csv")
    return r.stdout, report


def sure(model, cutoff, question=ev.QUESTION):
    """Counted the way a program would: one choose() for each off-topic row."""
    return sum(choose(t, question, ANSWERS, model=model, min_probability=0).probability >= cutoff for t in OFF)


# ---- 1. the blocker: a tuned model and off-topic text ---------------------------------------------------------------

def test_the_tune_report_warns_that_a_tuned_model_is_more_sure_on_off_topic_text(files, tuned):
    r = run("tune", files / "learn.csv", "--options", files / "answers.txt", "--out", files / "plain.sparrow", "--quiet")
    text = flat(r.stdout)
    assert r.returncode == 0
    for claim in ("Warning: tuning makes a model MORE sure on text unlike the rows it learned from",
                  "18 to 20 of the 20 came back sure after tuning and 3 before; 4 to 8 were still sure at a cut-off of 0.90",
                  'For a tuned model, unsure is not a reliable "none of these"',
                  "Test it with off-topic rows of your own: add --off-topic FILE.csv, a CSV file with a text column"):
        assert claim in text, claim
    assert "Off-topic rows:" not in r.stdout
    assert text.index("Warning: tuning makes") < text.index("Saved:")             # before the commands that use the model
    as_json = json.loads(run("tune", files / "learn.csv", "--options", files / "answers.txt", "--out", files / "plain.sparrow",
                             "--overwrite", "--quiet", "--json").stdout)
    assert as_json["warning"] == ev.TUNED_WARNING and "off_topic" not in as_json
    assert "MORE sure on text unlike its training rows" in flat(run("tune", "--help").stdout)
    # eval of a tuned model says it too
    scored = flat(run("eval", files / "test.csv", "--model", files / "plain.sparrow").stdout)
    assert "Warning: tuning makes a model MORE sure" in scored and "add --off-topic FILE.csv" in scored


def test_tune_counts_the_off_topic_rows_that_come_back_sure_before_and_after(files, tuned):
    text, report = tuned
    assert "Off-topic rows: 8 from off.csv, which should all come back unsure" in text       # the row with no text is not counted
    assert "before tuning" in text and "after tuning" in text and "(default)" in text
    assert "Warning: tuning makes a model MORE sure" in text and "add --off-topic" not in text
    o, default = report["off_topic"], default_min_probability(len(ANSWERS))
    assert o["rows"] == 8 and [c["cutoff"] for c in o["cutoffs"]] == sorted({0.5, round(default, 4), 0.7, 0.9, 0.95, 0.99})
    for c in o["cutoffs"]:
        assert c["before"] == sure(None, c["cutoff"]), c
        assert c["after"] == sure(os.fspath(files / "desk2.sparrow"), c["cutoff"]), c
    for key in ("before", "after"):
        counts = [c[key] for c in o["cutoffs"]]
        assert counts == sorted(counts, reverse=True)
    at_default = next(c for c in o["cutoffs"] if c["cutoff"] == round(default, 4))
    assert len(o["sure"]) == at_default["after"] and all(s["picked"] in ANSWERS and s["probability"] >= default for s in o["sure"])
    assert at_default["after"] >= at_default["before"]         # the finding itself, on these eight rows and this seed
    for row in o["sure"][:5]:
        assert row["text"] in OFF
    assert "Sure at the default cut-off, after tuning, the surest first:" in text or not at_default["after"]
    plain = tune_rows([t for t, _ in ROWS[:48]], [x for _, x in ROWS[:48]], files / "desk3.sparrow", ANSWERS,
                      test_texts=[t for t, _ in ROWS[48:]], test_labels=[x for _, x in ROWS[48:]])
    assert "off_topic" not in plain
    for key in ("before", "after", "word_count", "default_cutoff", "answers", "question", "rows"):
        assert plain[key] == report[key], key                   # the option changes nothing else


def test_eval_counts_the_off_topic_rows_for_the_model_and_the_lookup(files):
    args = ("eval", files / "learn.csv", "--test", files / "test.csv", "--options", files / "answers.txt")
    with_it = json.loads(run(*args, "--off-topic", files / "off.csv", "--json").stdout)
    without = json.loads(run(*args, "--json").stdout)
    o = with_it.pop("off_topic")
    assert with_it == without and "off_topic" not in without            # nothing else in the report moves
    assert o["rows"] == 8 and o["file"].endswith("off.csv") and o["lookup_examples_from"] == 48 and o["lookup_cutoff"] == 0.9
    for c in o["cutoffs"]:
        assert set(c) == {"cutoff", "sparrow", "lookup", "lookup_examples"}
        assert c["sparrow"] == sure(None, c["cutoff"]), c
    examples = {k: [t for t, x in ROWS[:48] if x == k] for k in ANSWERS}
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        look = [choose(t, ev.QUESTION, ANSWERS, method="lookup", min_probability=0).probability for t in OFF]
        look_ex = [choose(t, ev.QUESTION, ANSWERS, method="lookup", examples=examples, min_probability=0).probability for t in OFF]
    for c in o["cutoffs"]:
        assert c["lookup"] == sum(p >= c["cutoff"] for p in look), c
        assert c["lookup_examples"] == sum(p >= c["cutoff"] for p in look_ex), c
    text = run(*args, "--off-topic", files / "off.csv").stdout
    assert "Off-topic rows: 8 from off.csv, which should all come back unsure" in text
    assert "Sparrow" in text and "lookup, 48 examples" in text and "The lookup columns are experimental" in text
    assert "The other tables in this report cannot see such rows." in flat(text)
    assert "Off-topic rows" not in run(*args).stdout
    # one row in four held apart, fewer than 40 rows, and --cutoff
    held = json.loads(run("eval", files / "learn.csv", "--options", files / "answers.txt", "--off-topic", files / "off.csv", "--json").stdout)
    assert held["off_topic"]["lookup_examples_from"] == held["comparison"]["learned_from"] == 36
    few = json.loads(run("eval", files / "few.csv", "--options", files / "answers.txt", "--off-topic", files / "off.csv",
                         "--cutoff", "0.8", "--json").stdout)
    assert few["reduced"] and few["off_topic"]["lookup_examples_from"] == 20
    assert [c["cutoff"] for c in few["off_topic"]["cutoffs"]] == sorted({round(few["default_cutoff"], 4), 0.8, 0.9, 0.95, 0.99})
    # from Python
    report = ev.evaluate([t for t, _ in ROWS[:20]], [x for _, x in ROWS[:20]], ANSWERS, off_topic=OFF)
    assert report["off_topic"]["rows"] == 8 and "file" not in report["off_topic"]
    assert "Off-topic rows: 8 from your rows" in ev.render(report)


def test_an_off_topic_file_that_cannot_be_read_says_what_to_fix(files):
    (files / "odd.csv").write_text("body\nhello\n")
    (files / "none.csv").write_text("text,label\n,x\n")
    base = ("eval", files / "learn.csv", "--options", files / "answers.txt", "--off-topic")
    for name, message in (("odd.csv", "needs a header row with a text column. Its first row is: body."),
                          ("none.csv", "has no row with a text."), ("missing.csv", "there is no file at")):
        r = run(*base, files / name)
        assert r.returncode == 2 and message in r.stderr and "Traceback" not in r.stderr, (name, r.stderr)
    assert run(*base, files / "odd.csv", "--text-column", "body").returncode == 2      # learn.csv has no body column
    assert ev.read_off_topic(files / "odd.csv", "Body") == ["hello"]
    r = run("tune", files / "learn.csv", "--off-topic", files / "odd.csv", "--out", files / "never.sparrow", "--quiet")
    assert r.returncode == 2 and "needs a header row with a text column" in r.stderr and not os.path.exists(files / "never.sparrow")
    for verb in ("eval", "tune"):
        assert "--off-topic FILE.csv" in run(verb, "--help").stdout
    assert "--off-topic" not in run("sort", "--help").stdout.split("options:")[1].split("examples:")[0]


# ---- 3. a label that is not an answer -------------------------------------------------------------------------------

def test_a_label_that_means_no_answer_is_pointed_to_the_off_topic_file(files):
    write_csv(files / "handover.csv", [*ROWS[:20], ("what is the capital of Australia", "handover")])
    r = run("eval", files / "handover.csv", "--options", files / "answers.txt")
    err = flat(r.stderr)
    assert r.returncode == 2 and "Traceback" not in r.stderr
    assert "the label column holds a value that is not one of the answers: 'handover'" in err
    assert "Labels must match a name exactly." in err                                   # the old sentence is kept
    assert ("If a label means that no answer fits (out of scope, hand over to a person or an LLM), it cannot be scored as a label: "
            "move those rows to a file of their own with a text column and pass --off-topic FILE.csv") in err
    with pytest.raises(ValueError, match=r"'Billing' \(did you mean 'billing'\?\).*pass --off-topic FILE.csv"):
        ev.settle_options(ANSWERS, ["Billing"])
    assert "Rows that fit no answer: sparrow-decider eval tickets.csv --off-topic off-topic.csv" in run("eval", "--help").stdout


# ---- the docs and the site ------------------------------------------------------------------------------------------

DOCS = (("README.md",), ("docs", "guides", "your-own-data.md"), ("docs", "limits.md"))


def test_the_docs_no_longer_call_unsure_your_none_of_these_without_the_limit():
    for path in (*DOCS, ("docs", "quickstart", "agents.md"), ("site", "content", "guide.md"), ("site", "www", "_build", "pages.py"),
                 ("site", "www", "index.html"), ("site", "www", "guide", "index.html"), ("site", "www", "quickstart", "index.html"),
                 ("python", "sparrow_decider", "cli.py"), ("python", "sparrow_decider", "evaluate.py")):
        text = flat(read(*path))
        assert 'is your "none of these"' not in text and "is your &quot;none of these&quot;" not in text, path
    for path in DOCS:
        text = flat(read(*path))
        assert "18 to 20" in text and "--off-topic" in text, path
        assert "not a reliable one" in text or 'not a reliable "none of these"' in text, path
    limits = flat(read("docs", "limits.md"))
    for claim in ("## Text that fits no answer, and tuned models", "A tuned model is worse at this, not better.",
                  "| Tuned model | 0.52 (default) | 18 to 20 | 38 to 39 | 2 to 3 |", "| | 0.90 | 4 to 8 | 28 to 33 | 0 |",
                  "| | 0.99 | 0 to 2 | 18 to 26 | 0 |", "| Model as shipped | 0.52 (its default for 5 answers) | 3 | 18 | 4 |",
                  "| Lookup, the 60 rows as examples (experimental) | 0.90 (its own) | 0 | 25 | 0 |",
                  "14 of 20 off-topic messages sure after tuning", "no default has changed",
                  "No cut-off brought it to zero in all three tunings", "Not measured: tuning with off-topic rows"):
        assert claim in limits, claim
    assert "18 to 20 of the 20" in ev.TUNED_WARNING and "4 to 8" in ev.TUNED_WARNING and "and 3 before" in ev.TUNED_WARNING
    guide = flat(read("docs", "guides", "your-own-data.md"))
    assert "## Rows that fit no answer: `--off-topic`" in guide and "a label such as `handover` or `none` is refused" in guide


def test_sort_no_longer_promises_many_unsure_rows():
    for path in (("README.md",), ("docs", "guides", "your-own-data.md"), ("site", "www", "_build", "pages.py"), ("site", "www", "index.html")):
        text = flat(read(*path))
        assert "Expect many rows marked unsure" not in text and "Many rows marked unsure" not in text, path
        assert "varies widely with the task" in text, path
    readme = flat(read("README.md"))
    assert "a row marked sure can be wrong" in readme and "49 of 60 rows were marked sure and 9 of those were wrong" in readme
    assert "run `sparrow-decider eval` on them first (step 3)" in readme
    home = flat(read("site", "www", "index.html"))
    assert "a row marked sure can be wrong: run step 5 on a few labelled rows before you trust it" in home


def test_the_routing_docs_say_the_default_cut_off_is_too_low_for_tools():
    agents = flat(read("docs", "quickstart", "agents.md"))
    for claim in ("**The default cut-off is too low for picking a tool.**", "about 0.49 for 7 tools",
                  "| Model, default cut-off (0.49) | 44 | 11 | 4 |", "| Model, `min_probability=0.7` | 39 | 2 | 8 |",
                  "| Lookup with 5 examples per tool, its own 0.90 cut-off (experimental) | 35 | 0 | 10 |",
                  "11 of the 55 tool calls were wrong", "That is one tester and 70 rows.",
                  "`eval` refuses a label that is not a tool name, such as `handover`", "--off-topic out-of-scope.csv",
                  "A tuned model is more sure on requests that fit no tool, not less."):
        assert claim in agents, claim
    assert "about 0.49 for 7, where a tester saw 11 wrong picks in 55" in flat(read("docs", "guides", "langgraph.md"))


def test_the_default_path_gives_the_answers_of_0_5_0():
    tools = {"flights": "search and book flights", "refunds": "refund a payment",
             "weather": "forecasts for a city", "calendar": "create or move meetings"}
    r = choose("I was charged twice for order 1182, I want my money back", "Which tool fits this request?", tools)
    assert (r.or_else("ask a person"), r.probability) == ("refunds", 0.9782)             # the README's first example
    d = connect()
    a = ev.evaluate([t for t, _ in ROWS], [x for _, x in ROWS], ANSWERS, question=QUESTION, model=d)
    b = ev.evaluate([t for t, _ in ROWS], [x for _, x in ROWS], ANSWERS, question=QUESTION, model=d, off_topic=OFF)
    b.pop("off_topic")
    assert a == b                                                                        # the option adds one key and moves nothing
    assert np.allclose(ev.probabilities(d, OFF[:2], QUESTION, ANSWERS).sum(1), 1.0, atol=1e-3)
