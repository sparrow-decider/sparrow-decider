"""Compile drone_safety.json and rules.py into one small C header. Needs only numpy.

    python examples/drone/compile_drone.py          # writes examples/drone/generated/

The labels come from rules.py. No larger model is involved, so this copies written rules into a small
network. It is not learned behaviour.
"""
import argparse
import json
import random
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "training")]
import pico_compile  # noqa: E402
import rules  # noqa: E402

SPEC = json.loads((HERE / "drone_safety.json").read_text())
EDGES = {"battery_v": (3.3, 3.5, 3.6), "tilt_deg": (25, 35, 60, 70), "link_age_s": (0.5, 2.0, 3.0), "thrust": (0.05,)}


def sample(rng, near):
    """A random state. With near, one reading is moved close to a threshold, where mistakes happen."""
    s = {k: rng.uniform(*r) for k, r in rules.RANGES.items()}
    s["mode"] = rng.choice(rules.MODES)
    if near:
        k = rng.choice(["battery_v", "tilt_deg", "link_age_s", "thrust", "tilt_deg", "battery_v"])
        lo, hi = rules.RANGES[k]
        s[k] = min(hi, max(lo, rng.choice(EDGES[k]) + rng.gauss(0, (hi - lo) * 0.02)))
        if k == "tilt_deg":
            s["thrust"] = max(s["thrust"], 0.2)
    return s


def train(X, Y, hidden, epochs, seed, lr=3e-3):
    """Adam on a three-layer network, in numpy, so the example needs no torch."""
    rng = np.random.RandomState(seed)
    dims = [X.shape[1], hidden, hidden, Y.shape[1]]
    W = [rng.randn(o, i).astype(np.float32) * np.sqrt(2.0 / i) for i, o in zip(dims, dims[1:])]
    B = [np.zeros(o, np.float32) for o in dims[1:]]
    m, v, t = [np.zeros_like(p) for p in W + B], [np.zeros_like(p) for p in W + B], 0
    for ep in range(epochs):
        step = lr * (0.5 * (1 + np.cos(np.pi * ep / epochs)) * 0.95 + 0.05)
        order = rng.permutation(len(X))
        for i in range(0, len(X), 256):
            xb, yb = X[order[i:i + 256]], Y[order[i:i + 256]]
            hs = [xb]
            for j in range(3):
                z = hs[-1] @ W[j].T + B[j]
                hs.append(np.maximum(z, 0) if j < 2 else z)
            z = hs[-1] - hs[-1].max(1, keepdims=True)
            d = (np.exp(z) / np.exp(z).sum(1, keepdims=True) - yb) / len(xb)
            gW, gB = [None] * 3, [None] * 3
            for j in (2, 1, 0):
                gW[j], gB[j] = d.T @ hs[j], d.sum(0)
                if j:
                    d = (d @ W[j]) * (hs[j] > 0)
            t += 1
            for k, (p, g) in enumerate(zip(W + B, gW + gB)):
                m[k] = 0.9 * m[k] + 0.1 * g
                v[k] = 0.999 * v[k] + 0.001 * g * g
                p -= step * (m[k] / (1 - 0.9 ** t)) / (np.sqrt(v[k] / (1 - 0.999 ** t)) + 1e-8)
    return list(zip(W, B))


def valid_floats(header):
    """The emitter prints a whole number such as an exact zero as `0f`, which is not valid C. Make it `0.0f`."""
    return re.sub(r"(?<=[,{])(-?\d+)f(?=[,}])", r"\1.0f", header)


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--n", type=int, default=120000, help="states to sample; the last tenth is held out")
    a.add_argument("--hidden", type=int, default=32)
    a.add_argument("--epochs", type=int, default=60)
    a.add_argument("--seed", type=int, default=0)
    a.add_argument("--out", type=Path, default=HERE / "generated")
    a = a.parse_args()
    rng = random.Random(a.seed)
    states = [sample(rng, near=i % 2 == 1) for i in range(a.n)]
    X = np.array([pico_compile.featurize(SPEC, s) for s in states], np.float32)
    gold = np.array([rules.severity(rules.rule_action(s)) for s in states])
    cut = int(a.n * 0.9)
    layers = train(X[:cut], np.eye(4, dtype=np.float32)[gold[:cut]], a.hidden, a.epochs, a.seed)
    pred, gold = pico_compile.forward(layers, X[cut:]).argmax(1), gold[cut:]
    report = {"labels": "rules.py, no larger model", "states": a.n, "held_out": len(gold), "hidden": a.hidden,
              "epochs": a.epochs, "seed": a.seed, "params": int(sum(w.size + b.size for w, b in layers)),
              "agree_with_rules": int((pred == gold).sum()), "less_severe_than_rules": int((pred < gold).sum()),
              "more_severe_than_rules": int((pred > gold).sum())}
    a.out.mkdir(parents=True, exist_ok=True)
    header = a.out / "sparrow_pico_drone.h"
    pico_compile.emit_c(SPEC, {"action": (SPEC["questions"]["action"], layers, 1.0)}, str(header))
    header.write_text(valid_floats(header.read_text()))
    np.savez(a.out / "drone_heads.npz", **{f"action_{i}_{t}": p for i, (w, b) in enumerate(layers) for t, p in (("w", w), ("b", b))})
    (a.out / "report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
