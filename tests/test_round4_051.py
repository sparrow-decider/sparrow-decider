"""0.5.1, fourth round: three more blind testers, the leftovers of the third QA pass, and a check of the examples
path on public rows.

1. `sort --examples LABELLED.csv`: labelled rows as examples with no training step, and the lookup's own cut-off.
2. `eval` with fewer than 40 rows (a reduced report), and `eval` / `tune` with `--test FILE` for your own split.
3. The HTTP server refuses "method" in a request; it never ignores it.
4. `sort` and a row with more cells than the header.
5. The small leftovers: progress, line endings, one question flag, the order of a refusal, the package summary.
6. A note when an answer reads like "none of these".
7. The docs and the site say all of it, and the default path is what it was.
"""
import csv
import json
import os
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request

import numpy as np
import pytest

from sparrow_decider import Decider, choose, connect, evaluate as ev, lookup as lk, sorting, tuning
from sparrow_decider.results import default_min_probability
from sparrow_decider.server import make_server

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from labelled_rows import ANSWERS, QUESTION, rows, write_csv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = [sys.executable, "-m", "sparrow_decider.cli"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith("SPARROW_")}
ROWS = rows()
TEXTS, LABELS = [t for t, _ in ROWS], [lb for _, lb in ROWS]
NAMES = list(ANSWERS)


def run(*args, **kw):
    return subprocess.run([*CLI, *map(str, args)], capture_output=True, text=True, timeout=240, env=ENV, **kw)


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def flat(text):
    return " ".join(text.split())


def by_label(pairs):
    out = {}
    for t, lb in pairs:
        out.setdefault(lb, []).append(t)
    return out


@pytest.fixture()
def files(tmp_path):
    """answers.txt, an inbox with no labels (rows 50 to 79), and labelled files of 20, 48 and 80 rows."""
    (tmp_path / "answers.txt").write_text("".join(f"{k}={v}\n" for k, v in ANSWERS.items()))
    with open(tmp_path / "inbox.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "text"])
        w.writerows([i, t] for i, t in enumerate(TEXTS[50:]))
    write_csv(tmp_path / "twenty.csv", ROWS[:20])
    write_csv(tmp_path / "learn.csv", ROWS[:48])
    write_csv(tmp_path / "test.csv", ROWS[48:])
    write_csv(tmp_path / "all.csv")
    return tmp_path


@pytest.fixture(scope="module")
def nano():
    return Decider.load()


@pytest.fixture(scope="module")
def url():
    srv = make_server(Decider.load(), port=0)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()
    srv.server_close()


def post(url, body):
    req = urllib.request.Request(url + "/v1/systemone", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


# ---- 1. labelled rows as examples, and the lookup's own cut-off -----------------------------------------------------

def test_sort_with_examples_needs_no_method_no_answers_and_no_training(files):
    out = files / "sorted.csv"
    r = run("sort", files / "inbox.csv", "--examples", files / "twenty.csv", "--out", out)
    assert r.returncode == 0, r.stderr
    text = flat(r.stdout)
    assert "used as a lookup table only (experimental: the model is not run)" in text
    assert "answers 4: billing, shipping, sign-in, returns, the labels of the examples" in text
    assert "examples 20 labelled rows, 4 to 6 for each answer; nothing was trained" in text
    assert "cut-off 0.90, the lookup's fixed cut-off (not the model's default)" in text
    assert "were right 92 to 98% of the time in each of 40 runs" in text and "0.90 does not mean 90% on your rows" in text
    assert "3 to 7 rows in 100 at or above 0.90 were wrong" in text
    assert "with 2 to 5 rows per answer this lookup was level with tuning the model (within 1 point)" in text
    assert "method=\"lookup\" is experimental" in r.stderr                     # the one-time note still comes
    got = list(csv.DictReader(open(out, encoding="utf-8")))
    assert len(got) == 30 and all(row["answer"] in NAMES for row in got)
    for row in got:                                                            # 0.90, not the 0.55 that four answers get by default
        assert row["unsure"] == ("no" if float(row["probability"]) >= 0.9 else "yes")
    assert any(0.55 <= float(row["probability"]) < 0.9 for row in got)
    assert not [f for f in os.listdir(files) if f.endswith((".sparrow", ".part"))]


def test_sort_with_examples_gives_what_choose_gives_with_the_same_examples(files, nano):
    out = files / "sorted.csv"
    summary = sorting.sort_file(files / "inbox.csv", out, ANSWERS, examples=by_label(ROWS[:20]))
    assert (summary["method"], summary["cutoff"], summary["cutoff_set_from"], summary["experimental"]) == ("lookup", 0.9, "default", True)
    assert summary["examples"] == {"rows": 20, "by_answer": {n: LABELS[:20].count(n) for n in NAMES}}
    got = list(csv.DictReader(open(out, encoding="utf-8")))
    for row in got[:12]:
        c = nano.choose(row["text"], QUESTION, ANSWERS, method="lookup", examples=by_label(ROWS[:20]))
        assert (row["answer"], row["probability"], row["unsure"]) == (c.best, f"{c.probability:.4f}", "yes" if c.unsure else "no")
        assert c.min_probability == lk.CUTOFF == 0.9
    assert summary["answered"] + summary["left_for_a_person"] == 30


def test_the_lookup_has_its_own_cut_off_and_the_model_keeps_its_default(nano):
    text = "I was charged twice for the same order"
    assert nano.choose(text, QUESTION, ANSWERS).min_probability == default_min_probability(4) == 0.55
    assert nano.choose(text, QUESTION, ANSWERS, method="lookup").min_probability == 0.9
    assert nano.choose(text, QUESTION, ANSWERS, method="lookup", min_probability=0.3).min_probability == 0.3
    assert choose(text, QUESTION, ANSWERS, method="lookup", model="nano-general").min_probability == 0.9
    r = nano.choose("where is it", QUESTION, ANSWERS, method="lookup", min_probability=0)
    assert not r.unsure
    out = json.loads(run("ask", text, "--choice", QUESTION, *[x for k, v in ANSWERS.items() for x in ("-o", f"{k}={v}")],
                         "--method", "lookup").stdout)
    assert out["cutoff"] == 0.9 and out["unsure"] == (max(out["probabilities"].values()) < 0.9)
    plain = json.loads(run("ask", text, "--choice", QUESTION, *[x for k, v in ANSWERS.items() for x in ("-o", f"{k}={v}")]).stdout)
    assert "cutoff" not in plain and "method" not in plain                     # the model's answer is printed as it was


def test_a_cut_off_under_090_with_the_lookup_gets_the_measured_warning(files):
    r = run("sort", files / "inbox.csv", "--examples", files / "twenty.csv", "--cutoff", "0.5", "--out", files / "o.csv")
    text = flat(r.stdout)
    assert r.returncode == 0 and "Warning: 0.50 is below 0.90." in text
    assert "were right only 75 to 83% of the time" in text and "wrong more often than such a cut-off suggests" in text
    r = run("sort", files / "inbox.csv", "--options", files / "answers.txt", "--cutoff", "0.5", "--out", files / "p.csv")
    assert r.returncode == 0 and "Warning" not in r.stdout and "the lookup" not in r.stdout         # the model path says nothing new


def test_the_lowest_cut_off_is_the_rule_of_the_experiment():
    rng = np.random.default_rng(3)
    for _ in range(50):
        n = int(rng.integers(5, 60))
        top = np.round(rng.random(n), 2)                                       # ties on purpose
        right = rng.random(n) < 0.3 + 0.6 * top
        best = None
        for c in sorted(set(top.tolist())):                                    # brute force: every cut-off there is
            kept = top >= c
            if kept.sum() >= 10 and right[kept].mean() >= 0.95 - 1e-12:
                best = c
                break
        assert lk.lowest_cutoff(top, right, 0.95, 10) == best
    assert lk.lowest_cutoff(np.array([0.9] * 9), np.ones(9, bool)) is None     # fewer than 10 rows: no cut-off
    assert lk.lowest_cutoff(np.zeros(0), np.zeros(0, bool)) is None


def test_leave_one_out_is_the_lookup_with_that_row_taken_out_of_its_answer(nano):
    look = lk.Lookup.of(nano)
    pairs = ROWS[:24]
    texts, y = [t for t, _ in pairs], np.array([NAMES.index(lb) for _, lb in pairs])
    p = lk.leave_one_out(look, ANSWERS, look.encode(texts), y)
    assert p.shape == (24, 4) and np.allclose(p.sum(1), 1)
    full = by_label(pairs)
    for i in (0, 5, 11, 23):
        others = {n: [t for t in v if t != texts[i]] for n, v in full.items()}
        vectors, _ = lk.answer_vectors(look, ANSWERS, others)
        temp = lk.temperature(len(pairs) / 4)                                  # the temperature of the full set, as at use
        want = lk.probabilities(look.one(texts[i])[None], vectors, temp)[0]
        assert np.allclose(p[i], want, atol=1e-6), i


def test_cutoff_from_examples_is_opt_in_says_how_it_was_set_and_falls_back(files, nano):
    look = lk.Lookup.of(nano)
    found = lk.cutoff_from_examples(look, ANSWERS, by_label(ROWS))             # 20 examples for each answer
    assert found["set_from"] == "examples" and 0 < found["cutoff"] <= 1 and found["examples"] == 80
    assert found["at_or_above"] >= 10 and found["right"] >= 0.95 * found["at_or_above"] - 1e-9
    few = lk.cutoff_from_examples(look, ANSWERS, by_label(ROWS[:20]))          # 4 to 6 for each answer
    assert (few["cutoff"], few["set_from"]) == (0.9, "fixed") and "at least 10" in few["reason"] and "billing" in few["reason"]
    out = files / "o.csv"
    r = run("sort", files / "inbox.csv", "--examples", files / "all.csv", "--options", files / "answers.txt",
            "--cutoff", "from-examples", "--out", out, "--json")
    report = json.loads(r.stdout)
    assert report["cutoff_set_from"] == "examples" and report["cutoff"] == found["cutoff"] and report["cutoff_from_examples"]["examples"] == 80
    for row in csv.DictReader(open(out, encoding="utf-8")):
        assert row["unsure"] == ("no" if float(row["probability"]) >= found["cutoff"] else "yes")
    text = flat(sorting.render(report))
    assert "set from your 80 example rows by leaving each one out" in text and "How it was set:" in text
    assert "as low as 91.6% in one run of ten" in text and "moved by 13 to 26 points" in text
    r = run("sort", files / "inbox.csv", "--examples", files / "twenty.csv", "--cutoff", "from-examples", "--out", files / "p.csv")
    text = flat(r.stdout)
    assert r.returncode == 0 and "--cutoff from-examples was not used:" in text and "The fixed 0.90 was used in its place." in text
    for args, want in ((("--options", files / "answers.txt", "--cutoff", "from-examples"), "give them with --examples LABELLED.csv"),
                       (("--examples", files / "twenty.csv", "--cutoff", "from-the-air"), "between 0 and 1, or the words from-examples"),
                       (("--examples", files / "twenty.csv", "--cutoff", "1.5"), "--cutoff must be between 0 and 1"),
                       (("--examples", files / "twenty.csv", "--url", "http://127.0.0.1:9"), "it cannot take --url")):
        r = run("sort", files / "inbox.csv", *args, "--out", files / "q.csv")
        assert r.returncode == 2 and want in r.stderr and "Traceback" not in r.stderr, r.stderr
        assert not os.path.exists(files / "q.csv")


def test_the_sort_summary_says_which_side_of_ten_rows_per_answer_the_examples_are_on(files):
    many = flat(run("sort", files / "inbox.csv", "--examples", files / "all.csv", "--out", files / "o.csv").stdout)
    assert "You gave about 20 example rows for each answer" in many and "from 10 rows per answer tuning the model was ahead" in many
    assert "by 1.5 points at 10 and by 2.5 to 3.5 at 25" in many and "sparrow-decider tune LABELLED.csv --out NAME" in many
    assert "examples 80 labelled rows, 20 for each answer" in many


# ---- 2. eval with few rows, and your own split ---------------------------------------------------------------------

def test_eval_with_fewer_than_40_rows_is_reduced_and_says_what_is_left_out_and_why(files, nano):
    report = ev.evaluate(TEXTS[:20], LABELS[:20], ANSWERS, question=QUESTION, model=nano)
    assert report["word_count"] is None and report["comparison"] is None      # as before
    red = report["reduced"]
    assert red["rows"] == 20 and red["full_report_from"] == 40 and "would leave 5 to score on" in red["why"]
    assert red["left_out"] == ["the word-count classifier", "the table of all arms on held-apart rows", "the advice on which arm was best"]
    look, y = lk.Lookup.of(nano), np.array([NAMES.index(x) for x in LABELS[:20]])
    want = int((lk.leave_one_out(look, ANSWERS, look.encode(TEXTS[:20]), y).argmax(1) == y).sum())
    assert red["lookup_examples_leave_one_out"]["right"] == want and red["lookup_examples_leave_one_out"]["rows"] == 20
    r = run("eval", files / "twenty.csv", "--options", files / "answers.txt")
    text = flat(r.stdout)
    assert r.returncode == 0 and "A reduced report: 20 labelled rows, and the full one needs 40" in text
    assert "Left out: the word-count classifier, the table of all arms on held-apart rows and the advice on which arm was best." in text
    assert "too few to tell two methods apart" in text and f"lookup, your other rows as examples {want} of 20 right" in text
    assert "sparrow-decider sort NEW.csv --examples twenty.csv --out sorted.csv" in text
    assert "This is an estimate." in text and "sparrow-decider eval EXAMPLES.csv --test TEST.csv" in text
    assert "All arms on" not in r.stdout
    full = ev.evaluate(TEXTS, LABELS, ANSWERS, question=QUESTION, model=nano)
    assert full["reduced"] is None and "A reduced report" not in ev.render(full)


def test_eval_takes_your_own_split_and_scores_every_arm_on_the_test_rows(files, nano):
    learn, test = ROWS[:48], ROWS[48:]
    report = ev.evaluate([t for t, _ in test], [lb for _, lb in test], ANSWERS, question=QUESTION, model=nano,
                         learn_texts=[t for t, _ in learn], learn_labels=[lb for _, lb in learn])
    c = report["comparison"]
    assert (c["split"], c["held_apart"], c["learned_from"], c["seed"]) == ("yours", 32, 48, None) and report["rows"] == 32
    arms = {a["arm"]: a for a in c["arms"]}
    assert arms["sparrow"]["right"] == report["always_answering"]["right"] and arms["lookup"]["right"] == report["lookup"]["right"]
    examples = by_label(learn)
    want = sum(nano.choose(t, QUESTION, ANSWERS, method="lookup", examples=examples).best == lb for t, lb in test)
    assert arms["lookup_examples"]["right"] == want and arms["lookup_examples"]["labels_used"] == 48 == arms["word_count"]["labels_used"]
    assert report["word_count"]["held_apart"] == 32 and report["word_count"]["learned_from"] == 48
    r = run("eval", files / "learn.csv", "--test", files / "test.csv", "--options", files / "answers.txt")
    text = flat(r.stdout)
    assert r.returncode == 0, r.stderr
    assert "sparrow-decider eval: test.csv" in text and "rows 32 with a text and a label" in text
    assert "learn 48 rows of learn.csv: the arms that use labels learn from these" in text
    assert "Your own split: every arm is scored on these 32 rows, and no row was held apart." in text
    assert "All arms on your 32 test rows" in text and "took them from the 48 rows of learn.csv" in text
    assert "sparrow-decider tune learn.csv --test test.csv --out NAME" in text and "held apart." in text
    as_json = json.loads(run("eval", files / "learn.csv", "--test", files / "test.csv", "--options", files / "answers.txt",
                             "--question", QUESTION, "--json").stdout)
    assert as_json["test_file"].endswith("test.csv") and as_json["learn_rows"] == 48 and as_json["comparison"]["arms"] == c["arms"]


def test_your_own_split_works_below_40_rows_counts_rows_in_both_files_and_refuses_one_file_twice(files):
    write_csv(files / "small-learn.csv", ROWS[:12])
    write_csv(files / "small-test.csv", ROWS[8:20])                            # 4 rows are in both
    r = run("eval", files / "small-learn.csv", "--test", files / "small-test.csv", "--options", files / "answers.txt")
    text = flat(r.stdout)
    assert r.returncode == 0, r.stderr
    assert "All arms on your 12 test rows" in text and "A reduced report" not in text
    assert "4 of the 12 test rows have a text that is also in small-learn.csv" in text
    r = run("eval", files / "twenty.csv", "--test", files / "twenty.csv")
    assert r.returncode == 2 and "--test is the file to learn from" in r.stderr
    with pytest.raises(ValueError, match="one label only"):
        ev.evaluate(TEXTS[:8], LABELS[:8], ANSWERS, learn_texts=["a", "b"], learn_labels=["billing", "billing"])


def test_tune_takes_your_own_split_and_then_learns_from_every_row(files):
    out = files / "mine.sparrow"
    r = run("tune", files / "learn.csv", "--test", files / "test.csv", "--options", files / "answers.txt", "--out", out, "--quiet", "--json")
    assert r.returncode == 0, r.stderr
    report = json.loads(r.stdout)
    assert (report["split"], report["rows"], report["learned_from"], report["held_apart"]) == ("yours", 48, 48, 32)
    assert report["test_rows_also_in_learn"] == 0 and Decider.load(str(out)).cfg["tuned"]["rows"] == 48
    text = flat(tuning.render(report))
    assert "48 with a text and a label, all used in tuning; 32 test rows from test.csv, never used in tuning" in text
    assert "Right answers on the 32 test rows" in text and "It learned from all 48 rows of learn.csv; the 32 test rows are not in it." in text
    with connect(str(out)) as d:                                               # the count is the saved file's, on the test rows
        want = sum(d.choose(t, ev.QUESTION, ANSWERS, min_probability=0).best == lb for t, lb in ROWS[48:])
    assert report["after"]["right"] == want
    r = run("tune", files / "learn.csv", "--test", files / "learn.csv", "--out", files / "x.sparrow", "--quiet")
    assert r.returncode == 2 and "--test is the file to tune on" in r.stderr and not os.path.exists(files / "x.sparrow")
    r = run("tune", files / "twenty.csv", "--test", files / "test.csv", "--out", files / "y.sparrow", "--quiet")
    assert r.returncode == 2 and "at least 40 labelled rows" in r.stderr      # the 40 rows are for the tuning itself
    plain = tuning.tune_rows(TEXTS, LABELS, files / "plain.sparrow", ANSWERS, question=QUESTION)
    assert (plain["split"], plain["learned_from"], plain["held_apart"]) == ("one row in four", 60, 20)       # as it was


# ---- 3. the server never ignores "method" ---------------------------------------------------------------------------

def test_the_server_refuses_a_method_and_answers_as_before_without_one(url, nano):
    q = {"type": "choice", "instructions": QUESTION, "criteria": ANSWERS}
    state = "I was charged twice for the same order"
    status, body = post(url, {"state": state, "questions": {"q": q}})
    assert status == 200 and body["answers"]["q"] == dict(nano.ask(state, {"q": q})["q"])
    status, same = post(url, {"state": state, "questions": {"q": q}, "method": "model"})
    assert status == 200 and same["answers"] == body["answers"]
    for bad in ({"state": state, "questions": {"q": q}, "method": "lookup"},
                {"state": state, "questions": {"q": {**q, "method": "lookup"}}}):
        status, err = post(url, bad)
        assert status == 422 and err["error"]["code"] == "unsupported_method", err
        message = err["error"]["message"]
        assert "was not used and no answer was made" in message and 'method="lookup"' in message and "answers" not in err
    status, err = post(url, {"state": state, "questions": {"q": q}, "method": "magic"})
    assert status == 422 and '"magic"' in err["error"]["message"] and 'Leave "method" out' in err["error"]["message"]


# ---- 4. a row with more cells than the header -----------------------------------------------------------------------

def test_sort_lines_up_the_new_columns_when_a_row_has_more_cells_than_the_header(tmp_path):
    src = tmp_path / "in.csv"
    src.write_text("id,text\n1,I was charged twice for the same order\n5,refund my card,extra,cells\n7,where is my parcel\n")
    out = tmp_path / "out.csv"
    summary = sorting.sort_file(src, out, ANSWERS)
    lines = out.read_text().splitlines()
    assert lines[0] == "id,text,,,answer,probability,unsure"
    assert lines[2].startswith("5,refund my card,extra,cells,") and lines[1].startswith("1,I was charged twice for the same order,,,")
    got = list(csv.DictReader(open(out, encoding="utf-8")))
    assert [r["answer"] in NAMES for r in got] == [True] * 3 and all(re.fullmatch(r"0\.\d{4}|1\.0000", r["probability"]) for r in got)
    assert summary["rows_wider_than_header"] == {"count": 1, "first_rows": [3]}
    text = flat(sorting.render(summary))
    assert "1 row has more cells than the header row (the first: row 3)" in text and "so that the new columns line up in every row" in text
    even = tmp_path / "even.csv"
    even.write_text("id,text\n1,I was charged twice\n")
    summary = sorting.sort_file(even, tmp_path / "even-out.csv", ANSWERS)
    assert summary["rows_wider_than_header"]["count"] == 0 and "more cells" not in sorting.render(summary)
    assert (tmp_path / "even-out.csv").read_text().splitlines()[0] == "id,text,answer,probability,unsure"


# ---- 5. the small leftovers -----------------------------------------------------------------------------------------

def test_sort_keeps_line_endings_and_the_byte_order_mark_and_says_so_when_there_is_nothing_to_sort(tmp_path):
    crlf = tmp_path / "crlf.csv"
    crlf.write_bytes(b"\xef\xbb\xbftext\r\nI was charged twice\r\nwhere is my parcel\r\n")
    sorting.sort_file(crlf, tmp_path / "a.csv", ANSWERS)
    raw = (tmp_path / "a.csv").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbftext,answer,probability,unsure\r\n") and raw.count(b"\r\n") == 3 and raw.count(b"\n") == 3
    lf = tmp_path / "lf.csv"
    lf.write_bytes(b"text\nI was charged twice\n")
    sorting.sort_file(lf, tmp_path / "b.csv", ANSWERS)
    raw = (tmp_path / "b.csv").read_bytes()
    assert raw.startswith(b"text,answer,probability,unsure\n") and b"\r" not in raw
    empty = tmp_path / "header-only.csv"
    empty.write_text("id,text\n")
    summary = sorting.sort_file(empty, tmp_path / "c.csv", ANSWERS)
    assert summary["rows"] == 0 and "the file has a header row and no rows below it: there was nothing to sort" in sorting.render(summary)
    assert (tmp_path / "c.csv").read_text() == "id,text,answer,probability,unsure\n"


def test_sort_reports_progress_on_a_long_file(tmp_path):
    src = tmp_path / "long.csv"
    src.write_text("text\n" + "".join(f"{TEXTS[i % 80]} {i}\n" for i in range(5001)))
    seen = []
    summary = sorting.sort_file(src, tmp_path / "out.csv", ANSWERS, method="lookup", progress=lambda done, n: seen.append((done, n)))
    assert seen == [(5000, 5001)] and summary["rows"] == 5001
    assert "sort: {done} of {rows} rows done" in read("python", "sparrow_decider", "sorting.py")


def test_ask_takes_one_question_flag_once_and_names_the_flag_that_was_typed(files):
    r = run("ask", "hello", "--choice", "A?", "--question", "B?", "-o", "a=x", "-o", "b=y")
    assert r.returncode == 2 and "--choice and --question are the same flag: give the question once" in r.stderr
    r = run("ask", "hello", "--question", "B?", "-o", "a=x", "-o", "b=y")
    assert r.returncode == 0 and json.loads(r.stdout)["type"] == "choice"
    r = run("ask", "hello", "--yes-no", "Is it?", "--options", files / "answers.txt")
    assert r.returncode == 2 and "--options FILE is for --choice; a yes/no question takes no options" in r.stderr and "-o is for" not in r.stderr
    r = run("ask", "hello", "--yes-no", "Is it?", "-o", "a=x")
    assert r.returncode == 2 and "-o is for --choice and --score" in r.stderr


def test_a_bad_examples_file_is_refused_before_anything_is_said(files):
    bad = files / "bad.csv"
    write_csv(bad, [("some text", "no-such-team"), ("other text", "billing")])
    r = run("sort", files / "inbox.csv", "--examples", bad, "--options", files / "answers.txt", "--out", files / "o.csv")
    assert r.returncode == 2 and "examples names 'no-such-team', which is not one of the answers" in r.stderr
    assert "experimental" not in r.stderr and not os.path.exists(files / "o.csv")
    one = files / "one.csv"
    write_csv(one, [("some text", "billing")])
    r = run("sort", files / "inbox.csv", "--examples", one, "--out", files / "o.csv")
    assert r.returncode == 2 and "the label column of the examples holds one value only" in r.stderr


def test_the_package_summary_gives_the_model_file_and_the_download_apart():
    line = next(x for x in read("pyproject.toml").splitlines() if x.startswith("description"))
    assert "A 2.2 MB text decision model (a 3.4 MB download with two models inside)" in line and "A 3.4 MB text decision model" not in line
    assert "(in the repository, not in the package) it is behind, 64 to 74" in flat(read("README.md"))


# ---- 6. an answer that means "none of these" ------------------------------------------------------------------------

def test_a_catch_all_answer_gets_a_note_and_ordinary_answers_get_none(files):
    assert ev.catch_all(ANSWERS) == []
    assert ev.catch_all({"billing": "charges", "sign-in": "passwords", "returns": "send it back", "notes": "meeting notes"}) == []
    opts = {"billing": "charges", "escalate": "hand to a person", "none_of_these": "", "Other": "thanks, spam", "misc": "",
            "tools": "anything else the user asks", "N/A": "", "out-of-scope": ""}
    assert ev.catch_all(opts) == ["escalate", "none_of_these", "Other", "misc", "tools", "N/A", "out-of-scope"]
    with_other = files / "with-other.txt"
    with_other.write_text((files / "answers.txt").read_text() + "escalate=anything else, none of these\n")
    r = run("eval", files / "twenty.csv", "--options", with_other)
    text = flat(r.stdout)
    assert r.returncode == 0 and '"escalate" reads like a "none of these" answer' in text
    assert "it made results worse" in text and 'unsure is the nearest thing to a "none of these" that you get' in text
    assert json.loads(run("eval", files / "twenty.csv", "--options", with_other, "--json").stdout)["catch_all_answers"] == ["escalate"]
    r = run("sort", files / "inbox.csv", "--options", with_other, "--out", files / "o.csv")
    assert r.returncode == 0 and '"escalate" reads like a "none of these" answer' in flat(r.stdout)
    r = run("eval", files / "twenty.csv", "--options", files / "answers.txt")
    assert "none of these" not in r.stdout
    assert 'Do not add a described "other", "escalate" or "none of these" answer' in flat(run("sort", "--help").stdout)


# ---- 7. the docs, the site, and the default path --------------------------------------------------------------------

def test_the_docs_give_the_shortest_path_in_order_with_the_measured_caveats():
    readme = flat(read("README.md"))
    steps = ["**1. Sort it, with no labels.**", "**2. Label a few rows and use them as examples (experimental).**",
             "**3. Score it on your labelled rows.**", "**4. Tune, from 40 labelled rows.**"]
    places = [readme.index(s) for s in steps]
    assert places == sorted(places)
    for claim in ("sparrow-decider sort inbox.csv --examples labelled.csv --options answers.txt --out sorted-examples.csv",
                  "level with tuning the model (within 1 point)", "from 10 rows per answer tuning was ahead, by 1.5 points at 10 and by 2.5 to 3.5 at 25",
                  "right 92 to 98% of the time in each of 40 runs", "0.90 does not mean 90% on your rows", "--test test.csv",
                  "With fewer than 40 rows the report is reduced", '`unsure = yes` is the nearest thing to a "none of these" that you get'):
        assert claim in readme, claim
    guide = flat(read("docs", "guides", "your-own-data.md"))
    for claim in ("## The shortest path, if you have a spreadsheet", "| 1. Sort with no labels |", "| 2. Sort with a few examples (experimental) |",
                  "| 3. Score what you have |", "| 4. Tune |", '**Do not add an answer that means "none of these".**',
                  "### With a few labelled rows as examples (experimental)", "**Its cut-off is 0.90,**", "right only 75 to 83% of the time",
                  "**`--cutoff from-examples`**", "as low as 91.6% in one run of ten", "It is an estimate, not a promise of 95.",
                  "**Fewer than 40 labelled rows: a reduced report.**", "sparrow-decider eval examples.csv --test test.csv",
                  "sparrow-decider tune examples.csv --test test.csv --out desk-v1", "Uneven example sets were not tested",
                  "21 rows answered and 11 of them wrong", "**A row with more cells than the header row**"):
        assert claim in guide, claim
    limits = flat(read("docs", "limits.md"))
    for claim in ("| 60 intents: lookup in the nano file | 49.9% | 56.3% | 60.3% | 63.5% | 66.9% |",
                  "| 18 topics: `nano-general` tuned on the same rows | | 68.2% | 70.4% | 73.9% | 76.3% |", "The lookup does not beat tuning.",
                  "under 90% in all 40 runs", "10 of 21 right on our 80 made-up test rows with names only", "It is an opt-in helper, not the default.",
                  "uneven sets were not tested", '**Do not add a "none of these" answer.**'):
        assert claim in limits, claim
    assert "the shortest path is `sort` with no labels" in flat(read("docs", "quickstart", "python.md"))
    assert "**Requests that fit no tool.**" in read("docs", "quickstart", "agents.md")
    assert "the-shortest-path-if-you-have-a-spreadsheet" in read("docs", "README.md")
    for verb in ("sort", "eval", "tune"):
        assert "--test" in run(verb, "--help").stdout or verb == "sort"
    assert "With fewer than 40 labelled rows the report is reduced" in flat(run("eval", "--help").stdout)
    assert "--cutoff from-examples sets the cut-off from the examples by leaving each one out" in flat(run("sort", "--help").stdout)


def test_the_made_up_rows_show_the_lookups_cut_off_losing_and_the_guide_prints_it(nano):
    """The guide quotes these counts: on 80 made-up rows with names only, 0.90 does badly. A loss, printed."""
    report = ev.evaluate(TEXTS, LABELS, model=nano)
    at = {c["cutoff"]: c for c in report["lookup"]["cutoffs"]}
    assert (at[0.9]["answered"], at[0.9]["right"], at[0.9]["wrong"]) == (21, 10, 11) and report["lookup"]["cutoff"] == 0.9
    text = ev.render(report)
    assert "At 0.90, the cut-off the lookup uses, it answers 21 of 80: 10 right, 11 wrong." in text
    assert "At 0.55, the model's default cut-off, it would answer 67 of 80: 42 right, 25 wrong." in text
    assert "At 0.90, the cut-off the lookup uses, it answers 21 of 80: 10 right, 11 wrong." in read("docs", "guides", "your-own-data.md")
    assert "Examples or tuning? The arms above learned from about 15 labelled rows for each answer." in flat(text)


def test_the_site_shows_sort_the_released_version_and_which_server_is_in_the_package():
    facts = json.loads(read("site", "facts.json"))
    assert facts["released_version"] == "0.5.1" and facts["facts"]["edge.pkg.version"]["value"] == "0.5.1"
    home, quick = read("site", "www", "index.html"), read("site", "www", "quickstart", "index.html")
    assert "4. Sort a spreadsheet, with no code" in home and "sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv" in home
    assert "Six steps on any machine with Python. Step 4 needs no code." in home
    assert "Server: not installable yet" not in home.replace("GPU server for larger models: not installable yet", "")
    assert "GPU server for larger models: not installable yet" in home and home.count("sparrow-decider serve</code>") >= 2
    assert "The small local server for the models above, <code>sparrow-decider serve</code>, is in the package today." in home
    assert "The step with no code." in quick and "sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv" in quick
    assert "That path is experimental" in quick and "we give no figures for it here" in quick
    assert 'Add an "other" answer' not in quick and 'Add an "other" answer' not in home
    for page in (home, quick, read("site", "www", "benchmarks", "index.html")):
        assert "with version 0.5.0" not in page and "with version 0.5.1" in page
    assert "Version 0.5.1 on PyPI" in home and ">0.5.1<" in read("site", "www", "about", "index.html")
    lookup_figures = re.compile(r"92 to 98%|75 to 83%|91\.6%|within 1 point")
    for page in (home, quick):                                                 # the lookup is described there without figures
        assert not lookup_figures.search(page)


@pytest.mark.parametrize("path", ["README.md", "docs/limits.md", "docs/guides/your-own-data.md", "docs/quickstart/python.md",
                                  "docs/quickstart/agents.md", "docs/README.md", "pyproject.toml", "site/www/index.html",
                                  "site/www/quickstart/index.html", "site/content/guide.md", "python/sparrow_decider/lookup.py",
                                  "python/sparrow_decider/sorting.py", "python/sparrow_decider/evaluate.py", "python/sparrow_decider/tuning.py",
                                  "python/sparrow_decider/server.py", "CHANGELOG.md"])
def test_the_words_we_do_not_use_stay_out_of_what_round_four_wrote(path):
    text = read(*path.split("/"))
    if path == "CHANGELOG.md":
        text = text.split("## 0.5.1")[1].split("\n## ")[0]
    for word in (r"\bcalibrated\b", r"\bfastest\b", r"\bplatform\b", r"production-ready", r"enterprise-ready",
                 r"(saves?|replaces?|cuts?|fewer|reduces?) (your |the |an? )?LLM (calls?|costs?|bills?)"):
        found = re.search(word, text, re.I)
        assert not found, f"{path} says {found.group()!r}"


def test_the_changelog_has_round_four_under_051():
    entry = flat(read("CHANGELOG.md").split("## 0.5.1")[1].split("\n## ")[0])
    for words in ("sparrow-decider sort FILE.csv --examples LABELLED.csv --out sorted.csv", "**The lookup has its own cut-off: 0.90.**",
                  "sort --cutoff from-examples", "`eval` with fewer than 40 labelled rows gives a reduced report",
                  "eval EXAMPLES.csv --test TEST.csv", "`unsupported_method`", "a row with more cells than the header row",
                  "The model's own default cut-off is unchanged.", "level with tuning the bundled model (within 1 point)"):
        assert words in entry, words


def test_the_default_path_is_what_it_was_in_050():
    """The README example and the bench count, with none of the new options: the two numbers the release notes promise."""
    code = ("import sys; from sparrow_decider import choose; "
            "r = choose('I was charged twice for order 1182, I want my money back', 'Which tool fits this request?', "
            "{'flights': 'search and book flights', 'refunds': 'refund a payment', 'weather': 'forecasts for a city', "
            "'calendar': 'create or move meetings'}); print(r.value, r.probability, r.min_probability); "
            "print(sorted(m for m in sys.modules if m.startswith('sparrow_decider.') and m.split('.')[1] in ('lookup', 'sorting', 'evaluate', 'tuning')))")
    r = subprocess.run([sys.executable, "-W", "error", "-c", code], capture_output=True, text=True, env=ENV, timeout=120)
    assert r.stdout.split("\n")[:2] == ["refunds 0.9782 0.55", "[]"], r.stdout + r.stderr
    bench = run("bench", "--json")
    assert bench.returncode == 0 and '"right": 300' in bench.stdout.replace("\n", " ") or "300" in bench.stdout
