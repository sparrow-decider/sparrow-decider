"""yes_no, choose and score on top of ask(). Mixed into the local Decider and both clients."""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from .questions import choice_question, score_question, yes_no_question
from .results import Answers, Choice, Score, YesNo, decide


class Friendly:
    def ask(self, state: Any, questions: Mapping[str, dict]) -> Answers:
        raise NotImplementedError

    def yes_no(self, state: Any, question: str, *, yes: str | None = None, no: str | None = None,
               min_probability: float | None = None) -> YesNo:
        """Is it true? `yes` and `no` optionally describe what each answer means."""
        return decide(self.ask(state, {"q": yes_no_question(question, yes, no)})["q"], min_probability)

    def choose(self, state: Any, question: str, options: Mapping[str, str] | Iterable[str], *,
               min_probability: float | None = None) -> Choice:
        """Pick one of `options`: a list of names or, better, {name: short description}."""
        return decide(self.ask(state, {"q": choice_question(question, options)})["q"], min_probability)

    def score(self, state: Any, question: str, levels: Iterable[str], *,
              min_probability: float | None = None) -> Score:
        """Rate on `levels`: 2-10 descriptions, lowest first."""
        return decide(self.ask(state, {"q": score_question(question, levels)})["q"], min_probability)


class AsyncFriendly:
    async def ask(self, state: Any, questions: Mapping[str, dict]) -> Answers:
        raise NotImplementedError

    async def yes_no(self, state: Any, question: str, *, yes: str | None = None, no: str | None = None,
                     min_probability: float | None = None) -> YesNo:
        return decide((await self.ask(state, {"q": yes_no_question(question, yes, no)}))["q"], min_probability)

    async def choose(self, state: Any, question: str, options: Mapping[str, str] | Iterable[str], *,
                     min_probability: float | None = None) -> Choice:
        return decide((await self.ask(state, {"q": choice_question(question, options)}))["q"], min_probability)

    async def score(self, state: Any, question: str, levels: Iterable[str], *,
                    min_probability: float | None = None) -> Score:
        return decide((await self.ask(state, {"q": score_question(question, levels)}))["q"], min_probability)
