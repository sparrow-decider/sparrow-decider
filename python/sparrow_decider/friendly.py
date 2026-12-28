"""yes_no, choose and score on top of ask(). Mixed into the local Decider and both clients."""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from .questions import choice_question, score_question, yes_no_question
from .results import Answers, Choice, Score, YesNo, decide


def _plain(e: ValueError) -> ValueError:
    """The same error without the name these calls give their one question, which the caller never wrote."""
    text = str(e)
    if type(e) is not ValueError or not text.startswith("question 'q'"):
        return e
    return ValueError(text.removeprefix("question 'q': ").replace("question 'q' needs", "the question needs", 1)
                      .replace("question 'q' must", "the question must", 1))


class Friendly:
    def _one(self, state: Any, question: dict) -> Any:
        try:
            return self.ask(state, {"q": question})["q"]
        except ValueError as e:
            raise _plain(e) from None

    def ask(self, state: Any, questions: Mapping[str, dict]) -> Answers:
        raise NotImplementedError

    def yes_no(self, state: Any, question: str, *, yes: str | None = None, no: str | None = None,
               min_probability: float | None = None) -> YesNo:
        """Is it true? `yes` and `no` optionally describe what each answer means.

        `value` is None when the likelier answer is below `min_probability` (default 0.70); `best` always holds it."""
        return decide(self._one(state, yes_no_question(question, yes, no)), min_probability)

    def choose(self, state: Any, question: str, options: Mapping[str, str] | Iterable[str], *,
               min_probability: float | None = None, method: str | None = None,
               examples: Mapping[str, Sequence[str]] | None = None) -> Choice:
        """Pick one of `options`: a list of names or, better, {name: short description}.

        There is a default cut-off even when `min_probability` is not passed: 0.70 for two options, 0.60 for
        three, 0.55 for four, towards 0.40 for many. When the top answer is below it, `value` is None and
        `unsure` is True. `best` always holds the top answer, and `or_else(x)` gives `value`, or `x` when unsure.
        `min_probability=0` always answers.

        EXPERIMENTAL: `method="lookup"` does not run the model. It picks the answer whose description is nearest
        to the text in the model file's own embedding table, and `examples={answer: [texts]}` adds a few labelled
        texts to each answer with no training step. Local nano and micro models only; it warns once. Its cut-off
        is 0.90 when `min_probability` is not passed, not the default above. Without `method` nothing changes. See
        sparrow_decider.lookup and docs/limits.md."""
        if method is not None and method != "model":
            answer = self._other_method(method, state, question, options, examples)
            if min_probability is None:                    # the lookup has its own cut-off: 0.90, whatever the number of answers
                from .lookup import CUTOFF as min_probability
            return decide(answer, min_probability)
        if examples is not None:
            raise ValueError('examples are read by method="lookup" only. To teach the model itself from labelled rows, '
                             "use sparrow-decider tune")
        return decide(self._one(state, choice_question(question, options)), min_probability)

    def _other_method(self, method: str, state: Any, question: str, options: Any, examples: Any) -> Any:
        """A wire-format choice answer from a method other than the model. Only a model in this process has one."""
        if method != "lookup":
            raise ValueError(f'method must be "lookup" or left out, not {method!r}')
        raise ValueError('method="lookup" reads the embedding table of a model file on this computer; it cannot be used '
                         "through a server")

    def score(self, state: Any, question: str, levels: Iterable[str], *,
              min_probability: float | None = None) -> Score:
        """Rate on `levels`: 2-10 descriptions, lowest first. `value` is None when the likeliest level is below
        `min_probability` (default: as for choose); `best` always holds the expected level."""
        return decide(self._one(state, score_question(question, levels)), min_probability)


class AsyncFriendly:
    async def _one(self, state: Any, question: dict) -> Any:
        try:
            return (await self.ask(state, {"q": question}))["q"]
        except ValueError as e:
            raise _plain(e) from None

    async def ask(self, state: Any, questions: Mapping[str, dict]) -> Answers:
        raise NotImplementedError

    async def yes_no(self, state: Any, question: str, *, yes: str | None = None, no: str | None = None,
                     min_probability: float | None = None) -> YesNo:
        return decide(await self._one(state, yes_no_question(question, yes, no)), min_probability)

    async def choose(self, state: Any, question: str, options: Mapping[str, str] | Iterable[str], *,
                     min_probability: float | None = None) -> Choice:
        return decide(await self._one(state, choice_question(question, options)), min_probability)

    async def score(self, state: Any, question: str, levels: Iterable[str], *,
                    min_probability: float | None = None) -> Score:
        return decide(await self._one(state, score_question(question, levels)), min_probability)
