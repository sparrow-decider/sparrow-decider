"""sparrow-decider eval: score a model on your own labelled rows, with nothing to write and nothing to install.

    sparrow-decider eval tickets.csv -o "billing=charges, refunds" -o "shipping=parcels, delivery"

The file needs a header row with the columns `text` and `label`; `--text-column` and `--label-column` name
columns that are called something else. The report always puts how many rows were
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
import re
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

def _column(names: Sequence[str], shown: Sequence[str], asked: str | None, usual: Sequence[str], flag: str, path: str) -> int | None:
    """The index of a column: the one asked for by name, else the first usual name that is there."""
    if asked is None:
        return next((names.index(c) for c in usual if c in names), None)
    key = asked.strip().lower()
    if key not in names:
        raise ValueError(f"{path} has no column called {asked!r} ({flag}). Its columns are: {', '.join(shown)[:300] or 'none'}.")
    return names.index(key)


def read_table(path: str | os.PathLike, needs: str = "the columns text and label") -> tuple[list[str], str, list[list[str]]]:
    """A CSV file -> (the note lines above the header row, the delimiter, the rows with the header row first).
    Rows with nothing in them are left out. Raises ValueError with what to fix, FileNotFoundError for no file."""
    path = os.fspath(path)
    if os.path.isdir(path):
        raise ValueError(f"{path} is a folder. Pass a CSV file with {needs}.")
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            raw = f.read()
    except FileNotFoundError:
        raise FileNotFoundError(f"there is no file at {path}. Pass a CSV file with a header row and {needs}.") from None
    except UnicodeDecodeError:
        raise ValueError(f"{path} is not UTF-8 text. In a spreadsheet, save it as 'CSV UTF-8'.") from None
    if not raw.strip():
        raise ValueError(f"{path} is empty. It needs a header row with {needs}, then one row for each message.")
    lines = raw.lstrip().splitlines(keepends=True)
    comments = 0
    while comments < len(lines) - 1 and lines[comments].lstrip().startswith("#"):     # notes above the header row
        comments += 1
    raw = "".join(lines[comments:])
    first = lines[comments]
    sep = "\t" if "\t" in first and "," not in first else ";" if first.count(";") > first.count(",") else ","
    csv.field_size_limit(1 << 24)
    try:
        rows = list(csv.reader(io.StringIO(raw), delimiter=sep))
    except csv.Error as e:
        raise ValueError(f"{path} is not a readable CSV file ({e}). In a spreadsheet, save it as 'CSV UTF-8'.") from None
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        raise ValueError(f"{path} holds only notes. It needs a header row with {needs}, then one row for each message.")
    return lines[:comments], sep, rows


def read_rows(path: str | os.PathLike, text_column: str | None = None, label_column: str | None = None) -> tuple[list[str], list[str], dict]:
    """A CSV file with a header row and the columns text and label -> (texts, labels, what was left out).

    `message` is read as `text` and `team` as `label`, so a file exported by the support desk example works.
    `text_column` and `label_column` name the two columns when they are called something else; upper and lower
    case are the same. Lines that start with # above the header row are skipped. Rows with no text or no label
    are left out and counted. Raises ValueError with what to fix, and FileNotFoundError when there is no such file."""
    path = os.fspath(path)
    notes, _, rows = read_table(path)
    comments = len(notes)
    shown = [c.strip() for c in rows[0]]
    names = [c.lower() for c in shown]
    t = _column(names, shown, text_column, TEXT_COLUMNS, "--text-column", path)
    lb = _column(names, shown, label_column, LABEL_COLUMNS, "--label-column", path)
    if t is None or lb is None:
        missing = [flag for i, flag in ((t, "--text-column NAME"), (lb, "--label-column NAME")) if i is None]
        raise ValueError(f"{path} needs a header row with the columns text and label. Its first row is: "
                         f"{', '.join(shown)[:200] or 'empty'}. If the columns have other names, say which: "
                         f"{' and '.join(missing)}.")
    if t == lb:
        raise ValueError(f"the text and the label cannot be the same column ({shown[t]!r})")
    texts, labels, where, no_text, no_label = [], [], [], 0, 0
    for n, r in enumerate(rows[1:], 2 + comments):           # the header is row 1, as a spreadsheet numbers them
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
                         f"the answers: {', '.join(hints)}{more}. The answers are: {', '.join(opts)}. Labels must match a name exactly. "
                         + NO_ANSWER_ROWS)
    return opts, source


# ---- rows that fit no answer --------------------------------------------------------------------------------

NO_ANSWER_ROWS = ("If a label means that no answer fits (out of scope, hand over to a person or an LLM), it cannot be scored as "
                  "a label: move those rows to a file of their own with a text column and pass --off-topic FILE.csv. The report "
                  "then counts how many of them come back sure at each cut-off.")
OFF_TOPIC_CUTOFFS = (0.95, 0.99)   # added to the cut-offs of the report for off-topic rows
TUNED_WARNING = ("Warning: tuning makes a model MORE sure on text unlike the rows it learned from. Each of those rows had an "
                 "answer, so the tuned model gives one to text that fits none. On one made-up set (60 rows, 5 answers, 20 "
                 "off-topic messages, 3 tunings) 18 to 20 of the 20 came back sure after tuning and 3 before; 4 to 8 were "
                 "still sure at a cut-off of 0.90. For a tuned model, unsure is not a reliable \"none of these\".")
TUNED_ADVICE = "Test it with off-topic rows of your own: add --off-topic FILE.csv, a CSV file with a text column."


def read_off_topic(path: str | os.PathLike, text_column: str | None = None) -> list[str]:
    """A CSV file of rows that fit no answer -> their texts. It needs a header row with a text (or message)
    column, or the one named by `text_column`; any other column is not read."""
    path = os.fspath(path)
    _, _, rows = read_table(path, "a text column")
    shown = [c.strip() for c in rows[0]]
    names = [c.lower() for c in shown]
    asked = [text_column.strip().lower()] if text_column else []
    t = next((names.index(c) for c in (*asked, *TEXT_COLUMNS) if c in names), None)
    if t is None:
        raise ValueError(f"the --off-topic file {path} needs a header row with a text column. Its first row is: "
                         f"{', '.join(shown)[:200] or 'empty'}.")
    texts = [r[t].strip() for r in rows[1:] if t < len(r) and r[t].strip()]
    if not texts:
        raise ValueError(f"the --off-topic file {path} has no row with a text.")
    return texts


def off_topic_counts(tops: Mapping[str, np.ndarray], cutoffs: Iterable[float]) -> list[dict]:
    """For each cut-off and each method: how many off-topic rows come back sure (top probability at or above it)."""
    return [{"cutoff": c, **{k: int((np.asarray(v) >= c).sum()) for k, v in tops.items()}}
            for c in sorted({round(float(c), 4) for c in cutoffs})]


def off_topic_sure(texts: Sequence[str], p: np.ndarray, names: Sequence[str], cutoff: float) -> list[dict]:
    """The off-topic rows the model answers as sure at `cutoff`, the surest first."""
    top = p.max(1)
    return [{"text": texts[i], "picked": names[int(p[i].argmax())], "probability": round(float(top[i]), 4)}
            for i in np.argsort(-top, kind="stable") if top[i] >= cutoff]


def render_off_topic(o: Mapping, columns: Mapping[str, str], default: float) -> list[str]:
    """The off-topic part of a report. `columns` maps a key of o["cutoffs"] to its heading."""
    n = o["rows"]
    keys = [k for k in columns if k in o["cutoffs"][0]]
    lines = ["", f"Off-topic rows: {n} from {os.path.basename(o.get('file') or '') or 'your rows'}, which should all come back unsure",
             "  How many come back sure (wrong, whatever the answer) at each cut-off:",
             "  cut-off        " + "".join(f"{columns[k]:>22}" for k in keys)]
    for c in o["cutoffs"]:
        mark = " (default)" if c["cutoff"] == round(default, 4) else ""
        lines.append(f"  {c['cutoff']:.2f}{mark:<10} " + "".join(f"{str(c[k]) + ' of ' + str(n):>22}" for k in keys))
    if o["sure"]:
        lines.append(f"  Sure at the default cut-off, {columns.get('after') or columns['sparrow']}, the surest first:")
    for row in o["sure"][:5]:
        lines.append(f"  {row['probability']:.2f}   picked {row['picked']}   \"{_short(row['text'], 60)}\"")
    if len(o["sure"]) > 5:
        lines.append(f"  5 are shown; --json has all {len(o['sure'])}.")
    if "lookup_examples" in keys or "lookup" in keys:
        lines.append(f"  The lookup columns are experimental, and the lookup's own cut-off is {o.get('lookup_cutoff', 0.9):.2f}.")
    lines += _para("The other tables in this report cannot see such rows. Pick a cut-off with this table beside them: a higher "
                   "one lets fewer off-topic rows through and answers fewer rows in all.")
    return lines


# ---- an answer that means "none of these" ----------------------------------------------------------------------

_CATCH_NAME = re.compile(r"(other|others|none|none of these|none of the above|escalate|escalation|unknown|fallback|misc|miscellaneous|"
                         r"anything else|everything else|something else|out of scope|catch all|no match|n/a|unsure|not sure)")
_CATCH_TEXT = re.compile(r"\b(none of (these|the above|them)|anything else|everything else|fits? (nothing|none)|out of scope|"
                         r"no other (answer|option|tool)|does not fit)\b", re.I)


def catch_all(options: Mapping[str, str]) -> list[str]:
    """The answers that read like "none of these": by name (other, escalate, unknown ...) or by description."""
    return [n for n, d in options.items()
            if _CATCH_NAME.fullmatch(re.sub(r"[\s_\-]+", " ", str(n)).strip().lower()) or _CATCH_TEXT.search(str(d or ""))]


def catch_all_note(names: Sequence[str]) -> list[str]:
    """What to say when an answer is a catch-all, as lines of a report."""
    if not names:
        return []
    which = ", ".join(f'"{n}"' for n in names[:3])
    text = (f"{which} {'reads' if len(names) == 1 else 'read'} like a \"none of these\" answer. No words describe \"everything else\", "
            "and these methods match words. When we tried a described catch-all answer on made-up requests it made results worse: "
            "it took rows away from the right answers and still missed rows that fitted nothing. Try it without that answer and "
            "use the cut-off: a row below the cut-off comes back unsure, and unsure is the nearest thing to a \"none of these\" that you get, and not a "
            "reliable one. sparrow-decider eval on your own rows shows which way is better, and with --off-topic FILE.csv it "
            "counts the off-topic rows that still come back sure.")
    return ["  " + x for x in textwrap.wrap(text, 104, break_long_words=False, break_on_hyphens=False)]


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


def _word_count(texts: Sequence[str], y: np.ndarray, held: np.ndarray, answers: int) -> tuple[np.ndarray, int]:
    """-> (right or wrong on each held-apart row, the bytes its weights and word list take in memory)."""
    train = np.where(~held)[0]
    model = WordCounts().fit([texts[i] for i in train], y[train], answers)
    size = int(model.w.nbytes + model.b.nbytes + model.idf.nbytes + sum(len(f.encode("utf-8")) for f in model.vocab))
    return model.predict([texts[i] for i in np.where(held)[0]]) == y[held], size


def word_count_scores(texts: Sequence[str], y: np.ndarray, held: np.ndarray, answers: int) -> np.ndarray:
    """Right or wrong on each held-apart row, for a word-count classifier that learned from the other rows."""
    return _word_count(texts, y, held, answers)[0]


# ---- the lookup arms (experimental) --------------------------------------------------------------------------

WITHIN = 2.0                       # an arm this many points or fewer behind the best counts as "within reach" of it
PICKING_CAVEAT = ("In the experiment behind this advice, picking the arm with the best held-apart score did not beat simply "
                  "tuning the default model on 13 of 14 small sets.")
ARM_NAMES = {
    "sparrow": "Sparrow",
    "word_count": "word-count classifier",
    "lookup": "lookup in the same model file, no training",
    "lookup_examples": "lookup in the same model file, labelled rows as examples, no training",
    "model2vec": "lookup in potion-base-8M (someone else's embeddings, through model2vec)",
    "model2vec_examples": "lookup in potion-base-8M (someone else's embeddings), labelled rows as examples",
}


def _lookup_right(lk: Any, x: np.ndarray, encoder: Any, opts: Mapping[str, str], y: np.ndarray,
                  learn: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """-> (the pick, its probability) for each row of x. With `learn`, those rows are each answer's examples."""
    ex = None if learn is None else [x[learn][y[learn] == k] for k in range(len(opts))]
    answers, temp = lk.answer_vectors(encoder, opts, example_vectors=ex)
    p = lk.probabilities(x, answers, temp)
    return p.argmax(1), p.max(1)


def comparison(arms: list[dict], rows: Mapping[str, np.ndarray], held_apart: int) -> dict:
    """Which arm had the most right answers on the held-apart rows, and the smallest one within WITHIN points of it."""
    top = max(a["right"] for a in arms)
    best = [a for a in arms if a["right"] == top]
    near = [a for a in arms if (top - a["right"]) * 100.0 <= WITHIN * held_apart + 1e-9 and a["bytes"] is not None]
    smallest = min(near, key=lambda a: (a["bytes"], a["experimental"], -a["right"])) if near else None
    first = min(best, key=lambda a: (a["experimental"], a["bytes"] is None, a["bytes"] or 0))
    clear = compare(rows[first["arm"]], rows["sparrow"])[1] if first["arm"] != "sparrow" else False
    return {"best": [a["arm"] for a in best], "best_right": top,
            "smallest_within_2_points": smallest["arm"] if smallest else None,
            "best_ahead_of_sparrow_is_clear": clear, "within_points": WITHIN, "caveat": PICKING_CAVEAT}


def evaluate(texts: Sequence[str], labels: Sequence[str], options: Mapping[str, str] | Iterable[str] | None = None, *,
             question: str | None = None, model: Any = None, cutoffs: Iterable[float] | None = None,
             seed: int = 0, row_numbers: Sequence[int] | None = None,
             learn_texts: Sequence[str] | None = None, learn_labels: Sequence[str] | None = None,
             off_topic: Sequence[str] | None = None) -> dict:
    """Score a model on labelled rows. `model` is a name, a .sparrow path, a server URL or a decider; the default
    is the included model. Returns the report that `sparrow-decider eval --json` prints. `row_numbers` name the
    rows in the confident mistakes; without them the rows are numbered from 1.

    A model made by `sparrow-decider tune` carries its question and answers, and they are used when none are given.

    Your own split: with `learn_texts` and `learn_labels`, the arms that use labels learn from those rows, every
    arm is scored on `texts`, and no row is held apart. Without them, one row in four is held apart from 40 rows
    on, and with fewer the report is reduced: see report["reduced"].

    `off_topic` is a list of texts that fit no answer. With it, report["off_topic"] counts how many of them come
    back sure at each cut-off; nothing else in the report changes."""
    if len(texts) != len(labels) or not len(texts):
        raise ValueError("evaluate needs one label for each text, and at least one row")
    own_split = learn_texts is not None
    if own_split and (learn_labels is None or len(learn_texts) != len(learn_labels) or not len(learn_texts)):
        raise ValueError("evaluate needs one label for each text to learn from, and at least one such row")
    if own_split and len(set(learn_labels)) < 2:
        raise ValueError("the rows to learn from hold one label only; a method cannot learn a choice from them")
    d = connect(model)
    try:
        tuned = getattr(d, "cfg", {}).get("tuned") or {}
        if not options and tuned.get("options"):
            options = tuned["options"]
            question = question or tuned.get("question")
        opts, source = settle_options(options, [*learn_labels, *labels] if own_split else labels)
        question = question or QUESTION
        names = list(opts)
        y = np.array([names.index(x) for x in labels])
        p = probabilities(d, texts, question, opts)
        p_off = probabilities(d, off_topic, question, opts) if off_topic else None
        from . import lookup as lk
        try:
            own, own_note = lk.Lookup.of(d), ""
        except ValueError:
            own = None
            own_note = ("the model is on a server, and the lookup reads a model file on this computer" if getattr(d, "url", None)
                        else f"{getattr(d, 'name', 'this model')} has no embedding table of the kind the lookup reads")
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
        "catch_all_answers": catch_all(opts),
        "confident_mistakes": {"probability": CONFIDENT, "count": len(wrong_sure),
                               "rows": [{"row": int(row_numbers[i]) if row_numbers else int(i) + 1, "text": texts[i], "label": labels[i], "picked": names[pick[i]],
                                         "probability": round(float(top[i]), 4)} for i in wrong_sure]},
    }
    # The lookup arms. Experimental; numpy only; nothing is fetched. `other` is someone else's table, and it is
    # there only when the user has installed model2vec and already has the table on this computer.
    other, other_note = lk.model2vec_table()
    vectors = {key: np.asarray(enc.encode(texts), np.float64) for key, enc in (("lookup", own), ("model2vec", other)) if enc is not None}
    encoders = {"lookup": own, "model2vec": other}
    if own is not None:
        l_pick, l_top = _lookup_right(lk, vectors["lookup"], own, opts, y)
        l_right = l_pick == y
        report["lookup"] = {"experimental": True, "table": own.name, "rows": len(texts), "right": int(l_right.sum()),
                            "sparrow_right": int(right.sum()), "cutoff": lk.CUTOFF,
                            "cutoffs": cutoff_table(l_top, l_right, [default, lk.CUTOFF, *(CUTOFFS if cutoffs is None else cutoffs)])}
    else:
        report["lookup"] = None
        report["lookup_note"] = own_note
    if other_note:
        report["model2vec_note"] = other_note
    report["reduced"] = None
    if own_split or len(texts) >= MIN_ROWS:
        if own_split:                                # the user's split: learn from every row of one file, score on every row of the other
            yl = np.array([names.index(x) for x in learn_labels])
            all_texts, all_y = [*learn_texts, *texts], np.concatenate([yl, y])
            held = np.arange(len(all_y)) >= len(yl)
            x_all = {key: np.vstack([np.asarray(encoders[key].encode(learn_texts), np.float64), x]) for key, x in vectors.items()}
            seen = set(learn_texts)
            split = {"split": "yours", "seed": None, "test_rows_also_in_learn": sum(1 for t in texts if t in seen),
                     "learn_rows_for_an_answer": {"fewest": int(np.bincount(yl, minlength=len(names)).min()),
                                                  "mean": round(len(yl) / len(names), 1)}}
        else:
            all_texts, all_y, held, x_all = texts, y, hold_out(y, seed), vectors
            split = {"split": "one row in four", "seed": seed}
        s_right = right if own_split else right[held]
        wc, wc_bytes = _word_count(all_texts, all_y, held, len(names))
        ahead, clear = compare(s_right, wc)
        report["word_count"] = {"held_apart": int(held.sum()), "learned_from": int((~held).sum()),
                                "sparrow_right": int(s_right.sum()), "word_count_right": int(wc.sum()),
                                "ahead": {"first": "sparrow", "second": "word-count classifier", "level": "level"}[ahead],
                                "gap_is_clear": clear, "seed": seed}
        learn, learned = np.where(~held)[0], int((~held).sum())
        size = own.bytes if own is not None else None
        rows = {"sparrow": s_right, "word_count": wc}
        arms = [{"arm": "sparrow", "labels_used": None if tuned else 0, "bytes": size, "experimental": False},
                {"arm": "word_count", "labels_used": learned, "bytes": wc_bytes, "experimental": False}]
        for key, x in x_all.items():
            enc = encoders[key]
            rows[key] = _lookup_right(lk, x[held], enc, opts, all_y)[0] == all_y[held]
            rows[key + "_examples"] = _lookup_right(lk, x, enc, opts, all_y, learn)[0][held] == all_y[held]
            extra = len(names) * x.shape[1] * 4                       # one vector for each answer, kept beside the table
            arms += [{"arm": key, "labels_used": None if tuned and key == "lookup" else 0, "bytes": enc.bytes, "experimental": True},
                     {"arm": key + "_examples", "labels_used": learned, "experimental": True,
                      "bytes": None if enc.bytes is None else enc.bytes + extra}]
        for a in arms:
            a.update(name=ARM_NAMES[a["arm"]], right=int(rows[a["arm"]].sum()))
        report["comparison"] = {"held_apart": int(held.sum()), "learned_from": learned, **split, "arms": arms,
                                **comparison(arms, rows, int(held.sum()))}
        if own is not None and off_topic:
            x_ex, y_ex = x_all["lookup"][learn], all_y[learn]
        if own_split:
            report["word_count"].update(split="yours", seed=None)
    else:
        report["word_count"] = None
        report["word_count_note"] = (f"{len(texts)} labelled rows are too few to hold some apart; the comparison with a "
                                     f"word-count classifier needs {MIN_ROWS}.")
        report["comparison"] = None
        # The reduced report. With no rows to hold apart, each row is scored by the lookup with the other rows as its
        # examples. The word-count classifier and the table of arms are left out, and the text says so.
        loo = None
        if own is not None and len(texts) >= 2:
            pl = lk.leave_one_out(own, opts, vectors["lookup"], y)
            loo_right = pl.argmax(1) == y
            loo = {"right": int(loo_right.sum()), "rows": len(texts), "ahead_of_sparrow_is_clear": compare(loo_right, right)[1],
                   "fewest_rows_for_an_answer": int(np.bincount(y, minlength=len(names)).min())}
        report["reduced"] = {
            "rows": len(texts), "full_report_from": MIN_ROWS,
            "left_out": ["the word-count classifier", "the table of all arms on held-apart rows", "the advice on which arm was best"],
            "why": (f"with one row in four held apart, {len(texts)} rows would leave {max(len(texts) // HOLD_OUT, 1)} to score on: "
                    "too few to tell two methods apart"),
            "lookup_examples_leave_one_out": loo}
        if own is not None and off_topic:                    # under 40 rows: every labelled row is an example
            x_ex, y_ex = vectors["lookup"], y
    if off_topic:
        tops = {"sparrow": p_off.max(1)}
        if own is not None:
            xo = np.asarray(own.encode(off_topic), np.float64)
            tops["lookup"] = _lookup_right(lk, xo, own, opts, y)[1]
            tops["lookup_examples"] = _lookup_right(lk, np.vstack([x_ex, xo]), own, opts, y_ex, np.arange(len(y_ex)))[1][len(y_ex):]
        cuts = [default, lk.CUTOFF, *(CUTOFFS if cutoffs is None else cutoffs), *OFF_TOPIC_CUTOFFS]
        report["off_topic"] = {"rows": len(off_topic), "cutoffs": off_topic_counts(tops, cuts), "lookup_cutoff": lk.CUTOFF,
                               "lookup_examples_from": int(len(y_ex)) if own is not None else None,
                               "sure": off_topic_sure(off_topic, p_off, names, default)}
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
        f"sparrow-decider eval: {(r.get('test_file') and os.path.basename(r['test_file'])) or file or 'your rows'}, scored on this machine, "
        "just now." + (" No network was used." if local else ""),
        "",
        f"  package   sparrow-decider {r['package']}",
        f"  model     {r['model']}" + (", a tuned model" if r["tuned_model"] else ""),
        f"  rows      {n} with a text and a label" + (f" ({', '.join(skipped)} left out)" if skipped else ""),
        *([f"  learn     {r['learn_rows']} rows of {os.path.basename(r['file'])}: the arms that use labels learn from these"]
          if r.get("learn_rows") else []),
        f"  question  \"{r['question']}\"",
        f"  answers   {len(names)}: " + _wrap(names),
    ]
    if r["tuned_model"]:
        lines.append("            A tuned model scores too well on the rows it learned from. Score it on other rows.")
        lines += [x for x in _para(TUNED_WARNING + ("" if r.get("off_topic") else " " + TUNED_ADVICE), "            ")]
    elif not r["descriptions"]:
        lines += ["            These are names only" + (", taken from the label column" if r["answers_from"] == "labels" else "") + ".",
                  "            The model matches words, so a short description of each answer usually helps:",
                  "            -o \"name=description\" or --options FILE."]
    lines += catch_all_note(r.get("catch_all_answers") or [])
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
        mine = (r.get("comparison") or {}).get("split") == "yours"
        if mine:
            learn_file = os.path.basename(r.get("file") or "") or "the rows to learn from"
            again = r["comparison"].get("test_rows_also_in_learn", 0)
            lines += [f"  Your own split: every arm is scored on these {h} rows, and no row was held apart.",
                      f"  A word-count classifier (TF-IDF and logistic regression, numpy) learned from the {w['learned_from']} rows of",
                      f"  {learn_file} and their labels. "
                      + ("This model was tuned: its count is fair only if it never saw these rows." if r["tuned_model"] else "Sparrow used no labels.")]
            if again:
                lines += [f"  {again} of the {h} test rows have a text that is also in {learn_file}: those rows flatter every arm",
                          "  that learned from it. Take them out of one of the two files for a fair count."]
        else:
            lines += [f"  {h} of the {n} rows were held apart. A word-count classifier (TF-IDF and logistic regression, numpy)",
                      f"  learned from the other {w['learned_from']} rows and their labels. "
                      + ("This model was tuned: its count is fair only if it" if r["tuned_model"] else "Sparrow used no labels."),
                      *(["  never saw the held-apart rows."] if r["tuned_model"] else [])]
        lines += [
                  f"  Sparrow                  {w['sparrow_right']:>5} of {h} right",
                  f"  word-count classifier    {w['word_count_right']:>5} of {h} right"]
        if w["ahead"] == "level":
            lines.append("  The two are level on these rows.")
        elif w["ahead"] == "sparrow":
            lines += ["  Sparrow is ahead on these rows.", *chance_note(h, w["gap_is_clear"])]
        else:
            lines += ["  The word-count classifier is ahead on these rows.", *chance_note(h, w["gap_is_clear"])]
            lines.append("  If it stays ahead with more rows, a word-count classifier is the better tool for this job.")
    lines += render_lookup(r) + render_reduced(r, file) + render_comparison(r)
    if r.get("off_topic"):
        o = r["off_topic"]
        lines += render_off_topic(o, {"sparrow": "Sparrow", "lookup": "lookup", "lookup_examples": f"lookup, {o['lookup_examples_from']} examples"},
                                  r["default_cutoff"])
    lines += ["", "How to write answers that score better, and what rewording does to this test:", f"  {ANSWERS_DOC}"]
    return "\n".join(lines)


def _size(n: int | None) -> str:
    if n is None:
        return "not known"
    return f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{max(n / 1e3, 0.1):.0f} kB" if n >= 1000 else f"{n} bytes"


def _labels(a: Mapping) -> str:
    return "not known" if a["labels_used"] is None else "none" if not a["labels_used"] else str(a["labels_used"])


def render_lookup(r: Mapping) -> list[str]:
    """The experimental lookup beside the model, on every row: neither uses a label there."""
    lk = r.get("lookup")
    lines = ["", "Beside a lookup in the same model file (experimental)"]
    if lk is None:
        return lines + [f"  Not run: {r.get('lookup_note', 'this report was made without it')}."] if "lookup" in r else []
    n = lk["rows"]
    own_cut = lk.get("cutoff", r["default_cutoff"])
    at = next((c for c in lk["cutoffs"] if c["cutoff"] == round(own_cut, 4)), None)
    low = next((c for c in lk["cutoffs"] if c["cutoff"] == round(r["default_cutoff"], 4)), None)
    what = (f"The lookup does not run the model. It picks the answer whose description is nearest to the text in the embedding "
            f"table inside {lk['table']}, and it does not read the question. Nothing is trained and nothing more is installed. "
            + ("This model was tuned, and tuning changes the table too: the lookup's count is fair only on rows the tuning never saw."
               if r["tuned_model"] else "Neither count below used a label."))
    lines += ["  " + x for x in textwrap.wrap(what, 104, break_long_words=False, break_on_hyphens=False)]
    lines += [f"  lookup                   {lk['right']:>5} of {n} right, always answering",
              f"  Sparrow                  {lk['sparrow_right']:>5} of {n} right, always answering"]
    if at:
        lines.append(f"  At {at['cutoff']:.2f}, the cut-off the lookup uses, it answers {at['answered']} of {n}: {at['right']} right, {at['wrong']} wrong.")
    if low and at and low["cutoff"] < at["cutoff"]:
        lines.append(f"  At {low['cutoff']:.2f}, the model's default cut-off, it would answer {low['answered']} of {n}: {low['right']} right, {low['wrong']} wrong.")
    lines += ["  Its probabilities follow another rule than the model's, so it has its own cut-off; --json lists",
              "  its counts at every cut-off under lookup."]
    return lines


def render_reduced(r: Mapping, file: str = "") -> list[str]:
    """What a report on fewer than 40 rows leaves out and why, and the one estimate that needs no rows held apart."""
    red = r.get("reduced")
    if not red:
        return []
    n, name = red["rows"], file or "FILE.csv"
    lines = ["", f"A reduced report: {n} labelled rows, and the full one needs {red['full_report_from']}"]
    lines += _para(f"Left out: {', '.join(red['left_out'][:-1])} and {red['left_out'][-1]}. Why: {red['why']}.")
    loo, lk = red.get("lookup_examples_leave_one_out"), r.get("lookup")
    if not loo:
        return lines + _para("Label more rows, or bring your own split: sparrow-decider eval EXAMPLES.csv --test TEST.csv.")
    lines += _para(f"In their place: each row was scored by the lookup with the other {n - 1} rows as examples (leave-one-out; "
                   "experimental; nothing is trained).")
    lines += [f"  lookup, your other rows as examples   {loo['right']:>5} of {n} right",
              f"  lookup, no labels                     {lk['right']:>5} of {n} right",
              f"  Sparrow, no labels                    {lk['sparrow_right']:>5} of {n} right"]
    lines += _para("This is an estimate. On public rows the leave-one-out count ran below the count on new rows with 2 examples "
                   "per answer, and above it from 10."
                   + ("" if loo["ahead_of_sparrow_is_clear"] else f" With {n} rows a gap of this size can be chance."))
    lines += _para(f"If the first line is ahead, your {n} labelled rows can be used as examples on new rows, with no training:")
    lines += [f"    sparrow-decider sort NEW.csv --examples {name} --out sorted.csv"]
    lines += _para("On two public tasks, with 2 to 5 labelled rows per answer that lookup was level with tuning the model (within "
                   f"1 point). sparrow-decider tune needs {red['full_report_from']} rows. Your own split works at any size: "
                   "sparrow-decider eval EXAMPLES.csv --test TEST.csv.")
    return lines


def _para(text: str, indent: str = "  ") -> list[str]:
    return textwrap.wrap(text, 104, initial_indent=indent, subsequent_indent=indent, break_long_words=False, break_on_hyphens=False)


def render_comparison(r: Mapping) -> list[str]:
    """Every arm on the held-apart rows, which was best, the smallest near it, and how far to trust that."""
    c = r.get("comparison")
    if not c:
        return []
    h, arms = c["held_apart"], {a["arm"]: a for a in c["arms"]}
    order = sorted(c["arms"], key=lambda a: -a["right"])
    width = max(len(a["name"]) for a in order)
    mine = c.get("split") == "yours"
    lines = ["", f"All arms on {'your' if mine else 'the'} {h} {'test' if mine else 'held-apart'} rows",
             f"  The arms that use labels took them from the {'' if mine else 'other '}{c['learned_from']} rows"
             + (f" of {os.path.basename(r.get('file') or '') or 'the other file'}. " if mine else ". ")
             + ("Sparrow here is your tuned model:" if r["tuned_model"] else "Tuning is not in this table."),
             *(["  its count, and the count of the lookup in its file, are fair only if its tuning never saw these rows."]
               if r["tuned_model"] else []),
             f"  {'arm':<{width}}    right      labels used   size"]
    for a in order:
        lines.append(f"  {a['name']:<{width}}  {a['right']:>5} of {h:<5} {_labels(a):<13} {_size(a['bytes'])}"
                     + ("   experimental" if a["experimental"] else ""))
    if r.get("model2vec_note"):
        lines += ["  " + x for x in textwrap.wrap(r["model2vec_note"], 104, break_long_words=False, break_on_hyphens=False)]
    best = [arms[k] for k in c["best"]]
    lines.append("")
    if len(best) == 1:
        lines.append(f"  Best on these rows: {best[0]['name']}, {c['best_right']} of {h}.")
    else:
        lines.append(f"  Best on these rows, level at {c['best_right']} of {h}:")
        lines += [f"    {a['name']}" for a in best]
    small = arms.get(c["smallest_within_2_points"])
    if small is not None:
        same = len(best) == 1 and small["arm"] == best[0]["arm"]
        head = f"  Smallest arm within {c['within_points']:g} points of the best: "
        tail = f"the same one, {_size(small['bytes'])}." if same else f"{small['name']}, {small['right']} of {h}, {_size(small['bytes'])}."
        lines += [head + tail] if len(head + tail) <= 106 else [head.rstrip(), "    " + tail]
    lines += ["  This is a prompt to look, not a guarantee. " + PICKING_CAVEAT.split(", picking")[0] + ", picking the arm with",
              "  the best held-apart score did not beat simply tuning the default model on 13 of 14 small sets."]
    if not c["best_ahead_of_sparrow_is_clear"] and c["best"] != ["sparrow"]:
        lines += chance_note(h, False)
    if not r["tuned_model"] and mine and c["learned_from"] < MIN_ROWS:
        lines += _para(f"A tuned model is not offered here: sparrow-decider tune needs at least {MIN_ROWS} labelled rows to tune "
                       f"on, and {os.path.basename(r.get('file') or '') or 'the first file'} has {c['learned_from']}.")
    elif not r["tuned_model"]:
        lines += [f"  To see a tuned model on the same {h} rows: sparrow-decider tune "
                  + (f"{os.path.basename(r.get('file') or '') or 'EXAMPLES.csv'} --test {os.path.basename(r.get('test_file') or '') or 'TEST.csv'} --out NAME"
                     if mine else "FILE.csv --out NAME" + (f" --seed {c['seed']}" if c["seed"] else ""))]
    if any(k.startswith("lookup") for k in c["best"]) or (small is not None and small["arm"].startswith("lookup")):
        lines += ['  To use the lookup: choose(text, question, answers, method="lookup"), or sparrow-decider sort FILE.csv',
                  "  --method lookup. It is experimental: see docs/limits.md in the repository.",
                  "  With labelled rows as examples: sparrow-decider sort FILE.csv --examples LABELLED.csv --out sorted.csv"]
    each = c["learned_from"] / max(len(r["answers"]), 1)
    lines += _para(f"Examples or tuning? The arms above learned from about {each:.0f} labelled rows for each answer. On two public tasks, "
                   "with 2 to 5 rows per answer the lookup with examples was level with tuning the model (within 1 point); from 10 "
                   "rows per answer tuning was ahead, by 1.5 points at 10 and by 2.5 to 3.5 at 25.")
    return lines


def main(a) -> int:
    """The `eval` verb."""
    columns = getattr(a, "text_column", None), getattr(a, "label_column", None)
    texts, labels, left_out = read_rows(a.file, *columns)
    test, learn = getattr(a, "test", None), {}
    if test:                                               # your own split: FILE.csv is learned from, --test is scored
        if os.path.exists(test) and os.path.exists(a.file) and os.path.samefile(test, a.file):
            raise ValueError(f"--test is the file to learn from ({a.file}). Scoring on the rows a method learned from says nothing: "
                             "give two files, or leave --test out and eval holds one row in four apart")
        learn = {"learn_texts": texts, "learn_labels": labels}
        learn_left_out = left_out
        texts, labels, left_out = read_rows(test, *columns)
    options = read_options(a.option, a.options)
    off = getattr(a, "off_topic", None)
    if off:
        learn["off_topic"] = read_off_topic(off, columns[0])
    for c in a.cutoff or ():
        if not 0 <= c <= 1:
            raise ValueError("--cutoff must be between 0 and 1")
    from .cli import _connect
    with _connect(a) as d:
        report = evaluate(texts, labels, options, question=a.question, model=d, cutoffs=a.cutoff, seed=a.seed,
                          row_numbers=left_out["row_numbers"], **learn)
    head = {"file": os.fspath(a.file), "rows_left_out": {k: left_out[k] for k in ("no_text", "no_label")}}
    if test:
        head.update(test_file=os.fspath(test), learn_rows=len(learn["learn_texts"]),
                    learn_rows_left_out={k: learn_left_out[k] for k in ("no_text", "no_label")})
    report = {**head, **report}
    if off:
        report["off_topic"]["file"] = os.fspath(off)
    print(json.dumps(report, indent=1, ensure_ascii=False) if a.json else render(report, os.path.basename(os.fspath(a.file)), left_out))
    return 0
