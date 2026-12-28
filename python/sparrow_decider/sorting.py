"""sparrow-decider sort: an unlabelled CSV file in, the same file out with an answer for each row.

    sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv

Three columns are added: `answer` (the top answer), `probability` (of that answer) and `unsure` (yes when the
probability is below the cut-off, so that a person looks at the row). Every other column and the order of the
rows are kept. A model saved by `sparrow-decider tune` carries its question and answers, so `--model NAME`
needs no answers.

    sparrow-decider sort inbox.csv --examples labelled.csv --out sorted.csv

EXPERIMENTAL: `--examples` takes a CSV file with the columns text and label and uses its rows as examples of each
answer, with no training step (sparrow_decider.lookup). The model is not run, and the cut-off is 0.90.

    from sparrow_decider.sorting import sort_file
    summary = sort_file("inbox.csv", "sorted.csv", {"billing": "charges, refunds", "shipping": "parcels, delivery"})
"""
from __future__ import annotations

import csv
import json
import os
import sys
import textwrap
from typing import Any, Mapping, Sequence

from . import __version__, connect
from . import evaluate as ev
from .results import default_min_probability

ADDED = ("answer", "probability", "unsure")


def _answers(options: Mapping[str, str] | Sequence[str] | None, tuned: Mapping,
             examples: Mapping[str, Sequence[str]] | None = None) -> tuple[dict[str, str], str]:
    if options:
        opts = {str(k): str(v or "") for k, v in options.items()} if isinstance(options, Mapping) else {str(k): "" for k in options}
        source = "given"
    elif examples:
        opts, source = {str(k): "" for k in examples}, "the examples"
    elif tuned.get("options"):
        opts, source = {str(k): str(v or "") for k, v in dict(tuned["options"]).items()}, "the tuned model"
    else:
        raise ValueError('sort needs the answers to choose from: -o "name=description" once for each answer, or --options FILE. '
                         "A model saved by sparrow-decider tune carries its own (--model NAME), and with --examples LABELLED.csv "
                         "the answers are the labels of that file")
    if not 2 <= len(opts) <= 255:
        raise ValueError(f"a choice needs 2 to 255 answers; there {'is' if len(opts) == 1 else 'are'} {len(opts)}"
                         + (": the label column of the examples holds one value only" if source == "the examples" else ""))
    return opts, source


def _line_ends(path: str) -> tuple[bool, str]:
    """-> (whether the file starts with a byte-order mark, its line ending), so that the sorted file is written the same way."""
    with open(path, "rb") as f:
        head = f.read(1 << 16)
    return head.startswith(b"\xef\xbb\xbf"), "\r\n" if b"\r\n" in head else "\n"


def sort_file(path: str | os.PathLike, out: str | os.PathLike, options: Mapping[str, str] | Sequence[str] | None = None, *,
              question: str | None = None, model: Any = None, cutoff: float | str | None = None, text_column: str | None = None,
              overwrite: bool = False, method: str | None = None,
              examples: Mapping[str, Sequence[str]] | None = None, progress: Any = None) -> dict:
    """Write `out`: the rows of `path` with the columns answer, probability and unsure added. Returns the summary
    that `sparrow-decider sort --json` prints. `out` "-" writes to standard output.

    `model` is a name, a .sparrow path, a server URL or a decider; the default is the included model. A model made
    by `sparrow-decider tune` supplies its question and answers when none are given. `cutoff` defaults to the
    default cut-off for the number of answers. `progress(done, rows)` is called every 5,000 rows.

    EXPERIMENTAL: `examples={answer: [texts]}` uses labelled texts as examples with no training step, through
    `method="lookup"` (see sparrow_decider.lookup); giving examples selects that method, and with no `options` the
    answers are the keys of `examples`. The lookup's cut-off is 0.90 when none is given; `cutoff="from-examples"`
    sets one from the examples by leaving each one out, and falls back to 0.90 when there are fewer than 10 for an
    answer. Raises ValueError with what to fix; nothing is written then."""
    path, out = os.fspath(path), os.fspath(out)
    from_examples = isinstance(cutoff, str) and cutoff.strip().lower().replace("_", "-") == "from-examples"
    if cutoff is not None and not from_examples and (isinstance(cutoff, (bool, str)) or not 0 <= cutoff <= 1):        # NaN fails too
        raise ValueError("--cutoff must be between 0 and 1" + (", or the words from-examples" if isinstance(cutoff, str) else ""))
    if examples is not None and method is None:
        method = "lookup"
    if examples is not None and method != "lookup":
        raise ValueError("--examples is read by --method lookup only. To teach the model itself from labelled rows, use "
                         "sparrow-decider tune and pass the result to --model")
    if from_examples and examples is None:
        raise ValueError("--cutoff from-examples sets the cut-off from labelled rows: give them with --examples LABELLED.csv")
    notes, sep, rows = ev.read_table(path, "a column called text")
    shown = [c.strip() for c in rows[0]]
    names = [c.lower() for c in shown]
    t = ev._column(names, shown, text_column, ev.TEXT_COLUMNS, "--text-column", path)
    if t is None:
        raise ValueError(f"{path} needs a header row with a column called text. Its first row is: "
                         f"{', '.join(shown)[:200] or 'empty'}. If the text is in another column, say which: --text-column NAME.")
    if out != "-":
        if os.path.exists(out) and os.path.exists(path) and os.path.samefile(out, path):
            raise ValueError(f"--out is the file being read ({path}). Give the sorted file another name.")
        if os.path.isdir(out):
            raise ValueError(f"--out {out} is a folder. Give the sorted file a name, such as {os.path.join(out, 'sorted.csv')}")
        if os.path.exists(out) and not overwrite:
            raise ValueError(f"{out} is already there. Pass --overwrite to replace it, or choose another --out.")
    bom, line_end = _line_ends(path)
    d = connect(model)
    try:
        tuned = getattr(d, "cfg", {}).get("tuned") or {}
        opts, source = _answers(options, tuned if isinstance(tuned, Mapping) else {}, examples)
        question = question or (tuned.get("question") if source == "the tuned model" else None) or ev.QUESTION
        default = default_min_probability(len(opts))
        found = None
        if method == "lookup":
            from . import lookup as lk
            if examples is not None:
                examples = lk.check_examples(examples, list(opts))       # a wrong label is refused before anything is said or done
            default = lk.CUTOFF
            if from_examples:
                found = lk.cutoff_from_examples(lk.Lookup.of(d), opts, examples)
        bar = found["cutoff"] if found else default if cutoff is None else float(cutoff)
        extra = {"method": method, **({"examples": examples} if examples is not None else {})} if method else {}
        picked: list[tuple[str, str, str]] = []
        count = {n: [0, 0] for n in opts}                      # answer -> [answered, unsure]
        no_text = 0
        for i, r in enumerate(rows[1:], 1):
            text = r[t].strip() if t < len(r) else ""
            if not text:
                no_text += 1
                picked.append(("", "", "yes"))
            else:
                c = d.choose(text, question, opts, min_probability=bar, **extra)
                count[c.best][int(c.unsure)] += 1
                picked.append((c.best, f"{c.probability:.4f}", "yes" if c.unsure else "no"))
            if progress and i % 5000 == 0 and i < len(rows) - 1:
                progress(i, len(rows) - 1)
    finally:
        if d is not model:
            d.close()
    clash = [c for c in ADDED if c in names]
    added = [f"sparrow_{c}" for c in ADDED] if clash else list(ADDED)
    header = len(rows[0])
    width = max(len(r) for r in rows)              # a row with more cells than the header keeps them, under columns with no name
    wide = [i for i, r in enumerate(rows[1:], 2 + len(notes)) if len(r) > header]

    def write(f) -> None:
        f.write("".join(notes))
        w = csv.writer(f, delimiter=sep, lineterminator=line_end)
        w.writerow([*rows[0], *[""] * (width - header), *added])
        for r, extra_cells in zip(rows[1:], picked):
            w.writerow([*r, *[""] * (width - len(r)), *extra_cells])

    if out == "-":
        write(sys.stdout)
    else:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        part = f"{out}.{os.getpid()}.part"
        try:
            with open(part, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
                write(f)
            os.replace(part, out)
        finally:
            if os.path.exists(part):
                os.remove(part)
    answered = sum(a for a, _ in count.values())
    unsure = sum(u for _, u in count.values())
    each = {n: len(examples.get(n, [])) for n in opts} if examples is not None else None
    return {
        "package": __version__, "file": path, "out": out, "model": getattr(d, "name", None) or getattr(d, "url", ""),
        "tuned_model": bool(tuned), "method": method or "model", "experimental": bool(method),
        "question": question, "answers": opts, "answers_from": source, "descriptions": sum(1 for v in opts.values() if v),
        "cutoff": bar, "cutoff_is_default": cutoff is None,
        "cutoff_set_from": ("examples" if found and found["set_from"] == "examples" else "the lookup's fixed cut-off" if found
                            else "default" if cutoff is None else "given"),
        "cutoff_from_examples": found,
        "examples": None if each is None else {"rows": sum(each.values()), "by_answer": each},
        "rows": len(rows) - 1, "answered": answered, "unsure": unsure,
        "no_text": no_text, "left_for_a_person": unsure + no_text, "columns_added": added,
        "columns_renamed_because": clash,
        "rows_wider_than_header": {"count": len(wide), "first_rows": wide[:5]},
        "catch_all_answers": ev.catch_all(opts),
        "by_answer": [{"answer": n, "answered": a, "unsure": u} for n, (a, u) in count.items()],
    }


def _para(text: str, indent: str = "  ") -> list[str]:
    return textwrap.wrap(text, 104, initial_indent=indent, subsequent_indent=indent, break_long_words=False, break_on_hyphens=False)


def _cutoff_lines(r: Mapping) -> list[str]:
    names, found = list(r["answers"]), r.get("cutoff_from_examples")
    if not r["experimental"]:
        return [f"  cut-off   {r['cutoff']:.2f}" + (f", the default for {len(names)} answers; set your own with --cutoff" if r["cutoff_is_default"] else "")]
    from . import lookup as lk
    pad = "            "
    if found and found["set_from"] == "examples":
        return [f"  cut-off   {r['cutoff']:.4f}, set from your {found['examples']} example rows by leaving each one out",
                *_para(f"How it was set: each example row was scored with itself taken out, and this is the lowest cut-off at which "
                       f"those rows were right at least {found['target']:.0%} of the time. On the examples, {found['at_or_above']} of "
                       f"{found['examples']} rows were at or above it and {found['right']} of those were right. "
                       + lk.CUTOFF_FROM_EXAMPLES, pad),
                *(_para(f"Warning: {r['cutoff']:.2f} is below {lk.CUTOFF:.2f}. " + lk.CUTOFF_LOW + " " + lk.CUTOFF_FROM_EXAMPLES_LOW, pad)
                  if r["cutoff"] < lk.CUTOFF - 1e-9 else [])]
    lines = [f"  cut-off   {r['cutoff']:.2f}" + (", the lookup's fixed cut-off (not the model's default); set your own with --cutoff"
                                                if r["cutoff_is_default"] or found else "")]
    if found:
        lines += _para(f"--cutoff from-examples was not used: {found['reason']}. The fixed {lk.CUTOFF:.2f} was used in its place.", pad)
    lines += _para(lk.CUTOFF_MEASURED, pad)
    if r["cutoff"] < lk.CUTOFF - 1e-9:
        lines += _para(f"Warning: {r['cutoff']:.2f} is below {lk.CUTOFF:.2f}. " + lk.CUTOFF_LOW, pad)
    return lines


def render(r: Mapping) -> str:
    """The summary as plain text."""
    names, n = list(r["answers"]), r["rows"]
    local = not str(r["model"]).startswith(("http://", "https://"))
    where = "the terminal" if r["out"] == "-" else r["out"]
    ex = r.get("examples")
    lines = [
        f"sparrow-decider sort: {os.path.basename(r['file'])} -> {where}, on this machine, just now." + (" No network was used." if local else ""),
        "",
        f"  package   sparrow-decider {r['package']}",
        f"  model     {r['model']}" + (", a tuned model" if r["tuned_model"] else "")
        + (", used as a lookup table only (experimental: the model is not run)" if r["experimental"] else ""),
        f"  question  \"{r['question']}\"" + (" (not read by the lookup)" if r["experimental"] else ""),
        f"  answers   {len(names)}: " + ev._wrap(names) + (", from the tuned model" if r["answers_from"] == "the tuned model" else
                                                       ", the labels of the examples" if r["answers_from"] == "the examples" else ""),
        *([f"  examples  {ex['rows']} labelled rows, {_span(ex['by_answer'].values())} for each answer; "
           "nothing was trained"] if ex else []),
        *_cutoff_lines(r),
        "",
        f"  rows                  {n:>6}" + ("   the file has a header row and no rows below it: there was nothing to sort" if not n else ""),
        f"  answered              {r['answered']:>6}   at or above the cut-off: unsure = no",
        f"  left for a person     {r['left_for_a_person']:>6}   unsure = yes"
        + (f" ({r['unsure']} below the cut-off, {r['no_text']} with no text)" if r["no_text"] else ""),
        "",
        "By answer",
    ]
    width = min(max(len(x) for x in names), 28)
    lines += [f"  {ev._short(b['answer'], 28):<{width}}   {b['answered']:>6} answered   {b['unsure']:>6} unsure" for b in r["by_answer"]]
    lines += ["", f"Columns added: {', '.join(r['columns_added'])}."
              + (f" The file already had a column called {r['columns_renamed_because'][0]}, so the new ones start with sparrow_."
                 if r["columns_renamed_because"] else ""),
              "  answer is the top answer even when unsure is yes: then it is a guess for a person to check.",
              "  An answered row can still be wrong. A cut-off reduces confident mistakes and does not remove them:",
              "  sparrow-decider eval on labelled rows shows how many to expect at each cut-off."]
    wide = r.get("rows_wider_than_header") or {}
    if wide.get("count"):
        k = wide["count"]
        lines += _para(f"{k} {'row has' if k == 1 else 'rows have'} more cells than the header row (the first: row {wide['first_rows'][0]}). "
                       "The extra cells are kept, under columns with no name, so that the new columns line up in every row. "
                       "Such a row often means a comma inside a text that was not put in quotes: check it.")
    if not r["tuned_model"] and not r["descriptions"] and not r["experimental"]:
        lines.append('  These answers are names only. The model matches words, so a short description of each usually helps: -o "name=description".')
    if ex:
        each = ex["rows"] / max(len(names), 1)
        if not r["descriptions"]:
            lines += _para("These answers are names only, taken from the label column of the examples. A short description of each "
                           'usually helps as well: --options FILE or -o "name=description".')
        lines += [""] + _para(
            "Examples or tuning? " + (
                f"You gave about {each:.0f} example rows for each answer. On two public tasks, from 10 rows per answer tuning the "
                "model was ahead of this lookup, by 1.5 points at 10 and by 2.5 to 3.5 at 25. Try: sparrow-decider tune "
                "LABELLED.csv --out NAME, then sparrow-decider sort FILE.csv --model NAME --out sorted.csv."
                if each >= 10 else
                f"You gave about {each:.0f} example rows for each answer. On two public tasks, with 2 to 5 rows per answer this "
                "lookup was level with tuning the model (within 1 point) and needs no training step; from 10 rows per answer "
                "tuning was ahead. Those are two tasks from one public set, not your rows: sparrow-decider eval LABELLED.csv "
                "scores both ways on yours."))
    if r.get("catch_all_answers"):
        lines += [""] + ev.catch_all_note(r["catch_all_answers"])
    return "\n".join(lines)


def read_examples(path: str | os.PathLike) -> dict[str, list[str]]:
    """A CSV file with the columns text and label -> {label: [texts]}, for --method lookup."""
    try:
        texts, labels, _ = ev.read_rows(path)
    except ValueError as e:                                # read_rows names flags of eval and tune, which sort does not have
        said, hint = str(e), "If the columns have other names, say which:"
        if hint not in said:
            raise
        raise ValueError(said.split(hint)[0] + "sort has no flag to name the columns of the examples file: rename them to "
                         "text and label in its header row.") from None
    out: dict[str, list[str]] = {}
    for text, label in zip(texts, labels):
        out.setdefault(label, []).append(text)
    return out


def main(a) -> int:
    """The `sort` verb."""
    from .cli import _connect
    options = ev.read_options(a.option, a.options)
    examples = read_examples(a.examples) if a.examples else None
    method = a.method or ("lookup" if examples is not None else None)
    if a.url and method:
        raise ValueError(("--examples is" if examples is not None else "--method lookup is") + " read with a model file on this "
                         "computer; it cannot take --url")
    cutoff = a.cutoff
    if isinstance(cutoff, str):
        try:
            cutoff = float(cutoff)
        except ValueError:
            pass                                           # the words from-examples, or something sort_file refuses

    def progress(done: int, rows: int) -> None:
        print(f"sort: {done} of {rows} rows done", file=sys.stderr, flush=True)

    with _connect(a) as d:
        report = sort_file(a.file, a.out, options, question=a.question, model=d, cutoff=cutoff,
                           text_column=getattr(a, "text_column", None), overwrite=a.overwrite, method=method, examples=examples,
                           progress=progress)
    text = json.dumps(report, indent=1, ensure_ascii=False) if a.json else render(report)
    print(text, file=sys.stderr if a.out == "-" else sys.stdout)
    return 0


def _span(counts) -> str:
    low, high = min(counts), max(counts)
    return str(low) if low == high else f"{low} to {high}"
