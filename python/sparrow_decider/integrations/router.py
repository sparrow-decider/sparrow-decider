"""Pick a chat model per request, for any OpenAI-style client.

    from openai import OpenAI
    from sparrow_decider.integrations.router import ModelRouter

    router = ModelRouter({"small-model": "greetings, thanks, short factual questions",
                          "large-model": "writing code, debugging, multi-step analysis"},
                         default="large-model")
    reply = router.create(OpenAI(), messages=[{"role": "user", "content": "thanks, bye!"}])

The router reads the last user message only. It uses `default` when it is unsure and when the
message holds anything but text. No dependency beyond the client you pass in.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from ..client import connect
from ..results import Choice
from ._tools import text_of


@dataclass(frozen=True)
class Route:
    model: str              #: the model to call
    reason: str             #: "chosen", "unsure", "not text", "no user message" or "decider error"
    choice: Choice | None   #: the decision behind it, when there was one


class ModelRouter:
    """models: {model name: what it should handle}. default: the model used when in doubt."""

    def __init__(self, models: Mapping[str, str], *, default: str, decider: Any = None,
                 question: str = "What kind of request is this?", min_probability: float | None = None):
        if len(models) < 2:
            raise ValueError("a router needs at least two models")
        # The decider sees descriptions only: a model name says nothing about the request.
        self._by_text = {" ".join(d.split()): m for m, d in models.items()}
        if len(self._by_text) != len(models) or "" in self._by_text:
            raise ValueError("every model needs its own non-empty description")
        if min_probability is not None and not 0 <= min_probability <= 1:  # pick() would hide it
            raise ValueError("min_probability must be between 0 and 1")
        self.default, self._decider = default, connect(decider)
        self._question, self._min = question, min_probability

    def pick(self, messages: str | Sequence[Any]) -> Route:
        """The model for a prompt or a chat `messages` list. Never raises for a decider failure:
        a router must not take the chat down with it."""
        if isinstance(messages, str):
            text, other = messages, False
        else:
            get = lambda m, k: m.get(k) if isinstance(m, Mapping) else getattr(m, k, None)  # noqa: E731
            user = [m for m in messages if get(m, "role") == "user"]
            if not user:
                return Route(self.default, "no user message", None)
            text, other = text_of(get(user[-1], "content"))
        if other or not text.strip():
            return Route(self.default, "not text", None)
        try:
            c = self._decider.choose(text, self._question, list(self._by_text), min_probability=self._min)
            return Route(self.default, "unsure", c) if c.unsure else Route(self._by_text[c.best], "chosen", c)
        except Exception:  # noqa: BLE001 - whatever went wrong, the chat goes on with the default model
            return Route(self.default, "decider error", None)

    def create(self, client: Any, *, messages: Sequence[Any], **kwargs: Any) -> Any:
        """client.chat.completions.create(...) with the model filled in."""
        return client.chat.completions.create(model=self.pick(messages).model, messages=messages, **kwargs)

    async def acreate(self, client: Any, *, messages: Sequence[Any], **kwargs: Any) -> Any:
        """The same for an async client."""
        route = await asyncio.to_thread(self.pick, messages)
        return await client.chat.completions.create(model=route.model, messages=messages, **kwargs)
