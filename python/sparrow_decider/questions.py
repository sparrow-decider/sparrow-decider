"""The question format: checks and defaults shared by the local models, the client and the server."""
from __future__ import annotations

import json
from typing import Any, Iterable, Mapping

HEADERS = {
    "noul": "Decide whether the statement is true of the state.",
    "choice": "Select exactly one option.",
    "score": "Rate the state against the ordered levels below (lowest first).",
}
NOUL_DEFAULT = {
    "false": "the statement does not hold for this state",
    "true": "the statement holds for this state",
}


def content(c: Any) -> str:
    if c is None:
        return ""
    if isinstance(c, str):
        return c.strip()
    try:
        return json.dumps(c, indent=2, ensure_ascii=False)
    except (TypeError, RecursionError) as e:  # a set, an object, a tuple as a key: the same refusal as the client gives
        raise ValueError(f"cannot be written as JSON: {e}. Use text, numbers, true/false, None, lists and dicts") from None


def kind_of(q: Mapping[str, Any]) -> str:
    """The question type; when `type` is missing it is read from the criteria, as the server does."""
    if q.get("type") is not None:
        return q["type"]
    crit = q.get("criteria")
    if crit is None or (isinstance(crit, dict) and set(crit) <= {"false", "true"}):
        return "noul"
    if isinstance(crit, dict):
        return "choice"
    if isinstance(crit, list):
        return "score"
    raise ValueError("cannot tell the question's type from its criteria; give type")


def options(q: Mapping[str, Any]) -> tuple[str, list[tuple[str, str]]]:
    """-> (type, [(option name, description)]). Raises ValueError for a question no model can answer."""
    kind = kind_of(q)
    crit = q.get("criteria")
    if kind == "noul":
        if crit is not None and (not isinstance(crit, dict) or not set(crit) <= {"false", "true"}):
            raise ValueError("a noul (yes/no) question takes criteria with the keys 'false' and 'true' only, or none")
        c = {**NOUL_DEFAULT, **(crit or {})}
        return kind, [("false", content(c["false"])), ("true", content(c["true"]))]
    if kind == "choice":
        if not isinstance(crit, dict) or not 2 <= len(crit) <= 255:
            raise ValueError("a choice question needs criteria: {name: description}, at least 2 (at most 255)")
        opts = [(str(k), content(v)) for k, v in crit.items()]
        if any(not n.strip() for n, _ in opts):
            raise ValueError("an option has an empty name; give each option a name")
        if len({n for n, _ in opts}) != len(opts):  # 1 and "1": one name on the wire, so one name here too
            raise ValueError("two options have the same name once written as text; give each option its own name")
        return kind, opts
    if kind == "score":
        if not isinstance(crit, list) or not 2 <= len(crit) <= 10:
            raise ValueError("a score question needs criteria: a list of 2-10 levels, lowest first")
        return kind, [(str(i), content(v)) for i, v in enumerate(crit)]
    raise ValueError(f"unknown question type {kind!r}; use noul (yes/no), choice or score")


def check_questions(questions: Any) -> None:
    """Refuse a malformed request before any model or network work. Raises ValueError."""
    if not isinstance(questions, Mapping) or not questions:
        raise ValueError("questions must be a non-empty dict: {name: {type, instructions, criteria}}")
    for name, q in questions.items():
        if not isinstance(name, str):
            raise ValueError(f"question names must be strings, got {name!r}")
        if not isinstance(q, Mapping):
            raise ValueError(f"question {name!r} must be a dict: {{type, instructions, criteria}}")
        if not content(q.get("instructions")):
            raise ValueError(f"question {name!r} needs instructions: the question to answer")
        try:
            options(q)
        except ValueError as e:
            raise ValueError(f"question {name!r}: {e}") from None


def as_sent(questions: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The questions as plain dicts whose option names are text, so that a model in this process and a server
    read the same request. JSON would turn the names True, False and None into "true", "false" and "null";
    here they are "True", "False" and "None", as str() gives them. Call check_questions first."""
    out = {}
    for name, q in questions.items():
        q = dict(q)
        crit = q.get("criteria")
        if isinstance(crit, dict) and not all(type(k) is str for k in crit):
            q["criteria"] = {str(k): v for k, v in crit.items()}
        out[name] = q
    return out


def check_state(state: Any) -> None:
    if not isinstance(state, (str, dict, list)):
        raise ValueError(f"state must be text, a dict or a list, not {type(state).__name__}")


# ---- builders for the friendly calls ---------------------------------------------------------

def yes_no_question(question: str, yes: str | None = None, no: str | None = None) -> dict[str, Any]:
    q: dict[str, Any] = {"type": "noul", "instructions": question}
    crit = {k: v for k, v in (("false", no), ("true", yes)) if v is not None}
    return {**q, "criteria": crit} if crit else q


def choice_question(question: str, opts: Mapping[str, str] | Iterable[str]) -> dict[str, Any]:
    if opts is None or isinstance(opts, (str, bytes)):
        raise ValueError("options must be a list of names or a dict {name: description}, not "
                         + ("None" if opts is None else "one string"))
    if not isinstance(opts, Mapping):
        names = [str(o) for o in opts]
        if len(set(names)) != len(names):
            raise ValueError("options must not repeat")
        opts = {n: "" for n in names}
    return {"type": "choice", "instructions": question, "criteria": dict(opts)}


def score_question(question: str, levels: Iterable[str]) -> dict[str, Any]:
    if levels is None or isinstance(levels, (str, bytes, Mapping)):
        raise ValueError("levels must be a list of 2-10 descriptions, lowest first")
    return {"type": "score", "instructions": question, "criteria": list(levels)}
