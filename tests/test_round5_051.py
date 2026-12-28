"""0.5.1, fifth round: the one item and the low notes of the fourth independent QA pass.

1. `sort --cutoff from-examples` prints the "below 0.90" warning when the cut-off it sets is under 0.90, with what
   the independent check measured (the share right on new rows can fall under 90%).
2. The README and the guide give steps that run as printed, one after the other.
3. A labelled file with other column names: `sort --examples` no longer recommends a flag that sort does not have.
4. `eval A.csv --test B.csv` does not print a `tune --test` command that tune would refuse.
5. The "92 to 98%" figure stands beside the draw of the independent check that fell under it.
"""
import json
import os
import subprocess
import sys

import pytest

from sparrow_decider import lookup as lk, sorting

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from labelled_rows import ANSWERS, rows, write_csv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = [sys.executable, "-m", "sparrow_decider.cli"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith("SPARROW_")}
ROWS = rows()


def run(*args, cwd=None):
    return subprocess.run([*CLI, *map(str, args)], capture_output=True, text=True, env=ENV, timeout=300, cwd=cwd)


def flat(text):
    return " ".join(text.split())


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


@pytest.fixture()
def files(tmp_path):
    (tmp_path / "answers.txt").write_text("".join(f"{k}={v}\n" for k, v in ANSWERS.items()))
    with open(tmp_path / "inbox.csv", "w", encoding="utf-8") as f:
        f.write("text\n" + "".join('"' + t.replace('"', '""') + '"\n' for t, _ in ROWS[50:]))
    write_csv(tmp_path / "labelled.csv", ROWS[:20])
    write_csv(tmp_path / "test.csv", ROWS[48:])
    write_csv(tmp_path / "all.csv")
    return tmp_path


LOW = "With the model's own default cut-off (0.41 and 0.43 in those runs), the rows the lookup answered were right only 75 to 83% of the time"
CHECKED = "the share right on new rows was under 90% in 5 draws (lowest 85.7%), where the fixed 0.90 gave 95.7% or more"


def test_a_cut_off_set_from_the_examples_gets_the_warning_a_typed_one_gets_when_it_is_under_090(files):
    r = run("sort", files / "inbox.csv", "--examples", files / "all.csv", "--options", files / "answers.txt",
            "--cutoff", "from-examples", "--out", files / "o.csv", "--json")
    report = json.loads(r.stdout)
    assert report["cutoff_set_from"] == "examples"
    typed = flat(run("sort", files / "inbox.csv", "--examples", files / "all.csv", "--options", files / "answers.txt",
                     "--cutoff", "0.5", "--out", files / "t.csv").stdout)
    assert "Warning: 0.50 is below 0.90. " + LOW in typed                     # the warning a hand-typed cut-off gets
    for cutoff, warned in ((report["cutoff"], report["cutoff"] < lk.CUTOFF), (0.5, True), (0.8999, True), (0.9, False), (0.97, False)):
        text = flat(sorting.render({**report, "cutoff": cutoff}))
        assert "set from your 80 example rows by leaving each one out" in text and "as low as 91.6% in one run of ten" in text
        assert (f"Warning: {cutoff:.2f} is below 0.90. " + LOW in text) is warned, cutoff
        assert (CHECKED in text) is warned and ("it came out under 0.90 every time" in text) is warned
    printed = flat(run("sort", files / "inbox.csv", "--examples", files / "all.csv", "--options", files / "answers.txt",
                       "--cutoff", "from-examples", "--out", files / "p.csv").stdout)
    assert ("Warning:" in printed) is (report["cutoff"] < lk.CUTOFF)
    assert "warns when it is under 0.90: there the share right can fall under 90%" in flat(run("sort", "--help").stdout)


def test_the_fixed_cut_off_and_a_fall_back_to_it_get_no_warning(files):
    plain = flat(run("sort", files / "inbox.csv", "--examples", files / "labelled.csv", "--out", files / "a.csv").stdout)
    back = flat(run("sort", files / "inbox.csv", "--examples", files / "labelled.csv", "--cutoff", "from-examples", "--out", files / "b.csv").stdout)
    assert "Warning" not in plain and "Warning" not in back and "The fixed 0.90 was used in its place." in back


def test_the_92_to_98_figure_stands_beside_the_draw_that_fell_under_it(files):
    said = "(5 examples per answer, 20 draws) it was 94 to 100% in 19 draws and 89.4% in one"
    assert "right 92 to 98% of the time in each of 40 runs, and on average that was 15 to 24%" in lk.CUTOFF_MEASURED and said in lk.CUTOFF_MEASURED
    assert said in flat(run("sort", files / "inbox.csv", "--examples", files / "labelled.csv", "--out", files / "a.csv").stdout)
    assert "one draw of 20 gave 89.4%" in flat(run("sort", "--help").stdout)
    for path in (("README.md",), ("docs", "limits.md"), ("docs", "guides", "your-own-data.md"), ("CHANGELOG.md",),
                 ("python", "sparrow_decider", "lookup.py"), ("python", "sparrow_decider", "cli.py")):
        text = flat(read(*path))
        assert text.count("92 to 98%") == text.count("89.4%") >= 1, path     # never the range without the draw under it
    for path in (("docs", "limits.md"), ("docs", "guides", "your-own-data.md"), ("CHANGELOG.md",)):
        assert "85.7%" in read(*path), path


def test_the_readme_and_guide_steps_run_as_printed_one_after_the_other(files):
    readme, guide = read("README.md"), read("docs", "guides", "your-own-data.md")
    steps = ["sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv",
             "sparrow-decider sort inbox.csv --examples labelled.csv --options answers.txt --out sorted-examples.csv",
             "sparrow-decider sort inbox.csv --model desk-v1 --out sorted-tuned.csv"]
    for step in steps:
        assert step in readme and step.replace("sparrow-decider ", "") in guide, step
    assert "`sparrow-decider tune labelled.csv --out desk-v1`" in readme and "tune rows.csv" not in readme
    assert "add `--overwrite` to the second and third" in flat(guide)
    for step in steps[:2]:                                   # typed in one folder, in order, with nothing added
        r = run(*step.split()[1:], cwd=files)
        assert r.returncode == 0 and "Traceback" not in r.stderr, step + "\n" + r.stderr
    assert os.path.exists(files / "sorted.csv") and os.path.exists(files / "sorted-examples.csv")
    again = run(*steps[0].split()[1:], cwd=files)            # the refusal itself is as it was
    assert again.returncode == 2 and "sorted.csv is already there. Pass --overwrite" in again.stderr


def test_an_examples_file_with_other_column_names_gets_a_hint_sort_can_follow(files):
    (files / "odd.csv").write_text("body,bucket\nI was charged twice,billing\nWhere is my parcel,shipping\n")
    r = run("sort", files / "inbox.csv", "--examples", files / "odd.csv", "--out", files / "o.csv")
    assert r.returncode == 2 and "Traceback" not in r.stderr and not os.path.exists(files / "o.csv")
    assert "needs a header row with the columns text and label. Its first row is: body, bucket." in r.stderr
    assert "sort has no flag to name the columns of the examples file: rename them to text and label in its header row" in flat(r.stderr)
    assert "--label-column" not in r.stderr and "--text-column NAME" not in r.stderr and "experimental" not in r.stdout.lower()
    with pytest.raises(ValueError, match="rename them to text and label"):
        sorting.read_examples(files / "odd.csv")
    same = run("eval", files / "odd.csv")                    # eval and tune have the flags, and still name them
    assert same.returncode == 2 and "--text-column NAME and --label-column NAME" in same.stderr


def test_eval_offers_tune_on_your_own_split_only_when_tune_would_take_the_file(files):
    write_csv(files / "learn.csv", ROWS[:48])
    few = flat(run("eval", files / "labelled.csv", "--test", files / "test.csv", "--options", files / "answers.txt").stdout)
    assert "sparrow-decider tune labelled.csv --test" not in few and "To see a tuned model" not in few
    assert "A tuned model is not offered here: sparrow-decider tune needs at least 40 labelled rows to tune on, and labelled.csv has 20." in few
    refused = run("tune", files / "labelled.csv", "--test", files / "test.csv", "--out", files / "m.sparrow", "--quiet")
    assert refused.returncode == 2 and "tuning needs at least 40 labelled rows" in refused.stderr      # so the old advice could not run
    enough = flat(run("eval", files / "learn.csv", "--test", files / "test.csv", "--options", files / "answers.txt").stdout)
    assert "To see a tuned model on the same 32 rows: sparrow-decider tune learn.csv --test test.csv --out NAME" in enough
    assert "A tuned model is not offered here" not in enough
