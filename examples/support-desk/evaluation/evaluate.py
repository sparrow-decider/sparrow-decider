"""Run the plan in PLAN.md.

  python evaluate.py run   --data ROUTING_DIR --split dev|test --method nano --seed 0     # saves answers, scores nothing
  python evaluate.py score --data ROUTING_DIR --split dev|test --out results.json

Methods: nano, micro (as shipped and tuned), words, pieces (scikit-learn), shuffled (the control).
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import desk  # noqa: E402
import tune  # noqa: E402
from sparrow_decider import Decider  # noqa: E402
from sparrow_decider.engine import softmax  # noqa: E402

SIZES, SEEDS = (50, 200, 1000), (0, 1, 2)
SETTINGS = desk.load_settings(os.path.join(HERE, "desk-tested.json"))      # the settings at the time of the test
TEAMS = list(SETTINGS["teams"])
Q = {"type": "choice", "instructions": SETTINGS["question"], "criteria": SETTINGS["teams"]}
BASE = {"nano": "sparrow-nano-general-v1.1", "micro": "sparrow-micro-general-v1.1"}
RESAMPLES = 10_000


def load(folder, split):
    with open(os.path.join(folder, split + ".jsonl"), encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def sample(train, seed):
    return [train[i] for i in np.random.default_rng(100 + seed).permutation(len(train))[:1000]]


def sklearn_probs(kind, train, y, others):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    v = TfidfVectorizer(sublinear_tf=True, **({"ngram_range": (1, 2)} if kind == "words" else {"analyzer": "char_wb", "ngram_range": (2, 5)}))
    m = LogisticRegression(C=100, max_iter=2000).fit(v.fit_transform(train), y)
    out = []
    for texts in others:
        p = np.full((len(texts), len(TEAMS)), 1e-9)
        p[:, m.classes_] = m.predict_proba(v.transform(texts))
        out.append(np.log(p))
    return out


def run(a):
    if a.split == "test":           # opened only with committed code
        dirty = subprocess.run(["git", "status", "--porcelain", "--", os.path.dirname(HERE)], capture_output=True, text=True, cwd=HERE).stdout
        if any(not x.startswith("??") for x in dirty.splitlines()):
            raise SystemExit("commit the example before opening the test set:\n" + dirty)
    rows, texts = sample(load(a.data, "train"), a.seed), [r["message"] for r in load(a.data, a.split)]
    msgs, y = [r["message"] for r in rows], np.array([TEAMS.index(r["team"]) for r in rows])
    out = {}

    def keep(name, probs, cutoff, temperature=None):
        out[name] = {"cutoff": cutoff, "temperature": temperature, "answer": probs.argmax(1).tolist(), "probability": np.round(probs.max(1), 6).tolist()}

    if a.method in BASE:
        path = a.model or BASE[a.method]
        base = Decider.load(path)
        shipped = lambda xs: np.array([base.probs(m, Q)[3] for m in xs])  # noqa: E731
        p = shipped(msgs[:200])
        keep("shipped", shipped(texts), desk.pick_cutoff(p.max(1), p.argmax(1) == y[:200]))
    for n in SIZES:
        if a.method == "shuffled" and n != 1000:
            continue
        if a.method in ("words", "pieces"):
            f, z = tune.folds(y[:n], a.seed), np.zeros((n, len(TEAMS)))
            for k in range(tune.FOLDS):
                tr = np.where(f != k)[0]
                z[f == k] = sklearn_probs(a.method, [msgs[i] for i in tr], y[tr], [[msgs[i] for i in np.where(f == k)[0]]])[0]
            t = tune.best_temperature(z, y[:n])
            held, p = softmax(z / t), softmax(sklearn_probs(a.method, msgs[:n], y[:n], [texts])[0] / t)
            keep(str(n), p, desk.pick_cutoff(held.max(1), held.argmax(1) == y[:n]), t)
            continue
        path = a.model or BASE.get(a.method, BASE["nano"])
        lab = y[:n] if a.method != "shuffled" else np.random.default_rng(900 + a.seed).permutation(y[:n])
        tr, w, t, held, yy = tune.tune(Decider.load(path), Q["instructions"], Q["criteria"], msgs[:n], [TEAMS[i] for i in lab], a.seed)
        file = os.path.join(a.data, f"{a.method}-{a.seed}-{n}.sparrow")
        tune.save(tr, w, t, desk.source_path(path), file, "eval")
        m = Decider.load(file)      # the file a user would get, through the normal runtime
        keep(str(n), np.array([m.probs(x, Q)[3] for x in texts]), desk.pick_cutoff(held.max(1), held.argmax(1) == yy), t)
    with open(os.path.join(a.data, f"answers-{a.split}-{a.method}-{a.seed}.json"), "w") as f:
        json.dump(out, f)


def interval(d):
    """95% interval of the mean of d, resampling messages."""
    rng, m = np.random.default_rng(20261223), []
    for _ in range(RESAMPLES // 500):
        m.append(d[rng.integers(0, len(d), (500, len(d)))].mean(1))
    return [round(100 * float(x), 1) for x in np.percentile(np.concatenate(m), [2.5, 97.5])]


def score(a):
    rows = load(a.data, a.split)
    gold = np.array([TEAMS.index(r["team"]) for r in rows])
    train = load(a.data, "train")
    arms, right = {}, {}
    maj = []
    for s in SEEDS:
        for n in SIZES:
            c = np.bincount([TEAMS.index(r["team"]) for r in sample(train, s)[:n]], minlength=len(TEAMS))
            maj.append(float((gold == c.argmax()).mean()))
    for method in ("nano", "micro", "words", "pieces", "shuffled"):
        files = [os.path.join(a.data, f"answers-{a.split}-{method}-{s}.json") for s in SEEDS]
        if not all(map(os.path.exists, files)):
            continue
        got = [json.load(open(f)) for f in files]
        for key in got[0]:
            r, alone, wrong, cut = [], [], [], []
            for g in got:
                x = g[key]
                ok, p = np.array(x["answer"]) == gold, np.array(x["probability"])
                k = p >= x["cutoff"] if x["cutoff"] is not None else np.zeros(len(p), bool)
                r.append(ok)
                alone.append(float(k.mean()))
                wrong.append(float((~ok[k]).mean()) if k.any() else None)
                cut.append(x["cutoff"])
            right[method, key] = np.mean(r, 0)
            w = [x for x in wrong if x is not None]
            per = {t: round(100 * float(right[method, key][gold == i].mean()), 1) for i, t in enumerate(TEAMS)}
            arms[f"{method} {key}"] = {"accuracy": round(100 * float(np.mean(r)), 1), "by_seed": [round(100 * float(x.mean()), 1) for x in r],
                                       "ci95": interval(right[method, key]), "alone": round(100 * float(np.mean(alone)), 1), "alone_by_seed": [round(100 * x, 1) for x in alone],
                                       "wrong_alone": round(100 * float(np.mean(w)), 1) if w else None, "wrong_by_seed": [None if x is None else round(100 * x, 1) for x in wrong],
                                       "cutoffs": [None if c is None else round(c, 3) for c in cut], "per_team": per}
    diffs = {}

    def diff(a_, b_):
        if a_ in right and b_ in right:
            d = right[a_] - right[b_]
            diffs[f"{' '.join(a_)} minus {' '.join(b_)}"] = {"points": round(100 * float(d.mean()), 1), "ci95": interval(d)}
    for m in ("nano", "micro"):
        for n in map(str, SIZES):
            for other in ((m, "shipped"), ("words", n), ("pieces", n)):
                diff((m, n), other)
    diff(("micro", "1000"), ("nano", "1000"))
    out = {"split": a.split, "messages": len(gold), "most_common_team": round(100 * float(np.mean(maj)), 1), "arms": arms, "differences": diffs}
    if "nano 1000" in arms and "shuffled 1000" in arms:
        n1, d = arms["nano 1000"], diffs
        out["pass_bar"] = {"S1": n1["accuracy"] >= 70, "S2": {n: d[f"nano {n} minus nano shipped"]["ci95"][0] > 0 for n in map(str, SIZES)},
                           "S3": {n: min(d[f"nano {n} minus {b} {n}"]["ci95"][1] for b in ("words", "pieces")) >= 0 for n in map(str, SIZES)},
                           "S4": n1["alone"] >= 30, "S5": n1["wrong_alone"] is not None and n1["wrong_alone"] <= 12, "S6": arms["shuffled 1000"]["accuracy"] <= 15}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    for k, v in arms.items():
        print(f"{k:16} right {v['accuracy']:5} {v['by_seed']}  alone {v['alone']:5} {v['alone_by_seed']}  wrong {v['wrong_alone']} {v['wrong_by_seed']}  cut {v['cutoffs']}")
    print(json.dumps({k: out.get(k) for k in ("messages", "most_common_team", "differences", "pass_bar")}, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["run", "score"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--split", choices=["dev", "test"], default="dev")
    ap.add_argument("--method", choices=["nano", "micro", "words", "pieces", "shuffled"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--model", help="path of the .sparrow file, for micro")
    ap.add_argument("--out", default=os.path.join(HERE, "results.json"))
    a = ap.parse_args()
    {"run": run, "score": score}[a.step](a)
