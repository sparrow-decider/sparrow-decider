"""sparrow_decider: few-MB decision models for agents. numpy only.

    from sparrow_decider import connect
    d = connect()                            # bundled default model; or connect("http://host:8000")

    r = d.choose("User: I was charged twice, I want my money back", "Which tool fits this request?",
                 {"flights": "search and book flights", "refunds": "refund a payment", "weather": "forecasts"})
    r.value, r.probability, r.unsure         # value is None when the model is unsure: there is a default
                                             # cut-off (0.60 for three answers); r.best is the top answer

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
import re
import shutil
import sys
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
from .questions import content as _content, kind_of as _kind_of, options as _options
from .results import Answers, Choice, Score, YesNo, decide
from .static import StaticModel
from .tokenizer import BPETokenizer

__version__ = "0.5.1"
__all__ = ["Decider", "RemoteDecider", "AsyncDecider", "connect", "connect_async", "yes_no", "choose", "score",
           "Answers", "YesNo", "Choice", "Score", "decide", "SparrowError", "SparrowAPIError",
           "SparrowConnectionError", "SparrowTimeout", "available_models", "add_model", "__version__"]

_HERE = os.path.dirname(__file__)
DEFAULT_MODEL = "sparrow-nano-general-v1.1"


LIMITS_URL = "https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/limits.md#the-order-of-the-answers"
EXPERIMENTAL = ("sparrow-tiny-", "sparrow-small-")
LOOKUP_URL = "https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/limits.md#the-experimental-lookup"
MODELS_URL = "https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/models.md#maths-threads"
# What limits the threads of the maths library numpy uses. Read when numpy loads, so set before Python starts.
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
               "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS")
_warned: set[str] = set()

# What a model file may hold. The largest released model is 47 MB; these leave room and still stop a
# damaged or hostile file from asking for memory it has no data for.
MAX_CONFIG, MAX_TOKENIZER, MAX_WEIGHTS = 1 << 20, 64 << 20, 1 << 30
MEMBERS = {"config.json": MAX_CONFIG, "tokenizer.json": MAX_TOKENIZER, "model.npz": MAX_WEIGHTS}
_STEM = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")          # no spaces: "name (1).sparrow" is a browser's second copy
_VERSION = re.compile(r"-v(\d+(?:\.\d+)*)$")


def _search_dirs() -> list[str]:
    extra = os.environ.get("SPARROW_MODELS", os.path.expanduser("~/.cache/sparrow-decider"))
    return [os.path.join(_HERE, "models")] + [d for d in extra.split(os.pathsep) if d]


def _stems(folder: str) -> list[str]:
    """Model names in a folder: regular files called NAME.sparrow. Copies with a space in the name, such as
    "NAME (1).sparrow", unfinished downloads and folders are not models."""
    try:
        files = os.listdir(folder)
    except OSError:
        return []
    return [f[:-8] for f in files if f.endswith(".sparrow") and _STEM.fullmatch(f[:-8])
            and os.path.isfile(os.path.join(folder, f))]


def _newest(stem: str) -> tuple:
    m = _VERSION.search(stem)
    return (tuple(int(x) for x in m[1].split(".")) if m else (), stem)


def available_models() -> list[str]:
    """Names of the models that Decider.load() can find without a path."""
    out: set[str] = set()
    for d in _search_dirs():
        out.update(_stems(d))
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
    for d in _search_dirs():                       # the exact name first: a model saved by `sparrow-decider tune --out NAME`
        if key in _stems(d):
            return os.path.join(d, key + ".sparrow")
    key = key if key.startswith("sparrow-") else f"sparrow-{key}"
    for d in _search_dirs():
        hits = [f for f in _stems(d) if f.startswith(key)]
        if hits:
            return os.path.join(d, max(hits, key=_newest) + ".sparrow")  # newest version wins: v1.10 is after v1.9
    if any(c in name for c in "/\\"):
        raise FileNotFoundError(f"no model file at {name!r}")
    raise FileNotFoundError(f"no model {name!r}{_did_you_mean(name)}; available: {', '.join(available_models()) or 'none'}. "
                            "The larger models (micro, tiny, small) are at https://huggingface.co/sparrow-decider: "
                            "put the .sparrow file in ~/.cache/sparrow-decider or pass its path.")


def _bad(path: str, why: str, fix: str = "") -> ValueError:
    fix = fix or ("If you downloaded or copied it, that may have been interrupted: delete it and fetch it again."
                  if not path.startswith(os.path.join(_HERE, "models")) else
                  "It came with the package: reinstall with `pip install --force-reinstall sparrow-decider`.")
    return ValueError(f"{path} cannot be used as a model: {why}. {fix}")


def _check_arrays(raw: bytes) -> None:
    """Refuse weights whose headers ask for more memory than the file has data for. numpy sets the memory aside
    before it reads the data, so a damaged header must be caught first. Raises ValueError."""
    from numpy.lib import format as npy
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        if not infos or len(infos) > 4096 or len({i.filename for i in infos}) != len(infos):
            raise ValueError("the weights are empty, repeat a name or hold over 4096 arrays")
        for info in infos:
            if info.header_offset + info.compress_size > len(raw) or info.compress_size > len(raw):
                raise ValueError(f"the array {info.filename!r} points outside the file")
            if info.compress_type != zipfile.ZIP_STORED and info.file_size > 1100 * info.compress_size + 4096:
                raise ValueError(f"the array {info.filename!r} claims more data than it can hold")
            total += info.file_size
            if total > MAX_WEIGHTS:
                raise ValueError(f"the weights claim over {MAX_WEIGHTS >> 20} MB")
            with z.open(info) as f:
                version = npy.read_magic(f)
                if version not in ((1, 0), (2, 0)):
                    raise ValueError(f"the array {info.filename!r} is in an unknown format version {version}")
                shape, _, dtype = (npy.read_array_header_1_0 if version == (1, 0) else npy.read_array_header_2_0)(f)
                start = f.tell()
            if dtype.hasobject or dtype.kind not in "iuf" or dtype.itemsize > 8:
                raise ValueError(f"the array {info.filename!r} holds {dtype}, not plain numbers")
            want = dtype.itemsize
            for n in shape:
                want *= int(n)
            if want != info.file_size - start:
                raise ValueError(f"the array {info.filename!r} says it holds {want} bytes of numbers, "
                                 f"and the file has {info.file_size - start}")


def _read_model(path: str) -> tuple[dict, dict, dict[str, np.ndarray]]:
    """-> (config, tokenizer, weights) of a .sparrow file. Raises ValueError, with the reason, for a file that is
    cut short, is something else, or declares sizes it has no data for."""
    if os.path.isdir(path):
        raise _bad(path, "it is a folder, not a file", "Pass the .sparrow file itself.")
    try:
        if os.path.getsize(path) == 0:
            raise _bad(path, "the file is empty")
        with zipfile.ZipFile(path) as zf:
            have: dict[str, zipfile.ZipInfo] = {}
            for info in zf.infolist():
                if info.filename in MEMBERS and info.filename in have:
                    raise _bad(path, f"it holds {info.filename} twice")
                have[info.filename] = info
            parts = {}
            for name, limit in MEMBERS.items():
                if name not in have:
                    raise _bad(path, f"it has no {name} inside", "Is this a .sparrow file? The C runtime's .spb files and "
                               "other archives do not load here.")
                if have[name].file_size > limit:
                    raise _bad(path, f"its {name} claims {have[name].file_size} bytes, over the limit of {limit}",
                               "No released model is that large, so the file is damaged or is not a model.")
                with zf.open(have[name]) as f:
                    parts[name] = f.read(limit + 1)
                if len(parts[name]) != have[name].file_size:
                    raise _bad(path, f"its {name} is not the size the file says")
        cfg, tk = json.loads(parts["config.json"]), json.loads(parts["tokenizer.json"])
        if not isinstance(cfg, dict) or not isinstance(tk, dict):
            raise _bad(path, "its config or tokenizer is not a JSON object")
        raw = parts.pop("model.npz")
        _check_arrays(raw)
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            weights = _dequant({k: z[k] for k in z.files})
    except ValueError as e:
        raise e if str(e).startswith(path) else _bad(path, str(e) or type(e).__name__) from None
    except (zipfile.BadZipFile, EOFError, KeyError, IndexError, TypeError, NotImplementedError, MemoryError,
            OverflowError, UnicodeDecodeError, RecursionError, RuntimeError) as e:
        why = "it is not a complete .sparrow file" if isinstance(e, (zipfile.BadZipFile, EOFError)) else "its contents are damaged"
        raise _bad(path, f"{why} ({type(e).__name__}: {e})") from None
    except OSError as e:
        if isinstance(e, FileNotFoundError):
            raise
        raise _bad(path, f"it cannot be read ({e})", "Check the file's permissions.") from None
    return cfg, tk, weights


def add_model(source: str | os.PathLike, folder: str | os.PathLike | None = None) -> str:
    """Copy a .sparrow file into the folder where models are found by name, and return the new path.

    The file is checked first and copied under a temporary name, so an interrupted copy leaves no model
    behind. If the same model is already there, nothing is copied. `folder` defaults to the first folder
    of $SPARROW_MODELS, else ~/.cache/sparrow-decider."""
    source = os.fspath(source)
    if not os.path.isfile(source):
        raise FileNotFoundError(f"no model file at {source!r}")
    stem = os.path.basename(source).removesuffix(".sparrow")
    if not os.path.basename(source).endswith(".sparrow") or not _STEM.fullmatch(stem):
        raise ValueError(f"{os.path.basename(source)!r} is not a model file name. Rename it to NAME.sparrow, with letters, "
                         "digits, dots and dashes only, for example sparrow-micro-general-v1.1.sparrow")
    Decider.load(source)                               # refuses a file that is cut short or is not a model
    folder = os.fspath(folder) if folder is not None else _search_dirs()[1] if len(_search_dirs()) > 1 \
        else os.path.expanduser("~/.cache/sparrow-decider")
    target = os.path.join(folder, stem + ".sparrow")
    if os.path.exists(target):
        if os.path.isfile(target) and _same_bytes(source, target):
            return target
        raise ValueError(f"a different file is already at {target}. A released model never changes, so one of the two is "
                         "not the model it is named after. Remove that file first if you want this one.")
    os.makedirs(folder, exist_ok=True)
    part = os.path.join(folder, f".{stem}.{os.getpid()}.part")
    try:
        with open(source, "rb") as src, open(part, "wb") as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
            dst.flush()
            os.fsync(dst.fileno())
        os.replace(part, target)
    finally:
        if os.path.exists(part):
            os.remove(part)
    return target


def _same_bytes(a: str, b: str) -> bool:
    if os.path.getsize(a) != os.path.getsize(b):
        return False
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            x, y = fa.read(1 << 20), fb.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


_LAZY = ("encoder.embeddings.tok_embeddings.weight", "emb.weight")
_OUTSIDE: dict = {"skip_file_prefixes": (_HERE,)} if sys.version_info >= (3, 12) else {}   # a warning points at the caller's line


def _caller_level() -> int:
    """The stacklevel of the first frame outside this package, for Python before 3.12 (no skip_file_prefixes)."""
    frame, level = sys._getframe(1), 1
    while frame is not None and os.path.abspath(frame.f_code.co_filename).startswith(_HERE):
        frame, level = frame.f_back, level + 1
    return level


def _threads_hint() -> str:
    """One more sentence for the two larger models on a machine with many cores and no thread limit set."""
    if (os.cpu_count() or 1) <= 4 or any(os.environ.get(v) for v in THREAD_VARS):
        return ""
    return (f". It can also be several times slower than it should be on this machine's {os.cpu_count()} cores, because the "
            f"maths library starts a thread for each: set OPENBLAS_NUM_THREADS=1 (or 4) before Python starts. See {MODELS_URL}")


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
        self._tuned_note = False       # set once this object has said that it was asked a question it was not tuned on
        self.path: str | None = None   # the file it was loaded from, when it came from one
        self._lookup = None            # the experimental lookup over this model's table, made on first use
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
        cfg, tk, weights = _read_model(path)
        try:
            if cfg.get("arch") in ("static", "pico"):
                d = cls(cfg, weights, static_vocab=tk["vocab"])
            else:
                pieces = tk["pieces"]
                keep = {i: i for i in range(len(pieces))}
                vocab = {p: i for i, p in enumerate(pieces)}
                added = {p: vocab[p] for p in tk["added"]}
                tok = BPETokenizer(vocab, tk["merges"], added, keep, vocab["[CLS]"], vocab["[SEP]"], vocab["[PAD]"])
                d = cls(cfg, weights, tok)
            d._self_check()
            d.path = path
        except (KeyError, IndexError, TypeError, ValueError, AttributeError, ArithmeticError, MemoryError) as e:
            raise _bad(path, f"its parts do not fit together ({type(e).__name__}: {e})") from None
        if d.name.startswith(EXPERIMENTAL) and d.name not in _warned:
            _warned.add(d.name)
            warnings.warn(f"{d.name} is experimental: its answer can change when only the order of the answers changes. "
                          "In our test of 200 questions, each asked in four orders, tiny changed its pick on 34.5% and "
                          f"small on 29.0%; nano and micro changed none. See {LIMITS_URL}" + _threads_hint(),
                          UserWarning, stacklevel=2, **_OUTSIDE)
        return d

    def _self_check(self) -> None:
        """Wrong shapes in a model file show up here, at load, and not later in the middle of someone's request."""
        if self.static:
            rows = self.static.emb.shape[0]
            if not all(isinstance(i, int) and 0 <= i < rows for i in self.static.tok.vocab.values()):
                raise ValueError("the tokenizer names words that the weights have no row for")
        with np.errstate(all="ignore"):
            p = self._probs("check: 1", {"type": "choice", "instructions": "check", "criteria": {"a": "one", "b": "two"}})[3]
        if p.shape != (2,) or not np.isfinite(p).all():
            raise ValueError("a test question did not get two finite probabilities")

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
        if self.cfg.get("tuned") and not self._tuned_note:
            self._note_other_question(questions)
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

    def _note_other_question(self, questions: Mapping[str, dict]) -> None:
        """Warn, once for this object, when a tuned model is asked something other than what it was tuned on."""
        tuned = self.cfg["tuned"]
        if not isinstance(tuned, dict) or not tuned.get("question") or not tuned.get("options"):
            return
        want = set(map(str, tuned["options"]))
        for q in questions.values():
            crit = q.get("criteria")
            if _kind_of(q) != "choice":
                what = "asks a yes/no question" if _kind_of(q) == "noul" else "asks for a score"
            elif set(map(str, crit)) != want:
                what = "gives it other answers"
            elif _content(q.get("instructions")) != str(tuned["question"]).strip():
                what = "asks another question"
            else:
                continue
            self._tuned_note = True
            names = ", ".join(list(map(str, tuned["options"]))[:8]) + (", ..." if len(want) > 8 else "")
            start = self.cfg.get("tuned_from") or "the model it was tuned from"
            warnings.warn(f"{self.name} was tuned for one question, {tuned['question']!r}, with the answers {names}. This call "
                          f"{what}, which its tuning report does not cover: the answer may be confident and wrong. "
                          f"Use {start} for anything else.", UserWarning, stacklevel=3 if _OUTSIDE else _caller_level(), **_OUTSIDE)
            return

    def _other_method(self, method: str, state: Any, question: str, options: Any, examples: Any) -> Any:
        """choose(..., method="lookup"): EXPERIMENTAL, see sparrow_decider.lookup. The model itself is not run."""
        if method != "lookup":
            raise ValueError(f'method must be "lookup" or left out, not {method!r}')
        from . import lookup as lk
        from .friendly import _plain
        from .questions import choice_question
        check_state(state)
        q = choice_question(question, options)
        try:
            check_questions({"q": q})
        except ValueError as e:
            raise _plain(e) from None
        if self._lookup is None:
            self._lookup = lk.Lookup.of(self)
        if "lookup" not in _warned:
            _warned.add("lookup")
            warnings.warn('method="lookup" is experimental. It picks the answer whose description is nearest to the text in '
                          "this model file's embedding table: the model is not run and the question is not read. With "
                          "sparrow-nano-general it was measured on one public set (365 of 600 right, against 300 for the "
                          "model as shipped). An answer counts as sure at 0.90 or above unless you pass min_probability. It can be "
                          "wrong with a high probability. Its settings and results may change in any release. Check it on "
                          f"your own rows with sparrow-decider eval. See {LOOKUP_URL}", UserWarning,
                          stacklevel=2 if _OUTSIDE else 4, **_OUTSIDE)      # the line that called choose()
        return lk.answer(self._lookup, state, {n: d for n, d in _options(q)[1]}, examples)

    def _warn_long(self, what: str) -> None:
        warnings.warn(f"{self.name}: {what}. Put the facts that matter in a shorter state.", stacklevel=4)

    def close(self) -> None:
        """Nothing to release; here so local and remote deciders can be used the same way."""

    def __enter__(self) -> "Decider":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def __repr__(self) -> str:
        return f"Decider({self.name!r})"


# ---- one-line calls on the default decider ------------------------------------------------------

@lru_cache(maxsize=1)
def _default():
    return connect()


@lru_cache(maxsize=8)
def _named(model: str):
    return connect(model)


def _one(model: Any):
    """The decider behind the one-line calls: the default one, or `model` (a name, a path, a URL or a decider)."""
    if model is None:
        return _default()
    return _named(os.fspath(model)) if isinstance(model, (str, os.PathLike)) else connect(model)


def yes_no(state: Any, question: str, *, model: Any = None, **kw: Any) -> YesNo:
    """connect().yes_no(...), loading the default decider once.

    The result's `value` is True, False, or None when the model is unsure: below 0.70 unless you pass
    `min_probability`. `best` always holds the likelier answer. `model` names another model to ask."""
    return _one(model).yes_no(state, question, **kw)


def choose(state: Any, question: str, options: Mapping[str, str] | Iterable[str], *, model: Any = None, **kw: Any) -> Choice:
    """connect().choose(...), loading the default decider once.

        r = choose("User: I was charged twice", "Which team?", {"billing": "charges, refunds", "travel": "flights"})
        if r.unsure:                 # r.value is None: the top answer did not reach the cut-off
            print("unsure, best guess", r.best, r.probability)

    There is a default cut-off even when you pass none: 0.70 for two options, 0.60 for three, 0.55 for four,
    towards 0.40 for many. Below it `value` is None and `unsure` is True; `best` always holds the top answer and
    `or_else(x)` gives `value`, or `x` when unsure. Pass `min_probability` to set your own (0 always answers).
    `model` names another model to ask, such as one saved by `sparrow-decider tune --out NAME`.

    EXPERIMENTAL: `method="lookup"` picks the answer nearest to the text in the model file's own embedding table
    and does not run the model; `examples={answer: [texts]}` adds labelled texts with no training step. It warns
    once, and its cut-off is 0.90 unless you pass `min_probability`. Without `method` nothing changes."""
    return _one(model).choose(state, question, options, **kw)


def score(state: Any, question: str, levels: Iterable[str], *, model: Any = None, **kw: Any) -> Score:
    """connect().score(...), loading the default decider once. `value` is None when the model is unsure; `best`
    always holds the expected level. `model` names another model to ask."""
    return _one(model).score(state, question, levels, **kw)
