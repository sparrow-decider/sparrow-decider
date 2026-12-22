"""LangChain: decision tools for an agent, and a Runnable that routes.

    from sparrow_decider.integrations.langchain import sparrow_tools, sparrow_choice
"""
from __future__ import annotations

from functools import wraps
from typing import Any, Iterable, Mapping

from langchain_core.messages import BaseMessage
from langchain_core.prompt_values import PromptValue
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_core.tools import StructuredTool, ToolException

from ..client import SparrowError, connect
from ..results import Choice
from ._tools import text_of, tool_functions


def sparrow_tools(decider: Any = None) -> list[StructuredTool]:
    """sparrow_choose, sparrow_yes_no and sparrow_score as tools for bind_tools or an agent.
    Bad arguments and server errors come back to the model as tool errors."""
    def wrap(fn):
        @wraps(fn)
        def call(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except (ValueError, SparrowError) as e:
                raise ToolException(str(e)) from e
        return StructuredTool.from_function(call, parse_docstring=True, handle_tool_error=True,
                                            handle_validation_error=True)
    return [wrap(fn) for fn in tool_functions(decider)]


def _text(value: Any) -> str:
    if isinstance(value, PromptValue):
        value = value.to_messages()
    if isinstance(value, (list, tuple)):  # a conversation: decide on the last human message
        human = [m for m in value if isinstance(m, BaseMessage) and m.type == "human"]
        if not human:
            raise ValueError("no human message to decide about")
        value = human[-1]
    if isinstance(value, BaseMessage):
        text, other = text_of(value.content)
        if other:
            raise ValueError("the message holds more than text; Sparrow reads text only")
        return text
    if isinstance(value, str):
        return value
    raise TypeError(f"expected text or messages, got {type(value).__name__}")


def sparrow_choice(question: str, options: Mapping[str, str] | Iterable[str], *, decider: Any = None,
                   min_probability: float | None = None) -> Runnable[Any, Choice]:
    """A Runnable from text or messages to a Choice, for RunnableBranch and LCEL chains."""
    d = connect(decider)
    options = options if isinstance(options, Mapping) else list(options)

    def choose(value: Any) -> Choice:
        return d.choose(_text(value), question, options, min_probability=min_probability)

    return RunnableLambda(choose, name="sparrow_choice")
