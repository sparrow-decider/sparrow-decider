"""sparrow-decider bench: time one decision on this machine and score the bundled test requests.

No network, nothing to download, one thread. The timed workload is the one behind the published
figure (bench/results/server-cpu-c7i-large.json): one pick-one question with four answers and one
12-word message, with a counter in front so that no two messages are the same.

The numbers it prints describe the machine it ran on. They are not the published results.
"""
from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time
from importlib.metadata import version

THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
               "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS")
CHILD = "_SPARROW_BENCH_ONE_THREAD"

MESSAGE = "I was charged twice for order 1182, I want my money back"
QUESTION = {"type": "choice", "instructions": "Which team should handle this ticket?",
            "criteria": {"billing": "charges, invoices and refunds", "technical": "errors, crashes and bugs",
                         "account": "login, password and profile", "sales": "plans, pricing and upgrades"}}

PUBLISHED_ON = "one core of an Intel Xeon Platinum 8488C (AWS c7i.large), package 0.2.0, 22 December 2026"
# model name without its version -> (median ms, p95 ms), from bench/results/server-cpu-c7i-large.json
PUBLISHED_MS = {"sparrow-nano-general": (0.53, 0.67), "sparrow-micro-general": (0.94, 1.11),
                "sparrow-tiny-general": (39.0, 41.0), "sparrow-small-general": (127.0, 129.0)}
# model name -> right answers of 600, from bench/results/massive-domain-*.json
PUBLISHED_RIGHT = {"sparrow-nano-general-v1.1": 300, "sparrow-nano-robot-v1.2": 311, "sparrow-micro-general-v1.1": 381,
                   "sparrow-tiny-general-v1.0": 221, "sparrow-small-general-v1.0": 404}
# sparrow-nano-general-v1.1 at a probability of 0.9 or more, from bench/results/unsure-sparrow-nano-general-v1.1.json
PUBLISHED_BAR = {"sparrow-nano-general-v1.1": (70, 72)}
BAR = 0.9
LARGER_MODEL = "The open Strands Decider 2B, a far larger model, scores 0.86 on these requests (516 of 600). Not run here."


def cpu_name() -> str:
    """The processor's name as the system reports it, or the best the standard library has."""
    try:
        if sys.platform.startswith("linux"):
            with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if line.lower().startswith(("model name", "hardware", "cpu model")):
                        return line.split(":", 1)[1].strip()
        elif sys.platform == "darwin":
            out = subprocess.run(["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True,
                                 timeout=5).stdout.strip()
            if out:
                return out
    except (OSError, subprocess.SubprocessError, IndexError):
        pass
    return platform.processor() or f"{platform.machine() or 'unknown'} (this system gives no processor name)"


def pin_to_one_core() -> int | None:
    """Keep this process on one core where the system allows it (Linux). Returns the core, or None."""
    try:
        core = min(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {core})
        return core
    except (AttributeError, OSError, ValueError):
        return None


def time_picks(ask, picks: int, warmup: int) -> dict:
    """Median and 95th percentile of `picks` decisions, in ms, after `warmup` untimed ones."""
    for i in range(warmup):
        ask(f"{i} {MESSAGE}", {"t": QUESTION})
    ms = []
    for i in range(picks):
        message = f"{i} {MESSAGE}"
        start = time.perf_counter()
        ask(message, {"t": QUESTION})
        ms.append((time.perf_counter() - start) * 1000)
    ms.sort()
    return {"picks": picks, "warmup": warmup, "median_ms": round(ms[picks // 2], 3),
            "p95_ms": round(ms[min(picks - 1, int(picks * 0.95))], 3)}


def score_requests(ask, cases=None, question=None) -> dict:
    """Right answers on the bundled requests, with no bar and with a bar of 0.9 on the top probability."""
    if cases is None:
        from ._bench_massive import CASES as cases, QUESTION as question
    right = cleared = right_cleared = 0
    for expected, state in cases:
        ans = ask(state, {"q": question})["q"]
        ok = ans["choice"] == expected
        right += ok
        if max(ans["probabilities"].values()) >= BAR:
            cleared += 1
            right_cleared += ok
    return {"requests": len(cases), "answers_each": len(question["criteria"]), "right": right, "bar": BAR,
            "cleared_bar": cleared, "right_above_bar": right_cleared}


def run(model: str | None = None, picks: int | None = None, accuracy: bool = True) -> dict:
    """Run the benchmark in this process and return the report as a dict. Thread limits must already be set."""
    import numpy

    from . import Decider
    core = pin_to_one_core()
    d = Decider.load(model)
    try:
        size = os.path.getsize(_model_file(model))
    except OSError:
        size = None
    base = d.name.rpartition("-v")[0] or d.name
    start = time.perf_counter()
    for i in range(5):
        d.ask(f"warm {i} {MESSAGE}", {"t": QUESTION})
    slow = (time.perf_counter() - start) / 5 > 0.005       # the two larger sizes: fewer picks, as in the published run
    if picks is None:
        picks = 300 if slow else 2000
    timing = time_picks(d.ask, picks, 20 if slow else 100)
    timing["workload"] = {"question": QUESTION["instructions"], "answers": list(QUESTION["criteria"]),
                          "message": f"<counter> {MESSAGE}", "message_words": len(MESSAGE.split()),
                          "every_message_different": True}
    if base in PUBLISHED_MS:
        timing["published"] = {"median_ms": PUBLISHED_MS[base][0], "p95_ms": PUBLISHED_MS[base][1], "measured_on": PUBLISHED_ON,
                               "file": "bench/results/server-cpu-c7i-large.json"}
    report = {"command": "sparrow-decider bench", "note": "Measured on this machine. Not the published result.",
              "package": version("sparrow-decider"), "numpy": numpy.__version__, "python": platform.python_version(),
              "model": d.name, "model_file_bytes": size,
              "machine": {"cpu": cpu_name(), "logical_cores": os.cpu_count(), "system": platform.system(),
                          "release": platform.release(), "arch": platform.machine()},
              "threads": 1 if all(os.environ.get(v) == "1" for v in THREAD_VARS) else None,
              "pinned_to_core": core, "timing": timing}
    if accuracy:
        acc = score_requests(d.ask)
        acc["data"] = "Amazon MASSIVE 1.1, en-US test split, CC BY 4.0; 600 requests, none used in training"
        if d.name in PUBLISHED_RIGHT:
            acc["published"] = {"right": PUBLISHED_RIGHT[d.name], "requests": 600}
            if d.name in PUBLISHED_BAR:
                acc["published"].update(right_above_bar=PUBLISHED_BAR[d.name][0], cleared_bar=PUBLISHED_BAR[d.name][1])
        acc["larger_model"] = {"name": "Strands Decider 2B (public)", "right": 516, "requests": 600, "run_here": False}
        report["accuracy"] = acc
    return report


def _model_file(model: str | None) -> str:
    from . import _resolve
    return _resolve(model)


def _ms(x: float) -> str:
    return f"{x:.2f} ms" if x < 10 else f"{x:.0f} ms"


def render(r: dict) -> str:
    """The report as plain text."""
    m, t = r["machine"], r["timing"]
    size = f", {r['model_file_bytes'] / 1e6:.2f} MB file" if r["model_file_bytes"] else ""
    pinned = (f"the process is pinned to core {r['pinned_to_core']}" if r["pinned_to_core"] is not None
              else "the process is not pinned to a core, because this system has no call for that")
    w = t["workload"]
    lines = [
        "sparrow-decider bench: measured on this machine, just now. No network was used.",
        "",
        f"  package   sparrow-decider {r['package']}, numpy {r['numpy']}, Python {r['python']}",
        f"  model     {r['model']}{size}",
        f"  machine   {m['cpu']}, {m['logical_cores']} logical cores, {m['system']} {m['release']} {m['arch']}",
        "  threads   " + ("1: the maths library is limited to one thread" if r["threads"] == 1
                         else "NOT LIMITED: the maths library may use several threads, so these times are not comparable"),
        f"            {pinned}",
        "",
        "Time for one decision",
        f"  question  \"{w['question']}\" with {len(w['answers'])} answers: {', '.join(w['answers'])}",
        f"  message   \"{MESSAGE}\"",
        f"            {len(MESSAGE.split())} words, with a counter in front, so every message is different",
        f"  timed     {t['picks']} decisions, after {t['warmup']} to warm up",
        f"  median    {_ms(t['median_ms'])}",
        f"  p95       {_ms(t['p95_ms'])}   (95 in 100 decisions finished within this time)",
    ]
    pub = t.get("published")
    if pub:
        mine, theirs = t["median_ms"], pub["median_ms"]
        verdict = ("the same as" if round(mine, 2) == round(theirs, 2) else "slower than" if mine > theirs else "quicker than")
        lines += [
            "",
            f"  The published figure for this model is {_ms(theirs)} at the median and {_ms(pub['p95_ms'])} at p95. It was",
            f"  measured on {pub['measured_on']}.",
            f"  This machine is a different one, so its time differs: here the median is {verdict} the published one.",
        ]
    else:
        lines += ["", "  There is no published time for this model to set beside it."]
    a = r.get("accuracy")
    if a:
        lines += [
            "",
            "Right answers on subjects the model never trained on",
            f"  requests  {a['requests']} from Amazon MASSIVE 1.1 (en-US test split, CC BY 4.0), {a['answers_each']} answers each",
            f"  right     {a['right']} of {a['requests']}, when it always answers",
            f"  at {a['bar']}+   {a['cleared_bar']} of {a['requests']} reach a probability of {a['bar']} or more; "
            f"{a['right_above_bar']} of those {a['cleared_bar']} are right",
        ]
        pub = a.get("published")
        if pub:
            same = pub["right"] == a["right"] and pub.get("cleared_bar", a["cleared_bar"]) == a["cleared_bar"] \
                and pub.get("right_above_bar", a["right_above_bar"]) == a["right_above_bar"]
            bar = (f", and {pub['right_above_bar']} of {pub['cleared_bar']} at {a['bar']} or more"
                   if "cleared_bar" in pub else "")
            lines += ["",
                      f"  Published for this model: {pub['right']} of {pub['requests']}{bar}. "
                      + ("This run gives the same counts." if same else "This run gives different counts.")]
            if not same:
                lines.append("  Please open an issue with this output: the counts should not depend on the machine.")
        else:
            lines += ["", "  There is no published score for this model to set beside it."]
        lines.append(f"  {LARGER_MODEL}")
    lines += ["", "Method and result files: https://github.com/sparrow-decider/sparrow-decider/blob/main/bench/README.md"]
    return "\n".join(lines)


def main(a) -> int:
    """The `bench` verb. Starts itself again with the thread limits set, because numpy reads them when it loads."""
    if getattr(a, "url", None):
        raise ValueError("bench times a model in this process; it cannot take --url")
    if a.picks is not None and a.picks < 20:
        raise ValueError("--picks needs at least 20 decisions to give a median and a p95")
    if os.environ.get(CHILD) != "1":
        from . import _resolve
        _resolve(a.model)                                  # a wrong model name fails here, with one clear line
        env = {**os.environ, **dict.fromkeys(THREAD_VARS, "1"), CHILD: "1"}
        # the folder this package was loaded from goes last on the path, so a checkout that is not installed works too
        code = ("import sys; sys.path.append(sys.argv.pop(1)); from sparrow_decider.cli import main; "
                "sys.exit(main(sys.argv[1:]))")
        args = [sys.executable, "-c", code, os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bench"]
        args += ["--model", a.model] if a.model else []
        args += ["--picks", str(a.picks)] if a.picks is not None else []
        args += ["--skip-accuracy"] if a.skip_accuracy else []
        args += ["--json"] if a.json else []
        sys.stdout.flush()
        return subprocess.run(args, env=env).returncode
    report = run(a.model, a.picks, not a.skip_accuracy)
    print(json.dumps(report, indent=1) if a.json else render(report))
    return 0
