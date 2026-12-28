"""Tune a sparrow nano or micro model on your own labelled messages. numpy only, runs on a CPU.

The result is an ordinary .sparrow file. It is tuned for one question with one list of answers, so ask it
only that question; use the untuned model for everything else.

`sparrow-decider tune FILE.csv --out NAME` is the command; tune_rows() is the same from Python. Both hold some
rows apart, tune on the others, and report before and after on the held-apart rows, next to a word-count
classifier that learned from the same rows.
"""
from __future__ import annotations

import io
import json
import math
import os
import zipfile
from typing import Mapping, Sequence

import numpy as np

from . import Decider
from .engine import gelu, softmax

EPOCHS, BATCH, LR_HEAD, LR_WORDS, DROP_WORDS, FOLDS = 30, 32, 3e-4, 6e-2, 0.4, 5   # chosen on ABCD dev: examples/support-desk/evaluation/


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


# ---- from a file of labelled rows to a saved model -------------------------------------------------------------

MIN_ROWS = 40                      # fewer labelled rows than this are refused: too few to tune on and to hold some apart


def target_path(out: str | os.PathLike) -> tuple[str, str, bool]:
    """Where `--out` points -> (file path, model name, whether it will load by that name). A plain name goes to the
    folder where models are found by name; a path, or a name that ends in .sparrow, is used as it is."""
    from . import _STEM, _search_dirs
    out = os.fspath(out)
    stem = os.path.basename(out).removesuffix(".sparrow")
    if not _STEM.fullmatch(stem):
        raise ValueError(f"{stem!r} cannot be a model name. Use letters, digits, dots and dashes, for example --out desk-v1")
    if os.sep in out or (os.altsep and os.altsep in out) or out.endswith(".sparrow"):
        return os.path.abspath(out if out.endswith(".sparrow") else out + ".sparrow"), stem, False
    if stem.startswith("sparrow-"):
        raise ValueError("names that start with sparrow- are kept for the released models. Choose another --out name.")
    dirs = _search_dirs()
    folder = dirs[1] if len(dirs) > 1 else os.path.expanduser("~/.cache/sparrow-decider")
    return os.path.abspath(os.path.join(folder, stem + ".sparrow")), stem, True


def tune_rows(texts: Sequence[str], labels: Sequence[str], out: str | os.PathLike,
              options: Mapping[str, str] | Sequence[str] | None = None, *, question: str | None = None,
              model: str | None = None, seed: int = 0, overwrite: bool = False, progress=None, source: str = "",
              test_texts: Sequence[str] | None = None, test_labels: Sequence[str] | None = None, test_source: str = "",
              off_topic: Sequence[str] | None = None, off_topic_source: str = "") -> dict:
    """Hold one row in four apart, tune on the others, save the tuned model at `out` and report how the starting
    model, the tuned model and a word-count classifier did on the held-apart rows.

    `out` is a name (the model then loads with connect(name) and --model name) or a path to a .sparrow file.
    `model` is the model to start from: nano-general (the default) or micro-general. Raises ValueError with what
    to fix; nothing is saved then.

    Your own split: with `test_texts` and `test_labels` no row is held apart. The model is tuned on every row of
    `texts`, and the report is on the test rows.

    `off_topic` is a list of texts that fit no answer: report["off_topic"] then counts how many of them come back
    sure at each cut-off, before and after tuning. A tuned model is MORE sure on such text: see report["warning"]."""
    from . import _resolve, __version__
    from . import evaluate as ev
    if len(texts) != len(labels):
        raise ValueError("tune needs one label for each text")
    if len(texts) < MIN_ROWS:
        raise ValueError(f"tuning needs at least {MIN_ROWS} labelled rows, to tune on some and hold the others apart; "
                         f"there are {len(texts)}. 200 or more is better.")
    own_split = test_texts is not None
    if own_split and (test_labels is None or len(test_texts) != len(test_labels) or not len(test_texts)):
        raise ValueError("tune needs one label for each test text, and at least one test row")
    opts, origin = ev.settle_options(options, [*labels, *test_labels] if own_split else labels)
    question = question or ev.QUESTION
    path, name, by_name = target_path(out)
    if os.path.exists(path) and not overwrite:
        raise ValueError(f"{path} is already there. Pass --overwrite to replace it, or choose another --out.")
    if by_name:
        try:
            taken = os.path.abspath(_resolve(name))
        except (FileNotFoundError, ValueError):
            taken = path
        if taken != path:
            raise ValueError(f"the name {name!r} already loads {taken}. Choose another --out name.")
    base_path = _resolve(model)
    base = Decider.load(base_path)
    base._tuned_note = True                                    # asked its new question below: not the misuse that note is for
    names = list(opts)
    rows = len(texts)
    if own_split:                                              # learn from every row given, report on the test rows
        seen = set(texts)
        again = sum(1 for t in test_texts if t in seen)
        texts, labels = [*texts, *test_texts], [*labels, *test_labels]
    y = np.array([names.index(x) for x in labels])
    held = np.arange(len(y)) >= rows if own_split else ev.hold_out(y, seed)
    learn, apart = np.where(~held)[0], np.where(held)[0]
    learn_texts, apart_texts = [texts[i] for i in learn], [texts[i] for i in apart]
    tr, weights, temperature, _, _ = tune(base, question, opts, learn_texts, [labels[i] for i in learn], seed, progress)
    before = ev.probabilities(base, apart_texts, question, opts)
    off_before = ev.probabilities(base, off_topic, question, opts) if off_topic else None
    wc = ev.word_count_scores(texts, y, held, len(names))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    notes = {"question": question, "options": opts, "rows": int(len(learn)), "held_apart": int(len(apart)), "seed": seed,
             "package": __version__}
    save(tr, weights, temperature, base_path, path, name, notes)
    try:
        saved = Decider.load(path)                                                    # the file itself, as a program will load it
        after = ev.probabilities(saved, apart_texts, question, opts)
        off_after = ev.probabilities(saved, off_topic, question, opts) if off_topic else None
    except Exception:
        os.remove(path)
        raise
    ya = y[apart]
    right_before, right_after = before.argmax(1) == ya, after.argmax(1) == ya
    default = ev.default_min_probability(len(names))
    ahead, clear = ev.compare(right_after, wc)
    off = {}
    if off_topic:
        tops = {"before": off_before.max(1), "after": off_after.max(1)}
        off = {"off_topic": {"file": off_topic_source, "rows": len(off_topic),
                             "cutoffs": ev.off_topic_counts(tops, [default, *ev.CUTOFFS, *ev.OFF_TOPIC_CUTOFFS]),
                             "sure": ev.off_topic_sure(off_topic, off_after, names, default)}}
    return {
        "package": __version__, "file": source, "saved": path, "name": name, "loads_by_name": by_name, "saved_bytes": os.path.getsize(path),
        "started_from": base.name, "started_from_tuned": bool(base.cfg.get("tuned")), "question": question, "answers": opts, "answers_from": origin,
        "rows": rows, "learned_from": int(len(learn)), "held_apart": int(len(apart)), "seed": seed,
        "split": "yours" if own_split else "one row in four", "test_file": test_source if own_split else None,
        "test_rows_also_in_learn": again if own_split else None,
        "before": {"right": int(right_before.sum()),
                   "cutoffs": ev.cutoff_table(before.max(1), right_before, [default, *ev.CUTOFFS])},
        "after": {"right": int(right_after.sum()),
                  "cutoffs": ev.cutoff_table(after.max(1), right_after, [default, *ev.CUTOFFS])},
        "word_count": {"right": int(wc.sum())},
        "default_cutoff": default,
        "tuning_helped": bool(right_after.sum() > right_before.sum()),
        "ahead": {"first": "tuned model", "second": "word-count classifier", "level": "level"}[ahead],
        "gap_is_clear": clear,
        "warning": ev.TUNED_WARNING, **off,
    }


def render(r: Mapping) -> str:
    """The report of tune_rows() as plain text."""
    from . import evaluate as ev
    h, names = r["held_apart"], list(r["answers"])
    b, a, w = r["before"]["right"], r["after"]["right"], r["word_count"]["right"]
    mine = r.get("split") == "yours"
    kind = "test" if mine else "held-apart"
    lines = [
        f"sparrow-decider tune: {os.path.basename(r['file']) or 'your rows'}, tuned on this machine, just now. No network was used.",
        "",
        f"  package     sparrow-decider {r['package']}",
        f"  start       {r['started_from']}, the model before tuning"
        + (". It was tuned before: if these rows are the ones it learned from then, the counts below flatter it"
           if r.get("started_from_tuned") else ""),
        (f"  rows        {r['learned_from']} with a text and a label, all used in tuning; {h} test rows from "
         f"{os.path.basename(r.get('test_file') or '') or 'your test rows'}, never used in tuning" if mine else
         f"  rows        {r['rows']} with a text and a label: {r['learned_from']} to learn from, {h} held apart and never used in tuning"),
        f"  question    \"{r['question']}\"",
        f"  answers     {len(names)}: " + ev._wrap(names, "              "),
        "",
        f"Right answers on the {h} {kind} rows, always answering",
        f"  before tuning            {b:>5} of {h}",
        f"  after tuning             {a:>5} of {h}",
        f"  word-count classifier    {w:>5} of {h}    learned from the same {r['learned_from']} rows (TF-IDF and logistic regression, numpy)",
        "",
    ]
    if mine and r.get("test_rows_also_in_learn"):
        lines += [f"  {r['test_rows_also_in_learn']} of the {h} test rows have a text that is also among the rows tuned on: those rows flatter",
                  "  the tuned model and the word-count classifier. Take them out of one of the two files for a fair count.", ""]
    if not r["tuning_helped"]:
        lines.append(f"  Tuning did not help on these rows: {a} right after, {b} before. The file is saved, but nothing here says it is")
        lines.append("  better than the model you started from.")
    if r["ahead"] == "word-count classifier":
        lines += [f"  The word-count classifier is ahead of the tuned model on these rows: {w} right against {a}.",
                  *ev.chance_note(h, r["gap_is_clear"])]
        lines.append("  If it stays ahead with more rows, a word-count classifier is the better tool for this job.")
    elif r["ahead"] == "tuned model":
        lines += [f"  The tuned model is ahead of the word-count classifier on these rows: {a} right against {w}.",
                  *ev.chance_note(h, r["gap_is_clear"])]
    else:
        lines.append(f"  The tuned model and the word-count classifier are level on these rows: {a} right each.")
    lines += ["", f"The tuned model with a cut-off, on the same {kind} rows",
              *ev.render_cutoffs(r["after"]["cutoffs"], h, r["default_cutoff"]),
              *(ev.render_off_topic(r["off_topic"], {"before": "before tuning", "after": "after tuning"}, r["default_cutoff"])
                if r.get("off_topic") else []),
              "", *ev._para(ev.TUNED_WARNING + ("" if r.get("off_topic") else " " + ev.TUNED_ADVICE), ""),
              "", f"Saved: {r['saved']} ({r['saved_bytes'] / 1e6:.2f} MB)",
              (f"  It learned from all {r['learned_from']} rows of {os.path.basename(r['file']) or 'your file'}; the {h} test rows are not in it."
               if mine else f"  It learned from the {r['learned_from']} rows only: the {h} held-apart rows are not in it."),
              "  It is tuned for this one question with these answers. Use the model you started from for anything else.",
              "  Score it only on rows it did not learn from. To use it:"]
    ref = r["name"] if r["loads_by_name"] else _shorter(r["saved"])
    lines += [f"    sparrow-decider eval other-rows.csv --model {ref}",
              "        the question and the answers are stored in the model, so eval needs no -o",
              f"    sparrow-decider sort new-rows.csv --model {ref} --out sorted.csv",
              "        rows with no label: adds the answer, its probability and whether it is unsure to each row",
              f"    choose(text, question, answers, model={ref!r})",
              "        in Python, with the same question and the same answers"]
    return "\n".join(lines)


def _shorter(path: str) -> str:
    try:
        return min(path, os.path.relpath(path), key=len)
    except ValueError:                                         # another drive on Windows
        return path


def main(a) -> int:
    """The `tune` verb."""
    import sys
    import time
    from . import evaluate as ev
    if getattr(a, "url", None):
        raise ValueError("tune changes a model file on this computer; it cannot take --url")
    target_path(a.out)                                         # a bad name fails before the file is read
    texts, labels, left_out = ev.read_rows(a.file, getattr(a, "text_column", None), getattr(a, "label_column", None))
    options = ev.read_options(a.option, a.options)
    bar = None
    if not getattr(a, "quiet", False):                         # progress goes to stderr, so --json on stdout stays clean
        started = time.monotonic()

        def bar(k, n):
            print(f"tuning: pass {k} of {n} done, {time.monotonic() - started:.0f} s so far", file=sys.stderr, flush=True)

        print(f"tuning: {len(texts)} rows, {len(options) or len(set(labels))} answers, {FOLDS + 1} passes; one line for each. "
              "This takes seconds for a hundred rows and can take minutes for thousands.", file=sys.stderr, flush=True)
    test = {}
    if getattr(a, "test", None):                               # your own split: tune on every row of FILE.csv, report on --test
        if os.path.exists(a.test) and os.path.exists(a.file) and os.path.samefile(a.test, a.file):
            raise ValueError(f"--test is the file to tune on ({a.file}). A count on the rows a model learned from says nothing: give "
                             "two files, or leave --test out and tune holds one row in four apart")
        t_texts, t_labels, _ = ev.read_rows(a.test, getattr(a, "text_column", None), getattr(a, "label_column", None))
        test = {"test_texts": t_texts, "test_labels": t_labels, "test_source": os.fspath(a.test)}
    if getattr(a, "off_topic", None):
        test.update(off_topic=ev.read_off_topic(a.off_topic, getattr(a, "text_column", None)), off_topic_source=os.fspath(a.off_topic))
    report = tune_rows(texts, labels, a.out, options, question=a.question, model=a.model, seed=a.seed,
                       overwrite=a.overwrite, progress=bar, source=os.fspath(a.file), **test)
    report["rows_left_out"] = {k: left_out[k] for k in ("no_text", "no_label")}
    print(json.dumps(report, indent=1, ensure_ascii=False) if a.json else render(report))
    return 0
