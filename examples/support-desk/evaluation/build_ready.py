"""Make the ready-made model, online-store.sparrow, and its cut-off. The rules are in PLAN.md.

  python build_ready.py --data ROUTING_DIR            # try it: scores on ABCD dev and extra-dev.csv, writes nothing
  python build_ready.py --data ROUTING_DIR --write    # also write ../online-store.sparrow and print the cut-off for desk.json

ROUTING_DIR comes from prepare_data.py. The messages are 1,000 from ABCD (seed 0) and ../extra-messages.csv.
"""
import argparse
import csv
import math
import os
from collections import defaultdict

import numpy as np

import evaluate                     # puts the desk on the path
from evaluate import desk, tune

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_WRONG, LR_WORDS = 0.05, 0.03


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def by_topic(router, rows, cutoff, probs=None):
    """Per topic: messages, sent to a team, sent to a wrong team."""
    y = router.numbers([r["team"] for r in rows])
    p = router.probs([r["message"] for r in rows]) if probs is None else probs
    sent, wrong = p.max(1) >= cutoff, p.argmax(1) != y
    out = defaultdict(lambda: [0, 0, 0])
    for r, s, w in zip(rows, sent, wrong):
        for key in (r["topic"], "ALL"):
            out[key] = [a + int(b) for a, b in zip(out[key], (1, s, s and w))]
    return dict(out), desk.summary(p, y, cutoff)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--repeat", type=int, default=2, help="how many times the author-written messages count")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", help="write the model here instead")
    a = ap.parse_args()
    router = desk.Router({**desk.load_settings(os.path.join(os.path.dirname(HERE), "desk.json")), "ready_model": None})
    abcd = [(r["message"], r["team"]) for r in evaluate.sample(evaluate.load(a.data, "train"), 0)]
    extra = [(r["message"], r["team"]) for r in read(os.path.join(os.path.dirname(HERE), "extra-messages.csv"))]
    rows = abcd + extra
    y = router.numbers([t for _, t in rows])
    tr = tune.Trainer(router.base, router.q["instructions"], router.q["criteria"], [m for m, _ in rows])
    part, fold, z = np.arange(len(rows)) < len(abcd), tune.folds(y, a.seed), np.zeros((len(rows), len(router.teams)), np.float32)

    def fit(idx):
        return tr.fit(y, np.concatenate([idx] + [idx[~part[idx]]] * (a.repeat - 1)), a.seed, lr_words=LR_WORDS)
    for k in range(tune.FOLDS):
        z[fold == k] = tr.logits(fit(np.where(fold != k)[0]), tr.X[fold == k])
    temperature = tune.best_temperature(z, y)
    held = tune.softmax(z / temperature)
    cuts = [desk.pick_cutoff(held[p].max(1), held[p].argmax(1) == y[p], MAX_WRONG) for p in (part, ~part)]
    print("temperature", round(temperature, 3), "cut-offs: ABCD part", cuts[0], "author-written part", cuts[1])
    if None in cuts:
        raise SystemExit("no safe cut-off")
    cutoff = math.ceil(max(cuts) * 100) / 100
    out = a.out or (os.path.join(os.path.dirname(HERE), "online-store.sparrow") if a.write else os.path.join(a.data, f"try-{a.repeat}-{a.seed}.sparrow"))
    tune.save(tr, fit(np.arange(len(rows))), temperature, desk.source_path(router.base_path), out, "sparrow-support-desk-online-store",
              {"question": router.q, "labels": len(rows), "teams": len(router.teams), "cutoff": cutoff,
               "data": f"ABCD v1.1 ({len(abcd)} messages, MIT, ASAPP Research) and extra-messages.csv ({len(extra)} author-written messages, Apache-2.0)"})
    router.model = router._load(out)
    print("cut-off", cutoff, "file", out)
    dev = evaluate.load(a.data, "dev")
    for name, rs in (("ABCD dev", [{**r, "topic": r["team"]} for r in dev]), ("extra-dev", read(os.path.join(HERE, "extra-dev.csv")))):
        table, s = by_topic(router, rs, cutoff)
        print(name, s)
        print("  sent to a wrong team, by topic:", {k: f"{v[2]} of {v[0]}" for k, v in table.items() if v[2]})


if __name__ == "__main__":
    main()
