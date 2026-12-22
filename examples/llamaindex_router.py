"""A LlamaIndex RouterQueryEngine that picks its engine with Sparrow instead of an LLM call.

    pip install "sparrow-decider[llamaindex]" && python examples/llamaindex_router.py
"""
from llama_index.core.llms import MockLLM
from llama_index.core.query_engine import CustomQueryEngine, RouterQueryEngine
from llama_index.core.tools import QueryEngineTool

from sparrow_decider.integrations.llamaindex import SparrowSelector


class Fixed(CustomQueryEngine):
    """Stands in for your own index.as_query_engine()."""
    reply: str

    def custom_query(self, query_str: str) -> str:
        return self.reply


engine = RouterQueryEngine(
    selector=SparrowSelector(),  # add fallback=LLMSingleSelector.from_defaults() to use an LLM when unsure
    llm=MockLLM(),               # not called: one engine is picked, so nothing is combined
    query_engine_tools=[
        QueryEngineTool.from_defaults(Fixed(reply="from the billing docs"), name="billing",
                                      description="invoices, charges, refunds and payments"),
        QueryEngineTool.from_defaults(Fixed(reply="from the travel docs"), name="travel",
                                      description="flights, hotels and trips"),
    ])

for q in ["How do I get a refund for a double charge?", "Which flights go to Rome?"]:
    r = engine.query(q)
    print(q, "->", r, "|", r.metadata["selector_result"].reason)
