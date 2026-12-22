"""Strands Agents: decision tools, and a DecisionModel for SDK versions that have them.

    from sparrow_decider.integrations.strands import sparrow_tools
    agent = Agent(tools=sparrow_tools())
"""
from __future__ import annotations

import asyncio
from typing import Any, Mapping

from strands import tool

from ..client import connect
from ..questions import choice_question, yes_no_question
from ..results import MIN_MARGIN
from ._tools import text_of, tool_functions


def sparrow_tools(decider: Any = None) -> list:
    """sparrow_choose, sparrow_yes_no and sparrow_score as tools for Agent(tools=...)."""
    return [tool(fn) for fn in tool_functions(decider)]


try:
    from strands.decisions import DecisionMetadata, DecisionModel, DecisionResult, Uncertain
except ImportError:  # an older SDK: the tools above still work

    def __getattr__(name: str) -> Any:
        if name == "SparrowDecisionModel":
            raise ImportError("SparrowDecisionModel needs a strands-agents version with strands.decisions; upgrade it")
        raise AttributeError(name)
else:

    class SparrowDecisionModel(DecisionModel):
        """Sparrow behind the SDK's DecisionModel interface.

        Strands choices are bare names. `descriptions` ({choice: short description}) adds the text
        these models rely on. An answer below `min_confidence` comes back as Uncertain; a
        question's own `uncertainty` setting wins. State is text: a string, or messages with text
        blocks only.

        The SDK's ClassifierStrategy sends a long JSON prompt meant for a language model. Do not
        use this class there: these models cannot follow it.
        """

        def __init__(self, decider: Any = None, *, descriptions: Mapping[str, str] | None = None,
                     min_confidence: float = MIN_MARGIN):
            self._decider = connect(decider)
            self._descriptions, self._min = dict(descriptions or {}), min_confidence

        @staticmethod
        def _state(state: Any) -> str:
            if isinstance(state, str):
                return state
            lines = []
            for item in state:
                role = item.get("role")
                text, other = text_of(item["content"] if role else [item])
                if other:
                    raise ValueError("Sparrow reads text only; the state holds other content blocks")
                lines.append(f"{role}: {text}" if role else text)
            return "\n".join(lines)

        async def _ask(self, state: Any, questions: dict, **kwargs: Any) -> DecisionResult:
            wire = {}
            for name, q in questions.items():
                wire[name] = yes_no_question(q["question"]) if q["choices"] == "boolean" else choice_question(
                    q["question"], {c: self._descriptions.get(c, "") for c in q["choices"]})
            ans = await asyncio.to_thread(self._decider.ask, self._state(state), wire)
            answers, probabilities, confidence = {}, {}, {}
            for name, q in questions.items():
                a = ans[name]
                if a["type"] == "noul":
                    p = a["noul"]
                    value, conf, probs = p >= 0.5, abs(2 * p - 1), {"true": p, "false": round(1 - p, 4)}
                else:
                    value, conf, probs = a["choice"], a["confidence"], a["probabilities"]
                u = q.get("uncertainty", True)
                least = 0.0 if u is False else u.get("min_confidence", self._min) if isinstance(u, dict) else self._min
                answers[name] = Uncertain(f"best guess {value}, confidence {conf:.2f}") if conf < least else value
                probabilities[name], confidence[name] = probs, conf
            return DecisionResult(answers, DecisionMetadata(round(ans.latency_ms or 0), "sparrow", ans.model or None,
                                                            probabilities, confidence))
