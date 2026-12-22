"""Reading message files, and the error that desk.py and app.py share.

They are here and not in desk.py because `python desk.py` runs that file as `__main__`: an app.py that imported it
would get a second copy of every class, and would not catch the errors of the first."""
from __future__ import annotations

import csv
import io
import json
import os

MESSAGE_COLUMNS = ("message", "text", "body", "description", "content")
MAX_CHARS, MAX_ROWS = 10_000, 20_000


class DeskError(Exception):
    """A problem the user can fix. The message says how."""


def read_messages(text, name="", column=None, labelled=False):
    """CSV, JSON, JSON lines or plain text (messages separated by an empty line) -> [{message, ref, team}]."""
    text = text.lstrip("\ufeff")
    stripped = text.strip()
    if not stripped:
        raise DeskError("There are no messages in it.")
    kind = os.path.splitext(name)[1].lower()
    if kind in (".json", ".jsonl") or (not kind and stripped[0] in "[{"):
        try:
            rows = json.loads(stripped)
            rows = rows.get("messages", [rows]) if isinstance(rows, dict) else rows
        except ValueError:
            try:
                rows = [json.loads(x) for x in stripped.splitlines() if x.strip()]
            except ValueError as e:
                raise DeskError(f"This is not valid JSON: {e}") from None
        if not isinstance(rows, list):
            raise DeskError('JSON must be a list of messages, or of objects with a "message" field.')
        rows = [{"message": r} if isinstance(r, str) else r for r in rows]
    elif kind in (".csv", ".tsv") or (not kind and looks_like_csv(stripped)):
        csv.field_size_limit(1 << 24)
        first = stripped.splitlines()[0]
        sep = "\t" if kind == ".tsv" or ("\t" in first and "," not in first) else ";" if first.count(";") > first.count(",") else ","
        try:
            rows = list(csv.DictReader(io.StringIO(text), delimiter=sep))
        except csv.Error:
            raise DeskError("This is not a readable CSV file. In a spreadsheet, save it as 'CSV UTF-8'.") from None
    else:
        rows = [{"message": p} for p in stripped.replace("\r\n", "\n").split("\n\n") if p.strip()]
    if not rows or not all(isinstance(r, dict) for r in rows):
        raise DeskError("No messages found. Each row needs a message.")
    if len(rows) > MAX_ROWS:
        raise DeskError(f"The file has {len(rows)} rows; the limit is {MAX_ROWS}. Split it.")
    names = {str(k).strip().lower(): k for k in rows[0] if k is not None}
    col = names.get(column.lower()) if column else next((names[c] for c in MESSAGE_COLUMNS if c in names), None)
    if col is None:
        raise DeskError(f"No {column or 'message'!r} column. Found: {', '.join(names) or 'none'}. "
                        "Name the column 'message', or use --column.")
    if labelled and "team" not in names:
        raise DeskError(f"No 'team' column with the right answers. Found: {', '.join(names)}.")
    out = []
    for r in rows:
        body = str(r.get(col) or "").strip()
        subject = str(r.get(names.get("subject"), "") or "").strip()
        team = str(r.get(names.get("team"), "") or "").strip()
        if body and (team or not labelled):
            out.append({"message": (f"{subject}\n{body}" if subject else body)[:MAX_CHARS],
                        "ref": str(r.get(names.get("id"), "") or "").strip(), "team": team})
    if not out:
        raise DeskError("Every row is empty" + (" or has no team." if labelled else "."))
    return out


def looks_like_csv(text):
    head = text.splitlines()[0].lower().replace("\t", ",").replace(";", ",")
    return "," in head and any(c.strip().strip('"') in MESSAGE_COLUMNS for c in head.split(","))
