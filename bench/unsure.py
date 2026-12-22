"""How often is a decision "unsure", and are the sure ones right more often?

  python bench/unsure.py                      # both bundled models -> bench/results/unsure-NAME.json

For each question type and each minimum probability of the winning answer, reports how many cases
the model still answers and how many of those are right. "default" is the rule the package uses,
sparrow_decider.results.default_min_probability(number of options).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "python"))
BENCHES = {"robotbench_v0": "robot/robotbench_v0.jsonl", "massive_domain": "massive/massive_domain.jsonl",
           "massive_intent": "massive/massive_intent.jsonl"}
THRESHOLDS = [0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]


def top(ans: dict, expected) -> tuple[float, bool, bool]:
    """-> (probability of the winning answer, is it right, is it sure by default)."""
    from sparrow_decider import decide
    sure = not decide(ans).unsure
    if ans["type"] == "noul":
        p = ans["noul"]
        return max(p, 1 - p), (p >= 0.5) == bool(expected), sure
    probs = ans["probabilities"]
    best = max(probs, key=probs.get)
    return probs[best], best == str(expected), sure


def main():
    from sparrow_decider import Decider
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="*", default=["nano-general", "nano-robot"])
    a = ap.parse_args()
    for m in a.models:
        d = Decider.load(m)
        rep = {"model": d.name, "bench": "unsure", "note": "right / answered / n per minimum probability", "results": {}}
        for bench, path in BENCHES.items():
            groups: dict[str, list] = {}
            with open(os.path.join(HERE, path)) as f:
                for c in map(json.loads, f):
                    ans = d.ask(c["state"], {"q": c["question"]})["q"]
                    groups.setdefault(ans["type"], []).append(top(ans, c["expected"]))
            for kind, rows in sorted(groups.items()):
                sure = [ok for _, ok, s in rows if s]
                table = {"default": {"right": sum(sure), "answered": len(sure), "n": len(rows)}}
                for t in THRESHOLDS:
                    kept = [ok for p, ok, _ in rows if p >= t]
                    table[str(t)] = {"right": sum(kept), "answered": len(kept), "n": len(rows)}
                rep["results"][f"{bench}/{kind}"] = table
                print(f"{d.name:28s} {bench:15s} {kind:7s}", "  ".join(
                    f"{t}: {v['right']}/{v['answered']}" for t, v in table.items()))
        with open(os.path.join(HERE, "results", f"unsure-{d.name}.json"), "w") as f:
            json.dump(rep, f, indent=1)


if __name__ == "__main__":
    main()
