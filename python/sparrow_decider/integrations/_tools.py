"""The three decision tools every framework wraps. Plain functions; the docstrings are the tool
descriptions a language model reads, so they say what the tools are bad at."""
from typing import Any

from ..client import connect


def _result(r: Any, answer: Any) -> dict:
    return {"answer": "unsure" if r.unsure else answer, "probability": round(r.probability, 4), "best_guess": answer}


def tool_functions(decider: Any = None) -> list:
    d = connect(decider)

    def sparrow_choose(text: str, question: str, options: dict[str, str]) -> dict:
        """Pick one option for a short text with a small, fast classifier.

        Use it for routing and labelling: which tool, category or intent fits. It returns the
        option name, or "unsure" with its best guess; decide yourself when it is unsure. It reads
        only the start of a long text, and does not reason or know facts. Never use it to approve
        a command, payment or deletion.

        Args:
            text: The text to classify.
            question: What to decide, for example "Which team should handle this?".
            options: At least two options, as option name -> short description.
        """
        r = d.choose(text, question, options)
        return _result(r, r.best)

    def sparrow_yes_no(text: str, question: str) -> dict:
        """Answer a simple yes/no question about a short text with a small, fast classifier.

        It is weak at this: it often answers "unsure", and a sure answer can be wrong. Prefer
        sparrow_choose with described options when you can. Never use it for facts, safety,
        or to approve a command, payment or deletion.

        Args:
            text: The text the question is about.
            question: A yes/no question about the text.
        """
        r = d.yes_no(text, question)
        return _result(r, "yes" if r.best else "no")

    def sparrow_score(text: str, question: str, levels: list[str]) -> dict:
        """Rate a short text on an ordered scale, such as urgency, with a small, fast classifier.

        Returns the likeliest level, or "unsure" with its best guess, and the average level as a
        number (0 is the first level).

        Args:
            text: The text to rate.
            question: What to rate, for example "How urgent is this?".
            levels: 2 to 10 short descriptions, lowest first.
        """
        r = d.score(text, question, levels)
        return {**_result(r, r.label), "score": r.best}

    return [sparrow_choose, sparrow_yes_no, sparrow_score]


def text_of(content: Any) -> tuple[str, bool]:
    """-> (text, does it also hold something a text model cannot read) for a message content."""
    if isinstance(content, str):
        return content, False
    texts, other = [], False
    for part in content or []:
        t = part if isinstance(part, str) else part.get("text") if isinstance(part, dict) else getattr(part, "text", None)
        if isinstance(t, str):
            texts.append(t)
        else:
            other = True
    return "\n".join(texts), other
