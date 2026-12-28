# LangGraph: a decision as a conditional edge

A LangGraph graph picks its next node with a function you pass to `add_conditional_edges`. That function can
call `choose` and return the name of the node, so the common branch costs no model call, and the unsure cases
go to the node that holds your chat model. Nothing more than the two packages is needed:

```bash
pip install sparrow-decider langgraph
```

The whole program. It is [examples/langgraph_routing.py](../../examples/langgraph_routing.py), which the tests
run when `langgraph` is installed (checked with langgraph 1.3.6). Save it as a file and run it:

```text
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
```

The last two lines run the graph on three messages. It prints:

```text
billing takes: I was charged twice and want a refund
travel takes: book a flight and a hotel in Rome
unsure, so your chat model takes: hmm
```

## What to keep in mind

- **The edge function must always return a node name.** `r.value` is `None` when the model is unsure, and there
  is a default cut-off even when you pass none (0.70 for two answers, 0.60 for three, 0.55 for four). Return
  `r.or_else("llm")`, never `r.value`.
- **The option names are the node names.** Keep the two lists the same, and describe each option:
  `{"billing": "charges, invoices, refunds"}` works much better than a bare `"billing"`.
- **Set the cut-off on your own requests.** `sparrow-decider eval rows.csv` prints, for several cut-offs, how many
  rows are answered and how many of those are right ([Your own data](your-own-data.md)). Pass it as
  `choose(..., min_probability=0.9)`. The default cut-off is too low for routing with many answers: about 0.49
  for 7, where a tester saw 11 wrong picks in 55
  ([the numbers](../quickstart/agents.md#the-cut-off-for-routing)). Add `--off-topic FILE.csv` to count the
  requests that fit no node and still come back sure.
- **Picking a tool is the same thing.** Give the tools as options and send the unsure cases to the model that
  would otherwise pick the tool.
- **Async graphs:** `connect_async()` gives `await d.choose(...)` for an async edge function.
- **Do not put it in front of** a command, a payment or a deletion. A sure answer can be wrong. See
  [Limits](../limits.md).

The LangChain extra (`pip install "sparrow-decider[langchain]"`) adds a Runnable and tools for a chain or an
agent; a graph needs neither. See the [Agents guide](../quickstart/agents.md).
