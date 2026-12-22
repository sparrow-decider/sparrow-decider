"""sparrow_decider: few-MB decision models for agents. numpy only.

    from sparrow_decider import connect
    d = connect()                            # bundled default model; or connect("http://host:8000")

    r = d.choose("User: I was charged twice, I want my money back", "Which tool fits this request?",
                 {"flights": "search and book flights", "refunds": "refund a payment", "weather": "forecasts"})
    r.value, r.probability, r.unsure         # value is None when the model is unsure

    d.ask("User: I was charged twice", {     # several questions at once, wire format
        "refund": {"type": "noul", "instructions": "Is the user asking for money back?"},
        "urgency": {"type": "score", "instructions": "How urgent?",
                    "criteria": ["not urgent", "soon", "now"]},
    })

The request and answer shapes follow Strands Decider's /v1/systemone contract.
"""
from __future__ import annotations

import difflib
import io
import json
import os
import time
import warnings
import zipfile
from functools import lru_cache
from typing import Any, Iterable, Mapping

import numpy as np

from .client import (AsyncDecider, RemoteDecider, SparrowAPIError, SparrowConnectionError, SparrowError, SparrowTimeout,
                     connect, connect_async)
from .engine import Encoder, PointerHead, branch_roles, softmax
from .friendly import Friendly
from .questions import HEADERS, NOUL_DEFAULT, check_questions, check_state  # noqa: F401
from .questions import content as _content, options as _options
from .results import Answers, Choice, Score, YesNo, decide
from .static import StaticModel
from .tokenizer import BPETokenizer

__version__ = "0.3.0"
__all__ = ["Decider", "RemoteDecider", "AsyncDecider", "connect", "connect_async", "yes_no", "choose", "score",
           "Answers", "YesNo", "Choice", "Score", "decide", "SparrowError", "SparrowAPIError",
           "SparrowConnectionError", "SparrowTimeout", "available_models", "__version__"]

_HERE = os.path.dirname(__file__)
DEFAULT_MODEL = "sparrow-nano-general-v1.1"


def _search_dirs() -> list[str]:
    extra = os.environ.get("SPARROW_MODELS", os.path.expanduser("~/.cache/sparrow-decider"))
    return [os.path.join(_HERE, "models")] + [d for d in extra.split(os.pathsep) if d]


def available_models() -> list[str]:
    """Names of the models that Decider.load() can find without a path."""
    out = set()
    for d in _search_dirs():
        if os.path.isdir(d):
            out.update(f[:-8] for f in os.listdir(d) if f.endswith(".sparrow"))
    return sorted(out)


def _did_you_mean(name: str) -> str:
    """The closest model name, short or full, as `, did you mean 'nano-robot'?`. Empty when nothing is close."""
    known = {}
    for full in available_models():
        short = full.removeprefix("sparrow-")
        for n in (full, short, short.rpartition("-v")[0] or short):
            known[n] = n
    hit = difflib.get_close_matches(name.lower().removesuffix(".sparrow"), known, 1, 0.6)
    return f", did you mean {hit[0]!r}?" if hit else ""


def _resolve(name: str | None) -> str:
    name = name or DEFAULT_MODEL
    if os.path.isfile(name):
        return name
    key = name.removesuffix(".sparrow")
    key = key if key.startswith("sparrow-") else f"sparrow-{key}"
    for d in _search_dirs():
        if not os.path.isdir(d):
            continue
        hits = sorted(f for f in os.listdir(d) if f.endswith(".sparrow") and f[:-8].startswith(key))
        if hits:
            return os.path.join(d, hits[-1])  # newest version wins
    if any(c in name for c in "/\\"):
        raise FileNotFoundError(f"no model file at {name!r}")
    raise FileNotFoundError(f"no model {name!r}{_did_you_mean(name)}; available: {', '.join(available_models()) or 'none'}. "
                            "The larger models (micro, tiny, small) are at https://huggingface.co/sparrow-decider: "
                            "put the .sparrow file in ~/.cache/sparrow-decider or pass its path.")


_LAZY = ("encoder.embeddings.tok_embeddings.weight", "emb.weight")


def _dequant(z: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    out = {}
    for k, v in z.items():
        if k.endswith(".q8") and k[:-3] in _LAZY:  # embedding tables stay int8; rows dequantised on lookup
            out[k[:-3]] = _Q8Rows(v, z[k[:-3] + ".scale"])
        elif k.endswith(".q8"):
            f = v.astype(np.float32)
            f *= z[k[:-3] + ".scale"][:, None]
            out[k[:-3]] = f
        elif k.endswith(".scale"):
            continue
        else:
            out[k] = v.astype(np.float32)
    return out


class _Q8Rows:
    """An int8 row table that dequantises only the rows indexed."""

    def __init__(self, q: np.ndarray, scale: np.ndarray):
        self.q, self.scale = q, scale
        self.shape = q.shape

    def __getitem__(self, ids):
        return self.q[ids].astype(np.float32) * self.scale[ids][..., None]


class Decider(Friendly):
    def __init__(self, cfg: dict, weights: dict[str, np.ndarray], tok: BPETokenizer | None = None,
                 static_vocab: dict[str, int] | None = None):
        self.cfg = cfg
        self.tok = tok
        self.name = cfg.get("name", "sparrow_decider")
        self.temps = cfg.get("temperature_by_kind", {})
        self.static = StaticModel(cfg, weights, static_vocab) if cfg.get("arch") in ("static", "pico") else None
        if self.static:
            return
        enc = {k[8:]: v for k, v in weights.items() if k.startswith("encoder.")}
        head = {k[5:]: v for k, v in weights.items() if k.startswith("head.")}
        self.encoder = Encoder(cfg["encoder"], enc)
        self.head = PointerHead(head)
        self.max_len = cfg.get("max_len", 512)
        self.branch = bool(cfg.get("branch"))

    # ---- loading ------------------------------------------------------------------------
    @classmethod
    def load(cls, path: str | None = None) -> "Decider":
        """Load a model by file path or by name.

        Decider.load()                              # bundled sparrow-nano-general-v1.1
        Decider.load("nano-robot")                  # bundled sparrow-nano-robot-v1.2
        Decider.load("sparrow-micro-general-v1.1")  # looked up in the bundled models, then $SPARROW_MODELS
        Decider.load("path/to/model.sparrow")
        """
        path = _resolve(path)
        with zipfile.ZipFile(path) as zf:
            cfg = json.loads(zf.read("config.json"))
            tk = json.loads(zf.read("tokenizer.json"))
            raw = zf.read("model.npz")
            with np.load(io.BytesIO(raw)) as z:
                weights = _dequant({k: z[k] for k in z.files})
            del raw
        if cfg.get("arch") in ("static", "pico"):
            return cls(cfg, weights, static_vocab=tk["vocab"])
        pieces = tk["pieces"]
        keep = {i: i for i in range(len(pieces))}
        vocab = {p: i for i, p in enumerate(pieces)}
        added = {p: vocab[p] for p in tk["added"]}
        tok = BPETokenizer(vocab, tk["merges"], added, keep, vocab["[CLS]"], vocab["[SEP]"], vocab["[PAD]"])
        return cls(cfg, weights, tok)

    # ---- one question -------------------------------------------------------------------
    def _encode(self, state: Any, instructions: Any, kind: str, opts: list[tuple[str, str]]):
        lines, spans, cur = [], [], 0
        for i, (name, desc) in enumerate(opts):
            desc = " ".join((desc or "").split())
            num = f"{i + 1}. " if not self.branch or kind == "score" else "- "
            line = num + name + (f" — {desc}" if desc else "")
            lines.append(line)
            spans.append((cur, cur + len(line)))
            cur += len(line) + 1
        prefix = f'<question type="{kind}">\n{HEADERS[kind]}\n{_content(instructions)}\n<options>\n'
        q = prefix + "\n".join(lines) + "\n</options>\n</question>\n<answer>"
        base = len(prefix)
        qids, offs = self.tok.encode_with_offsets(q)
        sids = self.tok.encode(f"<state>\n{_content(state)}\n</state>\n")
        budget = self.max_len - len(qids) - 2
        if budget < 8:
            qids, offs = qids[-(self.max_len - 10):], offs[-(self.max_len - 10):]
            budget = 8
        if len(sids) > budget:
            self._warn_long(f"the middle of the state was dropped ({len(sids)} tokens, room for {budget})")
            h = budget // 2
            sids = sids[:h] + sids[len(sids) - (budget - h):]
        b0 = 1 + len(sids)
        ids = [self.tok.cls_id] + sids + qids + [self.tok.sep_id]
        ospans = []
        for s, e in spans:
            s, e = s + base, e + base
            toks = [i for i, (a, b) in enumerate(offs) if b > s and a < e]
            ospans.append((b0 + toks[0], b0 + toks[-1] + 1) if toks else (b0 + len(qids) - 1, b0 + len(qids)))
        return np.array(ids), ospans, (b0 + len(qids) - 3, b0 + len(qids))

    def probs(self, state: Any, question: dict) -> tuple[str, list[str], list[str], np.ndarray]:
        # Some numpy builds on Apple silicon raise false divide/overflow/invalid flags in matmul.
        # Silence the flags and check the result itself.
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            out = self._probs(state, question)
        if not np.isfinite(out[3]).all():
            raise FloatingPointError(f"{self.name} produced a non-finite probability; the model file may be damaged")
        return out

    def _probs(self, state: Any, question: dict) -> tuple[str, list[str], list[str], np.ndarray]:
        kind, opts = _options(question)
        if self.static:
            p = self.static.probs(state, question.get("instructions"), kind, opts)
            return kind, [n for n, _ in opts], [d for _, d in opts], p
        ids, ospans, ans = self._encode(state, question.get("instructions"), kind, opts)
        br = branch_roles(len(ids), ospans) if self.branch else None
        h = self.encoder(ids, *br) if br else self.encoder(ids)
        hq = h[ans[0]:ans[1]].mean(0)
        hk = np.stack([h[a:b].mean(0) for a, b in ospans])
        logits = self.head(hq, hk) / float(self.temps.get(kind, 1.0))
        return kind, [n for n, _ in opts], [d for _, d in opts], softmax(logits)

    # ---- the /v1/systemone contract -----------------------------------------------------
    def ask(self, state: Any, questions: Mapping[str, dict], *, images: Any = None, audio: Any = None,
            pack: str | None = None) -> Answers:
        """Answer every question about the state. Raises ValueError for a malformed request.

        images, audio and pack exist so that code written for a server fails clearly here: the
        local models read text only."""
        if images or audio or pack:
            raise ValueError("local Sparrow models read text only: no images, audio or packs; use a server for those")
        check_state(state)
        check_questions(questions)
        started = time.perf_counter()
        if self.static:
            text, limit = _content(state), self.static.max_len
            if len(text) > limit and len(self.static.tok.encode(text, limit + 1)) > limit:
                self._warn_long(f"only the first {limit} tokens of the state were read")
        out: dict[str, Any] = {}
        for name, q in questions.items():
            kind, names, descs, p = self.probs(state, q)
            if kind == "noul":
                out[name] = {"type": "noul", "noul": round(float(p[1]), 4)}
            elif kind == "choice":
                n = len(p)
                i = int(p.argmax())
                out[name] = {"type": "choice", "choice": names[i],
                             "probabilities": {k: round(float(x), 4) for k, x in zip(names, p)},
                             "confidence": round(float((n * p[i] - 1) / (n - 1)), 4)}
            else:
                lv = np.arange(len(p))
                ev = float((lv * p).sum())
                sd = float(np.sqrt((((lv - ev) ** 2) * p).sum()))
                out[name] = {"type": "score", "score": round(ev, 4),
                             "legend": dict(zip(names, descs)),
                             "probabilities": {k: round(float(x), 4) for k, x in zip(names, p)},
                             "confidence": round(1 - sd / ((len(p) - 1) / 2), 4)}
        return Answers(out, model=self.name, latency_ms=round((time.perf_counter() - started) * 1000, 2))

    __call__ = ask

    def _warn_long(self, what: str) -> None:
        warnings.warn(f"{self.name}: {what}. Put the facts that matter in a shorter state.", stacklevel=4)

    def close(self) -> None:
        """Nothing to release; here so local and remote deciders can be used the same way."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def __repr__(self) -> str:
        return f"Decider({self.name!r})"


# ---- one-line calls on the default decider ------------------------------------------------------

@lru_cache(maxsize=1)
def _default():
    return connect()


def yes_no(state: Any, question: str, **kw: Any) -> YesNo:
    """connect().yes_no(...), loading the default decider once."""
    return _default().yes_no(state, question, **kw)


def choose(state: Any, question: str, options: Mapping[str, str] | Iterable[str], **kw: Any) -> Choice:
    """connect().choose(...), loading the default decider once."""
    return _default().choose(state, question, options, **kw)


def score(state: Any, question: str, levels: Iterable[str], **kw: Any) -> Score:
    """connect().score(...), loading the default decider once."""
    return _default().score(state, question, levels, **kw)
