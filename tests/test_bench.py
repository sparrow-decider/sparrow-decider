"""sparrow-decider bench: one thread, the published workload, and an honest report whatever the result."""
import copy
import json
import os
import subprocess
import sys

import pytest

from sparrow_decider import bench
from sparrow_decider._bench_massive import CASES, QUESTION

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = [sys.executable, "-m", "sparrow_decider.cli"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("SPARROW_", "_SPARROW_")) and k not in bench.THREAD_VARS}


def run(*args):
    return subprocess.run([*CLI, *args], capture_output=True, text=True, timeout=120, env=ENV)


@pytest.fixture(scope="module")
def report():
    r = run("bench", "--json", "--picks", "60")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_the_bundled_requests_are_the_ones_in_the_repository():
    with open(os.path.join(ROOT, "bench", "massive", "massive_domain.jsonl"), encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    assert len(CASES) == 600 and [(r["expected"], r["state"]) for r in rows] == CASES
    assert all(r["question"] == QUESTION for r in rows)


def test_the_workload_is_the_published_one():
    """Same question and message as bench/server_cpu.py, which made the published figure."""
    with open(os.path.join(ROOT, "bench", "server_cpu.py"), encoding="utf-8") as f:
        script = f.read()
    assert f'short="{bench.MESSAGE}"' in script
    assert json.dumps(bench.QUESTION, separators=(",", ":")) in script
    assert len(bench.QUESTION["criteria"]) == 4


def test_published_figures_match_the_result_files():
    with open(os.path.join(ROOT, "bench", "results", "server-cpu-c7i-large.json"), encoding="utf-8") as f:
        cpu = json.load(f)
    assert cpu["threads"] == 1 and cpu["cpu"] in bench.PUBLISHED_ON.replace("Intel ", "Intel(R) ").replace(
        "Xeon ", "Xeon(R) ") and cpu["version"] in bench.PUBLISHED_ON
    nano = cpu["models"]["nano-general(bundled)"]["short_11_words"]
    assert bench.PUBLISHED_MS["sparrow-nano-general"] == (round(nano["p50"], 2), round(nano["p95"], 2))
    for name, right in bench.PUBLISHED_RIGHT.items():
        with open(os.path.join(ROOT, "bench", "results", f"massive-domain-{name}.json"), encoding="utf-8") as f:
            got = json.load(f)
        assert (got["right"], got["n"]) == (right, 600), name
    with open(os.path.join(ROOT, "bench", "results", "unsure-sparrow-nano-general-v1.1.json"), encoding="utf-8") as f:
        at = json.load(f)["results"]["massive_domain/choice"]["0.9"]
    assert bench.PUBLISHED_BAR["sparrow-nano-general-v1.1"] == (at["right"], at["answered"])


def test_one_thread_and_the_machine_are_reported(report):
    assert report["threads"] == 1 and report["model"] == "sparrow-nano-general-v1.1"
    assert report["machine"]["cpu"] and report["machine"]["logical_cores"] >= 1
    assert report["package"] and report["numpy"] and report["python"]
    if sys.platform.startswith("linux"):
        assert report["pinned_to_core"] is not None
    t = report["timing"]
    assert t["picks"] == 60 and t["warmup"] > 0 and 0 < t["median_ms"] <= t["p95_ms"]
    assert t["workload"]["every_message_different"] and len(t["workload"]["answers"]) == 4
    assert t["published"]["median_ms"] == 0.53 and "Xeon Platinum 8488C" in t["published"]["measured_on"]
    assert "Not the published result" in report["note"]


def test_the_score_is_the_published_one(report):
    a = report["accuracy"]
    assert (a["right"], a["requests"], a["right_above_bar"], a["cleared_bar"]) == (300, 600, 70, 72)
    assert a["published"] == {"right": 300, "requests": 600, "right_above_bar": 70, "cleared_bar": 72}
    assert a["larger_model"]["right"] == 516 and a["larger_model"]["run_here"] is False


def test_text_names_the_published_machine_and_says_this_one_differs():
    r = run("bench", "--picks", "40", "--skip-accuracy")
    assert r.returncode == 0, r.stderr
    out = r.stdout
    for text in ("measured on this machine", "Intel Xeon Platinum 8488C", "0.53 ms", "so its time differs", "median", "p95",
                 "logical cores", "sparrow-nano-general-v1.1", "limited to one thread"):
        assert text in out, out
    assert "Right answers" not in out
    assert out.isascii()


@pytest.mark.parametrize("median,p95,word", [(5.317, 9.004, "slower than"), (0.112, 0.2, "quicker than"),
                                              (0.531, 0.7, "the same as")])
def test_a_slower_result_is_printed_as_measured(report, median, p95, word):
    r = copy.deepcopy(report)
    r["timing"].update(median_ms=median, p95_ms=p95)
    out = bench.render(r)
    assert f"median    {median:.2f} ms" in out and f"p95       {p95:.2f} ms" in out
    assert f"here the median is {word} the published one" in out
    assert "0.53 ms at the median" in out


def test_different_counts_are_said_plainly(report):
    r = copy.deepcopy(report)
    r["accuracy"]["right"] = 297
    out = bench.render(r)
    assert "297 of 600" in out and "This run gives different counts." in out and "open an issue" in out


def test_threads_not_limited_is_said(report):
    r = copy.deepcopy(report)
    r["threads"] = None
    assert "NOT LIMITED" in bench.render(r)


def test_time_picks_orders_and_counts():
    calls = []
    t = bench.time_picks(lambda state, q: calls.append(state), picks=40, warmup=5)
    assert len(calls) == 45 and len(set(calls[5:])) == 40 and t["median_ms"] <= t["p95_ms"]


def test_score_requests_counts_the_bar():
    q = {"type": "choice", "instructions": "?", "criteria": {"a": "", "b": ""}}
    answers = {"s1": ("a", 0.95), "s2": ("a", 0.95), "s3": ("b", 0.6)}

    def ask(state, questions):
        pick, p = answers[state]
        return {"q": {"choice": pick, "probabilities": {pick: p, "other": round(1 - p, 4)}}}

    got = bench.score_requests(ask, [("a", "s1"), ("b", "s2"), ("b", "s3")], q)
    assert (got["right"], got["cleared_bar"], got["right_above_bar"], got["requests"]) == (2, 2, 1, 3)


@pytest.mark.parametrize("args,text", [
    (["bench", "--url", "http://127.0.0.1:9"], "cannot take --url"),
    (["bench", "--picks", "3"], "at least 20"),
    (["bench", "--model", "nope"], "no model 'nope'")])
def test_errors_are_one_line(args, text):
    r = run(*args)
    assert r.returncode == 2 and text in r.stderr and "Traceback" not in r.stderr and r.stdout == ""


def test_other_model_has_no_published_time():
    r = run("--model", "nano-robot", "bench", "--picks", "30", "--skip-accuracy")
    assert r.returncode == 0 and "no published time for this model" in r.stdout
