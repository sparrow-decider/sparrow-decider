"""Route inside a LangGraph graph with a conditional edge; no model call unless Sparrow is unsure.

    pip install sparrow-decider langgraph && python examples/langgraph_routing.py
"""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from sparrow_decider import choose

TEAMS = {"billing": "charges, invoices, refunds", "travel": "flights, hotels, trips"}


class State(TypedDict, total=False):
    text: str
    reply: str


def route(state: State) -> str:                       # the conditional edge: it returns the name of the next node
    r = choose(state["text"], "Which team should handle this?", TEAMS)
    return r.or_else("llm")                           # unsure: r.value is None, so go to the node with your chat model


graph = StateGraph(State)
graph.add_node("billing", lambda s: {"reply": f"billing takes: {s['text']}"})
graph.add_node("travel", lambda s: {"reply": f"travel takes: {s['text']}"})
graph.add_node("llm", lambda s: {"reply": f"unsure, so your chat model takes: {s['text']}"})     # put a real call here
graph.add_conditional_edges(START, route, ["billing", "travel", "llm"])
for node in ("billing", "travel", "llm"):
    graph.add_edge(node, END)
app = graph.compile()

for text in ["I was charged twice and want a refund", "book a flight and a hotel in Rome", "hmm"]:
    print(app.invoke({"text": text})["reply"])
