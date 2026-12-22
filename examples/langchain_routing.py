"""Route a LangChain chain without a model call; call the model only when Sparrow is unsure.

    pip install "sparrow-decider[langchain]" && python examples/langchain_routing.py
"""
from langchain_core.runnables import RunnableLambda, RunnablePassthrough

from sparrow_decider.integrations.langchain import sparrow_choice, sparrow_tools

route = sparrow_choice("Which team should handle this?", {
    "billing": "charges, invoices, refunds", "travel": "flights, hotels, trips"})
handlers = {"billing": RunnableLambda(lambda x: f"billing takes: {x['text']}"),
            "travel": RunnableLambda(lambda x: f"travel takes: {x['text']}")}
ask_llm = RunnableLambda(lambda x: f"unsure, so your chat model takes: {x['text']}")  # put a real chain here

chain = {"text": RunnablePassthrough(), "team": route} | RunnableLambda(
    lambda x: ask_llm if x["team"].unsure else handlers[x["team"].value])

for text in ["I was charged twice and want a refund", "book a flight and a hotel in Rome", "hmm"]:
    print(chain.invoke(text))

# The same decisions as tools an agent can call: llm.bind_tools(sparrow_tools())
print([t.name for t in sparrow_tools()])
