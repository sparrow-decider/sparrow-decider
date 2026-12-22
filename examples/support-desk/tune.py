"""Tune a sparrow nano or micro model on your own labelled messages. numpy only, runs on a CPU.

The result is an ordinary .sparrow file. It is tuned for one question with one list of answers, so ask it
only that question; use the untuned model for everything else.
"""
from __future__ import annotations

import io
import json
import math
import os
import zipfile
from typing import Mapping, Sequence

import numpy as np

from sparrow_decider import Decider
from sparrow_decider.engine import gelu, softmax

EPOCHS, BATCH, LR_HEAD, LR_WORDS, DROP_WORDS, FOLDS = 30, 32, 3e-4, 6e-2, 0.4, 5   # chosen on ABCD dev, see evaluation/


def _gelu_slope(x):
    cdf = 0.5 * (1.0 + np.vectorize(math.erf, otypes=[np.float32])(x / math.sqrt(2.0))) if x.size < 64 else None
    if cdf is None:                          # same approximation as the runtime
        s, a = np.sign(x), np.abs(x) / math.sqrt(2.0)
        t = 1.0 / (1.0 + 0.3275911 * a)
        y = (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t
        cdf = 0.5 * (1.0 + s * (1.0 - y * np.exp(-a * a)))
    return cdf + x * np.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def _unit(z):
    size = np.maximum(np.linalg.norm(z, axis=-1, keepdims=True), 1e-12)
    return z / size, size


def _unit_back(g, unit, size):
    return (g - (g * unit).sum(-1, keepdims=True) * unit) / size


class Trainer:
    """The nano/micro network for one choice question, with gradients."""

    def __init__(self, model: Decider, question: str, options: Mapping[str, str], messages: Sequence[str]):
        st = model.static
        if st is None or st.kv or model.cfg.get("arch") != "static":
            raise ValueError(f"{model.name} cannot be tuned here. Use sparrow-nano-general or sparrow-micro-general.")
        enc = lambda t: st.tok.encode(t.strip(), st.max_len) or [0]  # noqa: E731
        self.model, self.enc = model, enc
        self.names = list(options)
        opt_ids, q_ids = [enc(f"{n} {d or ''}") for n, d in options.items()], enc(question)
        msg_ids = [enc(m) for m in messages]
        self.rows = np.array(sorted({i for ids in (*opt_ids, q_ids, *msg_ids) for i in ids}))
        self.at = {int(r): i for i, r in enumerate(self.rows)}
        self.O, self.Q, self.X = self.bag(opt_ids), self.bag([q_ids]), self.bag(msg_ids)
        w = st.w
        self.start = {"E": np.array(st.emb[self.rows], np.float32),
                      **{k: w[k].astype(np.float32).copy() for k in w if k.startswith("mlp.")}}
        self.kind = w["kind.weight"][1].astype(np.float32)

    def bag(self, seqs):
        x = np.zeros((len(seqs), len(self.rows)), np.float32)
        for r, ids in enumerate(seqs):
            for i in ids:
                x[r, self.at[int(i)]] += 1.0
        return x / np.maximum(x.sum(1, keepdims=True), 1.0)

    def forward(self, p, X):
        s, ns = _unit(X @ p["E"])
        q, nq = _unit(self.Q @ p["E"] + self.kind)
        o, no = _unit(self.O @ p["E"])
        om = o.mean(0, keepdims=True)
        S = s[:, None]
        f = np.concatenate([np.broadcast_to(v, (len(s), *o.shape)) for v in
                            (o, S * o, q * o, S * q * o, o - om, (S - om) * o)], -1)
        a1 = f @ p["mlp.0.weight"].T + p["mlp.0.bias"]
        h1 = gelu(a1)
        a2 = h1 @ p["mlp.2.weight"].T + p["mlp.2.bias"]
        h2 = gelu(a2)
        z = (h2 @ p["mlp.4.weight"].T + p["mlp.4.bias"])[..., 0]
        return z, (X, s, ns, q, nq, o, no, om, f, a1, h1, a2, h2)

    def backward(self, p, cache, dz):
        X, s, ns, q, nq, o, no, om, f, a1, h1, a2, h2 = cache
        g = {}
        flat = lambda m: m.reshape(-1, m.shape[-1])  # noqa: E731
        d = dz[..., None]
        g["mlp.4.weight"], g["mlp.4.bias"] = flat(d).T @ flat(h2), flat(d).sum(0)
        d = (d @ p["mlp.4.weight"]) * _gelu_slope(a2)
        g["mlp.2.weight"], g["mlp.2.bias"] = flat(d).T @ flat(h1), flat(d).sum(0)
        d = (d @ p["mlp.2.weight"]) * _gelu_slope(a1)
        g["mlp.0.weight"], g["mlp.0.bias"] = flat(d).T @ flat(f), flat(d).sum(0)
        g0, g1, g2, g3, g4, g5 = np.split(d @ p["mlp.0.weight"], 6, -1)
        S = s[:, None]
        ds = (g1 * o + g3 * q * o + g5 * o).sum(1)
        dq = (g2 * o + g3 * S * o).sum((0, 1))[None]
        do = (g0 + g1 * S + g2 * q + g3 * S * q + g4 + g5 * (S - om)).sum(0)
        do = do - (g4 + g5 * o).sum((0, 1))[None] / len(o)
        g["E"] = (X.T @ _unit_back(ds, s, ns) + self.Q.T @ _unit_back(dq, q, nq) + self.O.T @ _unit_back(do, o, no))
        return g

    def fit(self, y, idx, seed=0, epochs=EPOCHS, lr_head=LR_HEAD, lr_words=LR_WORDS, drop=DROP_WORDS, progress=None):
        """Adam on cross-entropy from the shipped weights. Returns new weights. y is the option number, or -1 when no option
        fits: then the target is an equal share for each, which teaches the model to be unsure."""
        p = {k: v.copy() for k, v in self.start.items()}
        m = {k: np.zeros_like(v) for k, v in p.items()}
        v2 = {k: np.zeros_like(v) for k, v in p.items()}
        rng = np.random.default_rng(seed)
        idx, target = np.asarray(idx), targets(y, len(self.names))
        steps, t = epochs * math.ceil(len(idx) / BATCH), 0
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):   # false flags on some Apple numpy builds
            for epoch in range(epochs):
                order = rng.permutation(idx)
                for k in range(0, len(order), BATCH):
                    b = order[k:k + BATCH]
                    X = self.X[b]
                    if drop:
                        X = X * (rng.random(X.shape) >= drop)
                        empty = X.sum(1) == 0
                        X[empty] = self.X[b][empty]
                    z, cache = self.forward(p, X)
                    dz = softmax(z) - target[b]
                    g = self.backward(p, cache, dz / len(b))
                    t += 1
                    rate = 0.5 * (1 + math.cos(math.pi * (t - 1) / steps))
                    for key in p:
                        m[key] = 0.9 * m[key] + 0.1 * g[key]
                        v2[key] = 0.999 * v2[key] + 0.001 * g[key] ** 2
                        lr = (lr_words if key == "E" else lr_head) * rate
                        p[key] -= lr * (m[key] / (1 - 0.9 ** t)) / (np.sqrt(v2[key] / (1 - 0.999 ** t)) + 1e-8)
                if progress:
                    progress(epoch + 1, epochs)
        if not all(np.isfinite(v).all() for v in p.values()):
            raise FloatingPointError("tuning failed: the weights are not finite")
        return p

    def logits(self, p, X):
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            return np.concatenate([self.forward(p, X[i:i + 256])[0] for i in range(0, len(X), 256)])


def targets(y, k):
    y = np.asarray(y)
    return np.where(y[:, None] < 0, np.float32(1.0 / k), (y[:, None] == np.arange(k)).astype(np.float32))


def folds(y, seed=0, k=FOLDS):
    """Fold number per message, each team spread evenly."""
    rng, out = np.random.default_rng(seed), np.zeros(len(y), int)
    order = np.concatenate([rng.permutation(np.where(y == c)[0]) for c in np.unique(y)])
    out[order] = np.arange(len(y)) % k
    return out


def best_temperature(z, y):
    """The softening that makes the held-out probabilities fit best (log loss)."""
    grid = np.exp(np.linspace(math.log(0.3), math.log(6.0), 61))
    goal = targets(y, z.shape[1])
    loss = [-(goal * np.log(softmax(z / t) + 1e-12)).sum(1).mean() for t in grid]
    return float(grid[int(np.argmin(loss))])


def tune(model: Decider, question: str, options: Mapping[str, str], messages: Sequence[str], labels: Sequence[str | None],
         seed: int = 0, progress=None, **settings):
    """Label None means that no option fits. -> (trainer, weights, temperature, held-out probabilities, y). The held-out probabilities come from
    models that did not see the message they score."""
    tr = Trainer(model, question, options, messages)
    y = np.array([-1 if t is None else tr.names.index(t) for t in labels])
    f = folds(y, seed)
    z = np.zeros((len(y), len(tr.names)), np.float32)
    for k in range(FOLDS):
        out = f == k
        if out.any():
            z[out] = tr.logits(tr.fit(y, np.where(~out)[0], seed, **settings), tr.X[out])
        if progress:
            progress(k + 1, FOLDS + 1)
    weights = tr.fit(y, np.arange(len(y)), seed, **settings)
    if progress:
        progress(FOLDS + 1, FOLDS + 1)
    t = best_temperature(z, y)
    return tr, weights, t, softmax(z / t), y


def save(tr: Trainer, weights, temperature: float, source: str, path: str, name: str, notes: Mapping | None = None):
    """Write the tuned model as a .sparrow file: int8, same format as the shipped one."""
    with zipfile.ZipFile(source) as zf:
        cfg, tok = json.loads(zf.read("config.json")), zf.read("tokenizer.json")
        with np.load(io.BytesIO(zf.read("model.npz"))) as z:
            arrays = {k: z[k] for k in z.files}

    def q8(w):
        scale = np.abs(w).max(1) / 127.0
        scale[scale == 0] = 1.0
        return np.round(w / scale[:, None]).astype(np.int8), scale.astype(np.float32)

    if "emb.weight.q8" not in arrays:
        raise ValueError(f"{source} does not hold int8 weights")
    for k, w in weights.items():
        if k == "E":
            arrays["emb.weight.q8"][tr.rows], arrays["emb.weight.scale"][tr.rows] = q8(w)
        elif w.ndim == 2:
            arrays[k + ".q8"], arrays[k + ".scale"] = q8(w)
        else:
            arrays[k] = w
    cfg.update(name=name, tuned_from=cfg.get("name"), tuned=dict(notes or {}))
    cfg["temperature_by_kind"] = {**cfg.get("temperature_by_kind", {}), "choice": round(temperature, 4)}
    buf = io.BytesIO()
    np.savez(buf, **arrays)
    tmp = path + ".part"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("config.json", json.dumps(cfg, indent=1))
        zf.writestr("tokenizer.json", tok)
        zf.writestr("model.npz", buf.getvalue())
    os.replace(tmp, path)
