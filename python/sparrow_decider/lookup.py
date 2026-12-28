"""EXPERIMENTAL. Pick an answer by lookup in a model's own embedding table: no training step, numpy only.

    from sparrow_decider import choose
    r = choose("I was charged twice", "Which team?", {"billing": "charges, refunds", "travel": "flights"},
               method="lookup")
    r = choose("I was charged twice", "Which team?", {"billing": "charges, refunds", "travel": "flights"},
               method="lookup", examples={"billing": ["refund please", "a double charge"]})

What it does. The nano and micro model files hold a table with one row of numbers for each word piece. The text
becomes the mean of its rows, and so does each answer, written as "name: description". The answer whose vector
points the same way as the text's wins (cosine), and the probabilities are softmax(cosine / temperature). With
`examples`, a few labelled texts for an answer, that answer's vector becomes MIX times its description plus the
sum of its examples. Nothing is trained and no file is written.

What it does not do. It does not run the model: the part of the file that was trained to read a question is not
used, and the question text is not read. It reads no key-value numbers ("battery: 6%"). It is a different method
from the one behind every published Sparrow number.

Where the settings come from. MIX and the temperatures were fitted on twelve small made-up sets of support and
operations messages, not on the rows below. Measured on the 600 benchmark requests of `sparrow-decider bench`
(Amazon MASSIVE, 18 answers) with sparrow-nano-general-v1.1: 365 right with no examples, where the model as
shipped is right on 300; a mean of 64.9%, 68.1% and 71.2% with 2, 5 and 10 examples for each answer, over ten
draws, scored on the rows not used as examples. That is one public set. On other rows the order can be the other
way round: `sparrow-decider eval` prints both on yours.

The cut-off. With `method="lookup"` an answer counts as sure at 0.90 or above (CUTOFF), not at the model's
default cut-off: the lookup's probabilities follow another rule. Measured on two tasks from one public set (Amazon
MASSIVE, 60 and 18 answers) with 2 to 25 examples for each answer: rows at or above 0.90 were right 92 to 98% of
the time in each of 40 runs (89.4% in one of 20 draws of an independent check on the 600 benchmark requests); with
the model's default cut-off the answered rows were right 75 to 83% of the time.
`cutoff_from_examples()` sets a cut-off from the examples by leaving each one out; it is an opt-in helper, used
only from 10 examples for each answer.

Next to tuning, on the same two tasks: with 2 to 5 example rows per answer the lookup in the bundled file was
level with tuning the bundled model (within 1 point). From 10 rows per answer tuning was ahead by 1.5 points, and
by 2.5 to 3.5 at 25.

This module may change or go in any release.
"""
from __future__ import annotations

import os
from typing import Any, Mapping, Sequence

import numpy as np

from .engine import softmax
from .questions import content as _content

MIX = 4.0                                   # the weight of an answer's description next to the sum of its examples
T_NONE, T_FEW, T_MORE = 0.06422, 0.05889, 0.05246      # temperature with no examples, about 2, and 5 or more for each answer
MAX_LEN = 512
CUTOFF = 0.90                               # with method="lookup" an answer counts as sure at this probability or above
LOO_TARGET, LOO_EACH, LOO_ROWS = 0.95, 10, 10     # --cutoff from-examples: the share right aimed at, the fewest example rows
                                                  # for each answer, and the fewest example rows at or above the cut-off
CUTOFF_MEASURED = ("On two public tasks with 2 to 25 examples per answer, rows at or above 0.90 were right 92 to 98% of the time "
                   "in each of 40 runs, and on average that was 15 to 24% of rows with 60 answers and 32 to 42% with 18. In an "
                   "independent check on the 600 benchmark requests (5 examples per answer, 20 draws) it was 94 to 100% in 19 "
                   "draws and 89.4% in one. The rest come back unsure. The number is not a promise: 0.90 does not mean 90% on your rows, and 3 to 7 rows in 100 "
                   "at or above 0.90 were wrong.")
CUTOFF_LOW = ("With the model's own default cut-off (0.41 and 0.43 in those runs), the rows the lookup answered were right only "
              "75 to 83% of the time: its \"sure\" rows were wrong more often than such a cut-off suggests.")
CUTOFF_FROM_EXAMPLES = ("Estimated from your own examples by leaving each one out. In our runs the share right on new rows was 0 to "
                        "2 points under the target on average and as low as 91.6% in one run of ten; the share of rows answered "
                        "moved by 13 to 26 points from one draw of examples to another.")
CUTOFF_FROM_EXAMPLES_LOW = ("A cut-off set from examples can do worse than the fixed one. In an independent check on the 600 "
                            "benchmark requests (10 examples per answer, 20 draws) it came out under 0.90 every time, and the "
                            "share right on new rows was under 90% in 5 draws (lowest 85.7%), where the fixed 0.90 gave 95.7% "
                            "or more. To be stricter, leave --cutoff out.")


def unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def answer_text(name: str, description: str | None) -> str:
    """The one wording an answer is looked up by: its name with spaces for underscores, then its description."""
    name = str(name).replace("_", " ")
    return f"{name}: {description}" if description else name


def temperature(examples_for_each_answer: float) -> float:
    if examples_for_each_answer <= 0:
        return T_NONE
    return T_FEW if examples_for_each_answer < 3.5 else T_MORE


def check_examples(examples: Any, names: Sequence[str]) -> dict[str, list[str]]:
    """{answer: [texts]} with every answer a name of `names` and every example a text. Raises ValueError."""
    if not isinstance(examples, Mapping):
        raise ValueError('examples must be a dict {answer: [texts]}, such as {"billing": ["refund please", "a double charge"]}')
    out: dict[str, list[str]] = {}
    for name, texts in examples.items():
        if str(name) not in names:
            raise ValueError(f"examples names {str(name)!r}, which is not one of the answers: {', '.join(names)}")
        if isinstance(texts, (str, bytes)) or not all(isinstance(t, str) for t in texts):
            raise ValueError(f"the examples of {str(name)!r} must be a list of texts")
        out[str(name)] = [t for t in texts if t.strip()]
    return out


class Lookup:
    """The lookup over one embedding table. `encode(texts)` gives one unit vector for each text; any object with
    that method and a `name` works in its place (eval uses that for a table read by model2vec)."""

    experimental = True

    def __init__(self, emb: Any, tok: Any, name: str, bytes_: int | None = None):
        self.emb, self.tok, self.name, self.bytes = emb, tok, name, bytes_
        self.dim = int(emb.shape[1])
        self._answers: dict = {}

    @classmethod
    def of(cls, decider: Any) -> "Lookup":
        """The lookup over the table inside a loaded nano or micro model. Raises ValueError for anything else."""
        static = getattr(decider, "static", None)
        if static is None or not hasattr(static, "emb"):
            name = getattr(decider, "name", None) or getattr(decider, "url", None) or type(decider).__name__
            where = ("it is on a server" if getattr(decider, "url", None) else
                     "it has no table of that kind: the nano and micro models have one, tiny and small do not")
            raise ValueError(f'method="lookup" reads the embedding table of a model file on this computer; {name} cannot be used: {where}')
        path = getattr(decider, "path", None)
        try:
            size = os.path.getsize(path) if path else None
        except OSError:
            size = None
        return cls(static.emb, static.tok, decider.name, size)

    def one(self, text: str) -> np.ndarray:
        ids = self.tok.encode(text.strip(), MAX_LEN)
        if not ids:
            return np.zeros(self.dim, np.float32)
        return unit(self.emb[ids].mean(0)).astype(np.float32)

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        if not len(texts):
            return np.zeros((0, self.dim), np.float32)
        return np.stack([self.one(t) for t in texts])


def answer_vectors(encoder: Any, options: Mapping[str, str], examples: Mapping[str, Sequence[str]] | None = None,
                   example_vectors: Sequence[np.ndarray] | None = None) -> tuple[np.ndarray, float]:
    """-> (one unit vector for each answer, the temperature to use with them).

    With examples an answer's vector is unit(MIX * description + sum of its example vectors); an answer with no
    example keeps its description. `example_vectors` passes vectors that are already encoded, one array for each
    answer in the order of `options`, in place of `examples`."""
    names = list(options)
    desc = np.asarray(encoder.encode([answer_text(n, options[n]) for n in names]), np.float64)
    if example_vectors is None and examples:
        given = check_examples(examples, names)
        example_vectors = [np.asarray(encoder.encode(given.get(n, [])), np.float64).reshape(-1, desc.shape[1]) for n in names]
    if example_vectors is None:
        return desc, T_NONE
    proto = np.stack([MIX * d + np.asarray(e, np.float64).sum(0) if len(e) else d for d, e in zip(desc, example_vectors)])
    return unit(proto), temperature(float(np.mean([len(e) for e in example_vectors])))


def probabilities(vectors: np.ndarray, answers: np.ndarray, temp: float) -> np.ndarray:
    """Text vectors (N x D) and answer vectors (K x D) -> N x K probabilities."""
    return softmax((np.asarray(vectors, np.float64) @ answers.T) / temp)


def answer(lookup: Lookup, state: Any, options: Mapping[str, str], examples: Mapping[str, Sequence[str]] | None = None) -> dict:
    """One wire-format choice answer, as ask() gives it, from the lookup."""
    names = list(options)
    examples = check_examples(examples, names) if examples is not None else None
    key = (tuple(names), tuple(options[n] for n in names),
           None if not examples else tuple((n, tuple(v)) for n, v in examples.items()))
    hit = lookup._answers.get(key)
    if hit is None:
        if len(lookup._answers) >= 64:
            lookup._answers.clear()
        hit = lookup._answers[key] = answer_vectors(lookup, options, examples)
    vectors, temp = hit
    p = probabilities(lookup.one(_content(state))[None], vectors, temp)[0]
    n, i = len(p), int(p.argmax())
    return {"type": "choice", "choice": names[i], "probabilities": {k: round(float(x), 4) for k, x in zip(names, p)},
            "confidence": round(float((n * p[i] - 1) / (n - 1)), 4)}


# ---- the examples scored against each other: an estimate with no rows held apart --------------------------------

def leave_one_out(encoder: Any, options: Mapping[str, str], vectors: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Probabilities for each example row (N x K) with that row taken out of its own answer's vector; the other
    answers keep all their examples. `vectors` are the encoded example rows and `y` the number of each row's answer."""
    names = list(options)
    x, y = np.asarray(vectors, np.float64), np.asarray(y, int)
    desc = np.asarray(encoder.encode([answer_text(n, options[n]) for n in names]), np.float64)
    count = np.bincount(y, minlength=len(names))
    raw = np.stack([MIX * desc[k] + x[y == k].sum(0) if count[k] else desc[k] for k in range(len(names))])
    scores = x @ unit(raw).T
    scores[np.arange(len(y)), y] = (x * unit(raw[y] - x)).sum(1)
    return softmax(scores / temperature(float(count.mean())))


def lowest_cutoff(top: np.ndarray, right: np.ndarray, target: float = LOO_TARGET, rows: int = LOO_ROWS) -> float | None:
    """The lowest cut-off at which the rows at or above it are right at least `target` of the time, with at least
    `rows` such rows; rows with the same probability stay together. None when there is none."""
    order = np.argsort(-np.asarray(top), kind="stable")
    c, a = np.asarray(top)[order], np.asarray(right, float)[order]
    n = np.arange(1, len(c) + 1)
    last = np.r_[c[1:] != c[:-1], True] if len(c) else np.zeros(0, bool)
    good = np.where(last & (np.cumsum(a) / n >= target - 1e-12) & (n >= rows))[0]
    return float(c[good[-1]]) if len(good) else None


def cutoff_from_examples(encoder: Any, options: Mapping[str, str], examples: Mapping[str, Sequence[str]],
                         target: float = LOO_TARGET) -> dict:
    """A cut-off set from the examples themselves, or the fixed one with the reason why not. EXPERIMENTAL.

    Each example is scored with itself left out, and the cut-off is the lowest one at which those rows were right
    at least `target` of the time. It is used only when every answer has at least 10 examples and at least 10
    example rows are at or above it; otherwise `cutoff` is the fixed 0.90 and `reason` says why."""
    names = list(options)
    given = check_examples(examples, names)
    counts = [len(given.get(n, [])) for n in names]
    out = {"cutoff": CUTOFF, "set_from": "fixed", "target": target, "examples": int(sum(counts)), "fewest_for_an_answer": int(min(counts)),
           "at_or_above": None, "right": None, "reason": ""}
    if min(counts) < LOO_EACH:
        short = [n for n, c in zip(names, counts) if c < LOO_EACH]
        out["reason"] = (f"a cut-off is set from the examples only when every answer has at least {LOO_EACH} of them: below that it "
                         f"was not reliable in our runs. Short of {LOO_EACH}: {', '.join(short[:6])}"
                         + (f" and {len(short) - 6} more" if len(short) > 6 else ""))
        return out
    y = np.repeat(np.arange(len(names)), counts)
    p = leave_one_out(encoder, options, np.asarray(encoder.encode([t for n in names for t in given.get(n, [])]), np.float64), y)
    top, right = p.max(1), p.argmax(1) == y
    found = lowest_cutoff(top, right, target)
    if found is None:
        out["reason"] = (f"no cut-off left at least {LOO_ROWS} example rows that were right {target:.0%} of the time with themselves "
                         f"left out ({int(right.sum())} of {len(y)} were right in all)")
        return out
    found = round(found, 4)                                             # choose() rounds probabilities to 4 places
    kept = np.round(top, 4) >= found
    out.update(cutoff=found, set_from="examples", at_or_above=int(kept.sum()), right=int((kept & right).sum()))
    return out


# ---- someone else's embeddings, only when model2vec is already installed and its table is already on this disk ------

MODEL2VEC_TABLE = "minishlab/potion-base-8M"
MODEL2VEC_ENV = "SPARROW_MODEL2VEC"
MODEL2VEC_FETCH = f"python -c \"from model2vec import StaticModel; StaticModel.from_pretrained('{MODEL2VEC_TABLE}')\""


def _model2vec_folder() -> str | None:
    """The folder that holds the potion-base-8M table on this computer, or None. Nothing is fetched: it is the folder
    named by $SPARROW_MODEL2VEC, or the copy the Hugging Face tools already keep in their cache."""
    named = os.environ.get(MODEL2VEC_ENV)
    if named:
        return named if os.path.isfile(os.path.join(named, "model.safetensors")) else None
    cache = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    snapshots = os.path.join(cache, "models--" + MODEL2VEC_TABLE.replace("/", "--"), "snapshots")
    try:
        found = sorted(os.listdir(snapshots))
    except OSError:
        return None
    for name in reversed(found):
        folder = os.path.join(snapshots, name)
        if os.path.isfile(os.path.join(folder, "model.safetensors")) and os.path.isfile(os.path.join(folder, "tokenizer.json")):
            return folder
    return None


class Model2Vec:
    """The potion-base-8M table through the model2vec package. These are someone else's embeddings (MinishLab, MIT),
    about 30 MB; neither is part of sparrow-decider."""

    experimental = True

    def __init__(self, folder: str):
        from model2vec import StaticModel
        self.model = StaticModel.from_pretrained(folder)
        self.name = MODEL2VEC_TABLE
        self.bytes = sum(os.path.getsize(os.path.join(folder, f)) for f in ("model.safetensors", "tokenizer.json")
                         if os.path.isfile(os.path.join(folder, f)))

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        if not len(texts):
            return np.zeros((0, 1), np.float32)
        return unit(np.asarray(self.model.encode([t.strip() for t in texts]), np.float32))


def model2vec_table() -> tuple[Model2Vec | None, str]:
    """-> (the table, "") when model2vec is installed and potion-base-8M is already on this computer; else
    (None, why not). The reason is empty when model2vec is not installed at all: then nothing is said."""
    import importlib.util
    try:
        if importlib.util.find_spec("model2vec") is None:
            return None, ""
    except (ImportError, ValueError):
        return None, ""
    folder = _model2vec_folder()
    if folder is None:
        return None, (f"model2vec is installed, but its {MODEL2VEC_TABLE} table is not on this computer and eval fetches nothing. "
                      f"To add that row, fetch it once yourself: {MODEL2VEC_FETCH}")
    try:
        return Model2Vec(folder), ""
    except Exception as e:  # noqa: BLE001 - another package's loader: any failure means the row is left out, with the reason
        return None, f"model2vec is installed, but it could not load {folder} ({type(e).__name__}: {e})"
