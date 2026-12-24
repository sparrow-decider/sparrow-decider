"""sparrow-decider eval: score a model on your own labelled rows, with nothing to write and nothing to install.

    sparrow-decider eval tickets.csv -o "billing=charges, refunds" -o "shipping=parcels, delivery"

The file needs a header row with the columns `text` and `label`. The report always puts how many rows were
answered beside how many of those were right, lists the wrong answers the model was sure of, and, when there
are enough rows to hold some apart, sets a word-count classifier beside the model on the same held-apart rows.

    from sparrow_decider.evaluate import evaluate, read_rows
    texts, labels, _ = read_rows("tickets.csv")
    report = evaluate(texts, labels, options={"billing": "charges, refunds", "shipping": "parcels, delivery"})
"""
from __future__ import annotations

import csv
import difflib
import io
import json
import os
import textwrap
from typing import Any, Iterable, Mapping, Sequence

import numpy as np

from . import __version__, connect
from ._wordcount import WordCounts
from .results import default_min_probability

QUESTION = "Which answer fits this message?"
TEXT_COLUMNS, LABEL_COLUMNS = ("text", "message"), ("label", "team")
CUTOFFS = (0.5, 0.7, 0.9)
CONFIDENT = 0.7                    # a wrong answer at this probability or more is listed as a confident mistake
MIN_ROWS = 40                      # fewer labelled rows than this are not split: the held-apart part would be too small
HOLD_OUT = 4                       # one row in four is held apart
SHOWN = 10
ANSWERS_DOC = "https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/your-own-data.md#writing-good-answers"


# ---- the file ------------------------------------------------------------------------------------------------

def read_rows(path: str | os.PathLike) -> tuple[list[str], list[str], dict]:
    """A CSV file with a header row and the columns text and label -> (texts, labels, what was left out).

    `message` is read as `text` and `team` as `label`, so a file exported by the support desk example works.
    Rows with no text or no label are left out and counted. Raises ValueError with what to fix."""
    path = os.fspath(path)
    if os.path.isdir(path):
        raise ValueError(f"{path} is a folder. Pass a CSV file with the columns text and label.")
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            raw = f.read()
    except UnicodeDecodeError:
        raise ValueError(f"{path} is not UTF-8 text. In a spreadsheet, save it as 'CSV UTF-8'.") from None
    if not raw.strip():
        raise ValueError(f"{path} is empty. It needs a header row with the columns text and label, then one row for each message.")
    first = raw.lstrip().splitlines()[0]
    sep = "\t" if "\t" in first and "," not in first else ";" if first.count(";") > first.count(",") else ","
    csv.field_size_limit(1 << 24)
    try:
        rows = list(csv.reader(io.StringIO(raw), delimiter=sep))
    except csv.Error as e:
        raise ValueError(f"{path} is not a readable CSV file ({e}). In a spreadsheet, save it as 'CSV UTF-8'.") from None
    rows = [r for r in rows if any(c.strip() for c in r)]
    names = [c.strip().lower() for c in rows[0]]
    t = next((names.index(c) for c in TEXT_COLUMNS if c in names), None)
    lb = next((names.index(c) for c in LABEL_COLUMNS if c in names), None)
    if t is None or lb is None:
        raise ValueError(f"{path} needs a header row with the columns text and label. Its first row is: "
                         f"{', '.join(c.strip() for c in rows[0])[:200] or 'empty'}.")
    texts, labels, where, no_text, no_label = [], [], [], 0, 0
    for n, r in enumerate(rows[1:], 2):                      # row 1 is the header, as a spreadsheet numbers them
        text = r[t].strip() if t < len(r) else ""
        label = r[lb].strip() if lb < len(r) else ""
        if not text:
            no_text += 1
        elif not label:
            no_label += 1
        else:
            texts.append(text)
            labels.append(label)
            where.append(n)
    if not texts:
        raise ValueError(f"{path} has no row with both a text and a label.")
    return texts, labels, {"no_text": no_text, "no_label": no_label, "row_numbers": where}


def read_options(given: Iterable[str] = (), file: str | os.PathLike | None = None) -> dict[str, str]:
    """Answers from `-o "name=description"` values, or from a file: a JSON object {name: description}, or one
    `name=description` on each line. A name alone has no description. Empty when nothing was given."""
    lines = list(given)
    if file is not None:
        if lines:
            raise ValueError("give the answers with -o or with --options FILE, not both")
        file = os.fspath(file)
        try:
            with open(file, encoding="utf-8-sig") as f:
                raw = f.read()
        except OSError as e:
            raise ValueError(f"cannot read the options file {file}: {e.strerror or e}") from None
        except UnicodeDecodeError:
            raise ValueError(f"the options file {file} is not UTF-8 text") from None
        if raw.lstrip().startswith("{"):
            try:
                obj = json.loads(raw)
            except ValueError as e:
                raise ValueError(f"the options file {file} is not valid JSON: {e}") from None
            if not isinstance(obj, dict) or not all(v is None or isinstance(v, str) for v in obj.values()):
                raise ValueError(f'the options file {file} must be one JSON object: {{"name": "description", ...}}')
            return {str(k).strip(): (v or "").strip() for k, v in obj.items()}
        lines = [x for x in raw.splitlines() if x.strip() and not x.lstrip().startswith("#")]
    out: dict[str, str] = {}
    for line in lines:
        name, _, desc = line.partition("=")
        name = name.strip()
        if not name:
            raise ValueError(f"an answer needs a name before the = sign: {line!r}")
        if name in out:
            raise ValueError(f"the answer {name!r} is given twice")
        out[name] = desc.strip()
    return out


def settle_options(options: Mapping[str, str] | Iterable[str] | None, labels: Sequence[str]) -> tuple[dict[str, str], str]:
    """-> (answers, where they came from). With none given they are the labels, in order of first appearance.
    Raises ValueError when a label is not one of the answers: such a row could never be right."""
    if options:
        opts = {str(k): str(v or "") for k, v in options.items()} if isinstance(options, Mapping) else {str(k): "" for k in options}
        source = "given"
    else:
        opts, source = dict.fromkeys(labels, ""), "labels"
    if not 2 <= len(opts) <= 255:
        raise ValueError(f"a choice needs 2 to 255 answers; there {'is' if len(opts) == 1 else 'are'} {len(opts)}"
                         + (": the label column holds one value only" if source == "labels" else ""))
    strangers = [x for x in dict.fromkeys(labels) if x not in opts]
    if strangers:
        lower = {k.lower(): k for k in opts}
        hints = []
        for s in strangers[:5]:
            close = lower.get(s.lower()) or next(iter(difflib.get_close_matches(s, opts, 1, 0.75)), None)
            hints.append(f"{s!r}" + (f" (did you mean {close!r}?)" if close else ""))
        more = f" and {len(strangers) - 5} more" if len(strangers) > 5 else ""
        raise ValueError(f"the label column holds {'values that are' if len(strangers) > 1 else 'a value that is'} not one of "
                         f"the answers: {', '.join(hints)}{more}. The answers are: {', '.join(opts)}. Labels must match a name exactly.")
    return opts, source


# ---- scoring -------------------------------------------------------------------------------------------------

def probabilities(decider: Any, texts: Sequence[str], question: str, options: Mapping[str, str]) -> np.ndarray:
    """One row per text, one column per answer, through the same call a program makes."""
    q = {"type": "choice", "instructions": question, "criteria": dict(options)}
    names = list(options)
    out = np.zeros((len(texts), len(names)))
    for i, text in enumerate(texts):
        p = decider.ask(text, {"q": q})["q"]["probabilities"]
        out[i] = [p[n] for n in names]
    return out


def hold_out(y: np.ndarray, seed: int = 0, parts: int = HOLD_OUT) -> np.ndarray:
    """True for the rows held apart: one in `parts`, spread evenly over the labels, the same rows for the same seed."""
    rng, part = np.random.default_rng(seed), np.zeros(len(y), int)
    order = np.concatenate([rng.permutation(np.where(y == c)[0]) for c in np.unique(y)])
    part[order] = np.arange(len(y)) % parts
    return part == parts - 1


def cutoff_table(top: np.ndarray, right: np.ndarray, cutoffs: Iterable[float]) -> list[dict]:
    """For each cut-off: how many rows were answered, and how many of those were right and wrong."""
    out = []
    for c in sorted({round(float(c), 4) for c in cutoffs}):
        kept = top >= c
        out.append({"cutoff": c, "answered": int(kept.sum()), "right": int((kept & right).sum()),
                    "wrong": int((kept & ~right).sum())})
    return out


def compare(a_right: np.ndarray, b_right: np.ndarray) -> tuple[str, bool]:
    """Which of two methods has more right answers on the same rows: ("first" | "second" | "level", clear).
    The gap is clear when chance alone would rarely give it (McNemar, 95%)."""
    a, b = np.asarray(a_right, bool), np.asarray(b_right, bool)
    won, lost = int((a & ~b).sum()), int((b & ~a).sum())
    clear = won + lost > 0 and abs(won - lost) / (won + lost) ** 0.5 > 1.96
    return ("level" if a.sum() == b.sum() else "first" if a.sum() > b.sum() else "second"), bool(clear)


def word_count_scores(texts: Sequence[str], y: np.ndarray, held: np.ndarray, answers: int) -> np.ndarray:
    """Right or wrong on each held-apart row, for a word-count classifier that learned from the other rows."""
    train = np.where(~held)[0]
    model = WordCounts().fit([texts[i] for i in train], y[train], answers)
    return model.predict([texts[i] for i in np.where(held)[0]]) == y[held]


def evaluate(texts: Sequence[str], labels: Sequence[str], options: Mapping[str, str] | Iterable[str] | None = None, *,
             question: str | None = None, model: Any = None, cutoffs: Iterable[float] | None = None,
             seed: int = 0, row_numbers: Sequence[int] | None = None) -> dict:
    """Score a model on labelled rows. `model` is a name, a .sparrow path, a server URL or a decider; the default
    is the included model. Returns the report that `sparrow-decider eval --json` prints. `row_numbers` name the
    rows in the confident mistakes; without them the rows are numbered from 1.

    A model made by `sparrow-decider tune` carries its question and answers, and they are used when none are given."""
    if len(texts) != len(labels) or not len(texts):
        raise ValueError("evaluate needs one label for each text, and at least one row")
    d = connect(model)
    try:
        tuned = getattr(d, "cfg", {}).get("tuned") or {}
        if not options and tuned.get("options"):
            options = tuned["options"]
            question = question or tuned.get("question")
        opts, source = settle_options(options, labels)
        question = question or QUESTION
        names = list(opts)
        y = np.array([names.index(x) for x in labels])
        p = probabilities(d, texts, question, opts)
    finally:
        if d is not model:                                   # a decider made here is closed here
            d.close()
    pick, top = p.argmax(1), p.max(1)
    right = pick == y
    default = default_min_probability(len(names))
    wrong_sure = [i for i in np.argsort(-top, kind="stable") if top[i] >= CONFIDENT and not right[i]]
    report: dict[str, Any] = {
        "package": __version__, "model": getattr(d, "name", None) or getattr(d, "url", ""), "tuned_model": bool(tuned),
        "question": question, "answers": opts, "answers_from": source,
        "descriptions": sum(1 for v in opts.values() if v), "rows": len(texts),
        "always_answering": {"answered": len(texts), "right": int(right.sum())},
        "default_cutoff": default,
        "cutoffs": cutoff_table(top, right, [default, *(CUTOFFS if cutoffs is None else cutoffs)]),
        "by_answer": [{"answer": n, "rows": int((y == k).sum()), "right": int((right & (y == k)).sum()),
                       "picked": int((pick == k).sum())} for k, n in enumerate(names)],
        "confident_mistakes": {"probability": CONFIDENT, "count": len(wrong_sure),
                               "rows": [{"row": int(row_numbers[i]) if row_numbers else int(i) + 1, "text": texts[i], "label": labels[i], "picked": names[pick[i]],
                                         "probability": round(float(top[i]), 4)} for i in wrong_sure]},
    }
    if len(texts) >= MIN_ROWS:
        held = hold_out(y, seed)
        wc = word_count_scores(texts, y, held, len(names))
        ahead, clear = compare(right[held], wc)
        report["word_count"] = {"held_apart": int(held.sum()), "learned_from": int((~held).sum()),
                                "sparrow_right": int(right[held].sum()), "word_count_right": int(wc.sum()),
                                "ahead": {"first": "sparrow", "second": "word-count classifier", "level": "level"}[ahead],
                                "gap_is_clear": clear, "seed": seed}
    else:
        report["word_count"] = None
        report["word_count_note"] = (f"{len(texts)} labelled rows are too few to hold some apart; the comparison with a "
                                     f"word-count classifier needs {MIN_ROWS}.")
    return report


# ---- the report as text --------------------------------------------------------------------------------------

def _short(text: str, n: int = 72) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n - 3] + "..."


def _wrap(names: Sequence[str], indent: str = "            ") -> str:
    return "\n".join(textwrap.wrap(", ".join(names), 100, initial_indent=indent, subsequent_indent=indent,
                                   break_long_words=False, break_on_hyphens=False)).lstrip()


def chance_note(n: int, clear: bool) -> list[str]:
    return [] if clear else [f"  With {n} rows a gap of this size can be chance: label more rows before you decide."]


def render_cutoffs(rows: Sequence[Mapping], total: int, default: float | None) -> list[str]:
    lines = ["  cut-off           answered      right   wrong"]
    for r in rows:
        mark = " (default)" if default is not None and r["cutoff"] == round(default, 4) else ""
        lines.append(f"  {r['cutoff']:.2f}{mark:<10}   {r['answered']:>5} of {total:<5} {r['right']:>5}   {r['wrong']:>5}")
    return lines


def render(r: Mapping, file: str = "", left_out: Mapping | None = None) -> str:
    """The report as plain text."""
    left_out = left_out or {}
    n, names = r["rows"], list(r["answers"])
    local = not str(r["model"]).startswith(("http://", "https://"))
    skipped = [f"{left_out[k]} with no {w}" for k, w in (("no_label", "label"), ("no_text", "text")) if left_out.get(k)]
    lines = [
        f"sparrow-decider eval: {file or 'your rows'}, scored on this machine, just now." + (" No network was used." if local else ""),
        "",
        f"  package   sparrow-decider {r['package']}",
        f"  model     {r['model']}" + (", a tuned model" if r["tuned_model"] else ""),
        f"  rows      {n} with a text and a label" + (f" ({', '.join(skipped)} left out)" if skipped else ""),
        f"  question  \"{r['question']}\"",
        f"  answers   {len(names)}: " + _wrap(names),
    ]
    if r["tuned_model"]:
        lines.append("            A tuned model scores too well on the rows it learned from. Score it on other rows.")
    elif not r["descriptions"]:
        lines += ["            These are names only" + (", taken from the label column" if r["answers_from"] == "labels" else "") + ".",
                  "            The model matches words, so a short description of each answer usually helps:",
                  "            -o \"name=description\" or --options FILE."]
    a = r["always_answering"]
    lines += ["", "Right answers",
              f"  always answering     {a['right']} of {n} right", "",
              "  With a cut-off, the model answers only at or above that probability and leaves the rest to you:",
              *render_cutoffs(r["cutoffs"], n, r["default_cutoff"]), "",
              f"  The default cut-off for {len(names)} answers is {r['default_cutoff']:.2f}. Below it, choose() returns value=None and",
              "  .best still holds the top answer. Set your own with min_probability."]
    width = min(max(len(x) for x in names), 28)
    lines += ["", "By answer"]
    lines += [f"  {_short(b['answer'], 28):<{width}}   {b['rows']:>5} {'row ' if b['rows'] == 1 else 'rows'}   {b['right']:>5} right   "
              f"picked {b['picked']} {'time' if b['picked'] == 1 else 'times'}"
              for b in r["by_answer"]]
    m = r["confident_mistakes"]
    lines += ["", f"Confident mistakes: {m['count']} wrong at a probability of {m['probability']:.2f} or more"]
    for row in m["rows"][:SHOWN]:
        where = f"row {row['row']}"
        lines.append(f"  {where:<9} {row['probability']:.2f}   picked {row['picked']}, label {row['label']}   \"{_short(row['text'], 60)}\"")
    if m["count"] > SHOWN:
        lines.append(f"  The first {SHOWN} are shown; --json has all {m['count']}.")
    if m["count"]:
        lines.append("  A cut-off does not remove these. Check them before you let the model answer alone.")
    w = r["word_count"]
    lines += ["", "Beside a word-count classifier"]
    if w is None:
        lines.append(f"  Not run: {r['word_count_note']}")
    else:
        h = w["held_apart"]
        lines += [f"  {h} of the {n} rows were held apart. A word-count classifier (TF-IDF and logistic regression, numpy)",
                  f"  learned from the other {w['learned_from']} rows and their labels. "
                  + ("This model was tuned: its count is fair only if it" if r["tuned_model"] else "Sparrow used no labels."),
                  *(["  never saw the held-apart rows."] if r["tuned_model"] else []),
                  f"  Sparrow                  {w['sparrow_right']:>5} of {h} right",
                  f"  word-count classifier    {w['word_count_right']:>5} of {h} right"]
        if w["ahead"] == "level":
            lines.append("  The two are level on these rows.")
        elif w["ahead"] == "sparrow":
            lines += ["  Sparrow is ahead on these rows.", *chance_note(h, w["gap_is_clear"])]
        else:
            lines += ["  The word-count classifier is ahead on these rows.", *chance_note(h, w["gap_is_clear"])]
            lines.append("  If it stays ahead with more rows, a word-count classifier is the better tool for this job.")
    lines += ["", "How to write answers that score better, and what rewording does to this test:", f"  {ANSWERS_DOC}"]
    return "\n".join(lines)


def main(a) -> int:
    """The `eval` verb."""
    texts, labels, left_out = read_rows(a.file)
    options = read_options(a.option, a.options)
    for c in a.cutoff or ():
        if not 0 <= c <= 1:
            raise ValueError("--cutoff must be between 0 and 1")
    from .cli import _connect
    with _connect(a) as d:
        report = evaluate(texts, labels, options, question=a.question, model=d, cutoffs=a.cutoff, seed=a.seed,
                          row_numbers=left_out["row_numbers"])
    report = {"file": os.fspath(a.file), "rows_left_out": {k: left_out[k] for k in ("no_text", "no_label")}, **report}
    print(json.dumps(report, indent=1, ensure_ascii=False) if a.json else render(report, os.path.basename(os.fspath(a.file)), left_out))
    return 0
