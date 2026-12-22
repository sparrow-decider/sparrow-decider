"""LlamaIndex: a selector for RouterQueryEngine and friends, and decision tools.

    from sparrow_decider.integrations.llamaindex import SparrowSelector, sparrow_tools
"""
from __future__ import annotations

from typing import Any, Sequence

from llama_index.core.base.base_selector import BaseSelector, SelectorResult, SingleSelection
from llama_index.core.prompts.mixin import PromptDictType
from llama_index.core.schema import QueryBundle
from llama_index.core.tools import FunctionTool, ToolMetadata

from ..client import connect
from ._tools import tool_functions


def sparrow_tools(decider: Any = None) -> list[FunctionTool]:
    return [FunctionTool.from_defaults(fn, name=fn.__name__) for fn in tool_functions(decider)]


class SparrowSelector(BaseSelector):
    """Picks one choice from its name and description, without a language model call.

    When unsure it asks `fallback` (for example an LLMSingleSelector) if there is one; otherwise
    it returns its best guess and says "unsure" in the reason.
    """

    def __init__(self, decider: Any = None, *, question: str = "Which source can answer this query?",
                 fallback: BaseSelector | None = None, min_probability: float | None = None):
        self._decider = connect(decider)
        self._question, self._fallback, self._min = question, fallback, min_probability

    def _get_prompts(self) -> dict[str, Any]:
        return {}

    def _update_prompts(self, prompts: PromptDictType) -> None:
        """This selector has no prompts."""

    def _decide(self, choices: Sequence[ToolMetadata], query: QueryBundle) -> tuple[SelectorResult, bool]:
        if len(choices) == 1:
            return SelectorResult(selections=[SingleSelection(index=0, reason="the only choice")]), False
        options: dict[str, str] = {}
        for i, c in enumerate(choices):
            name = c.name or f"choice {i + 1}"
            options[name if name not in options else f"{name} ({i + 1})"] = c.description
        r = self._decider.choose(query.query_str, self._question, options, min_probability=self._min)
        reason = f"{r.best}, p = {r.probability:.2f}" + (" (unsure)" if r.unsure else "")
        return SelectorResult(selections=[SingleSelection(index=list(options).index(r.best), reason=reason)]), r.unsure

    def _select(self, choices: Sequence[ToolMetadata], query: QueryBundle) -> SelectorResult:
        out, unsure = self._decide(choices, query)
        return self._fallback.select(choices, query) if unsure and self._fallback else out

    async def _aselect(self, choices: Sequence[ToolMetadata], query: QueryBundle) -> SelectorResult:
        import asyncio
        out, unsure = await asyncio.to_thread(self._decide, choices, query)
        return await self._fallback.aselect(choices, query) if unsure and self._fallback else out
