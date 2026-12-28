"""Typed answers. A decision has a value, a probability and an explicit "unsure" state.

`value` is None when the model is unsure, so a caller cannot act on a weak guess by accident.
`best` always holds the top answer. `or_else(fallback)` is the short way to handle both.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, TypedDict, Union

from .questions import options

MIN_MARGIN = 0.4


def default_min_probability(n: int) -> float:
    """The probability the winner of `n` options needs before an answer counts as sure.

    40% of the way from chance (1/n) to certainty: 0.70 for yes/no or two options, 0.60 for three,
    0.55 for four, towards 0.40 for many. JUDGEMENT, not fitted; bench/unsure.py measures what it
    does on RobotBench and MASSIVE (bench/results/unsure-*.json).
    """
    return round(1 / n + MIN_MARGIN * (1 - 1 / n), 4)


class NoulAnswer(TypedDict):
    type: str
    noul: float


class ChoiceAnswer(TypedDict):
    type: str
    choice: str
    probabilities: dict[str, float]
    confidence: float


class ScoreAnswer(TypedDict):
    type: str
    score: float
    legend: dict[str, str]
    probabilities: dict[str, float]
    confidence: float


class _Decision:
    unsure: bool
    value: Any
    probability: float
    min_probability: Union[float, None]

    def __str__(self) -> str:
        """What print() shows. For an unsure result it adds why `value` is None and what to use instead."""
        if not self.unsure:
            return repr(self)
        cut = "the cut-off" if self.min_probability is None else f"the cut-off {self.min_probability:g}"
        return (f"{self!r}\n  unsure: the top answer's probability {self.probability:g} is below {cut}, so value is None. "
                "Use .best for the top answer, .or_else(x) for a fallback, or pass min_probability=0 to always get an answer.")

    def or_else(self, fallback: Any) -> Any:
        """The value, or the fallback when unsure. A callable fallback is called with this result."""
        if not self.unsure:
            return self.value
        return fallback(self) if callable(fallback) else fallback


_CUT = dict(default=None, compare=False, repr=False)   # the cut-off that was applied; not part of the answer itself


@dataclass(frozen=True)
class YesNo(_Decision):
    """The answer to a yes/no question. `value` is None when the model is unsure: when `probability` is below
    the cut-off (0.70 unless you pass `min_probability`). `best` always holds the likelier answer."""
    value: Union[bool, None]  #: True, False, or None when unsure
    probability: float        #: probability of `best`, 0.5-1
    p_yes: float              #: probability of yes, 0-1
    best: bool                #: the likelier answer, sure or not
    unsure: bool
    min_probability: Union[float, None] = field(**_CUT)   #: the cut-off that was applied

    def __bool__(self) -> bool:
        raise TypeError("a YesNo can be yes, no or unsure: test .value, or use .or_else(False)")


@dataclass(frozen=True)
class Choice(_Decision):
    """One of your options. `value` is None when the model is unsure: when `probability` is below the cut-off.
    There is a default cut-off even when you pass none: 0.70 for two options, 0.60 for three, 0.55 for four,
    towards 0.40 for many. `best` always holds the top option, and `or_else(x)` gives `value`, or `x` when unsure."""
    value: Union[str, None]   #: the chosen option, or None when unsure
    probability: float        #: probability of `best`
    best: str                 #: the likeliest option, sure or not
    unsure: bool
    probabilities: dict[str, float] = field(default_factory=dict)
    min_probability: Union[float, None] = field(**_CUT)   #: the cut-off that was applied


@dataclass(frozen=True)
class Score(_Decision):
    """A rating on your levels. `value` is None when the model is unsure: when the likeliest level is below the
    cut-off (the default is the same as for a choice). `best` always holds the expected level."""
    value: Union[float, None]  #: expected level (0 = lowest), or None when unsure
    probability: float         #: probability of the likeliest single level
    best: float                #: expected level, sure or not
    level: int                 #: index of the likeliest level
    label: str                 #: its description
    unsure: bool
    probabilities: list[float] = field(default_factory=list)
    min_probability: Union[float, None] = field(**_CUT)   #: the cut-off that was applied


Decision = Union[YesNo, Choice, Score]


def decide(answer: Mapping[str, Any], min_probability: float | None = None) -> Decision:
    """Turn one wire-format answer into a typed decision. It is unsure when the winning answer has
    less than `min_probability` (default: default_min_probability of the number of options)."""
    kind = answer["type"]
    t = default_min_probability(2 if kind == "noul" else len(answer["probabilities"])) \
        if min_probability is None else min_probability
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 <= t <= 1:        # NaN fails too
        raise ValueError(f"min_probability must be a number between 0 and 1, not {t!r}")
    if kind == "noul":
        p = float(answer["noul"])
        best, top = p >= 0.5, max(p, 1 - p)
        unsure = not top >= t
        return YesNo(None if unsure else best, round(top, 4), p, best, unsure, t)
    probs = {str(k): float(v) for k, v in answer["probabilities"].items()}
    if kind == "choice":
        name = answer["choice"]
        unsure = not probs[name] >= t
        return Choice(None if unsure else name, probs[name], name, unsure, probs, t)
    top = max(probs, key=probs.__getitem__)
    unsure = not probs[top] >= t
    ev = float(answer["score"])
    return Score(None if unsure else ev, probs[top], ev, int(top), str(answer["legend"][top]), unsure,
                 [probs[str(i)] for i in range(len(probs))], t)


class Answers(dict):
    """What ask() returns: the plain {name: answer} dict of the /v1/systemone contract, plus
    where it came from and typed access."""

    def __init__(self, answers: Mapping[str, Any], *, model: str = "", latency_ms: float | None = None,
                 usage: Mapping[str, int] | None = None):
        super().__init__(answers)
        self.model = model             #: the model that answered
        self.latency_ms = latency_ms   #: server-reported time (remote) or in-process time (local)
        self.usage = dict(usage or {})

    def decision(self, name: str, min_probability: float | None = None) -> Decision:
        return decide(self[name], min_probability)

    def __reduce__(self):  # keep model/latency through pickle and copy
        return _rebuild, (dict(self), self.model, self.latency_ms, self.usage)


def _rebuild(answers, model, latency_ms, usage) -> Answers:
    return Answers(answers, model=model, latency_ms=latency_ms, usage=usage)


def _chance(x: Any, what: str, high: float = 1.0) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not -1e-6 <= x <= high + 1e-6:  # NaN fails too
        raise ValueError(f"{what} is {x!r}, not a number from 0 to {high:g}")
    return x


def _check_answer(a: Any, question: Mapping[str, Any]) -> None:
    kind, opts = options(question)
    if not isinstance(a, dict):
        raise ValueError("it is missing")
    if a.get("type") != kind:
        raise ValueError(f"it has type {a.get('type')!r}, but the question is a {kind} question")
    if kind == "noul":
        _chance(a.get("noul"), "noul")
        return
    names, probs = [n for n, _ in opts], a.get("probabilities")
    if not isinstance(probs, dict) or set(probs) != set(names):
        got = sorted(map(str, probs)) if isinstance(probs, dict) else probs
        raise ValueError(f"its options {got!r:.200} are not the options of the question")
    for n in names:
        _chance(probs[n], f"the probability of {n!r}")
    if kind == "choice":
        if a.get("choice") not in names:
            raise ValueError(f"it chose {a.get('choice')!r}, which is not one of the options")
        return
    _chance(a.get("score"), "score", len(names) - 1)
    legend = a.get("legend")
    if not isinstance(legend, dict) or not set(names) <= set(legend):
        raise ValueError("its legend does not name every level")


def check_answers(answers: Any, questions: Mapping[str, Any]) -> None:
    """Raise ValueError unless every question has a well-formed answer that is one of its own options.

    A server can be wrong or be something else entirely, and a caller acts on what it gets here."""
    if not isinstance(answers, dict):
        raise ValueError("no answers object")
    for name, q in questions.items():
        try:
            _check_answer(answers.get(name), q)
        except (TypeError, ValueError) as e:
            raise ValueError(f"the answer to {name!r} cannot be used: {e}") from None
