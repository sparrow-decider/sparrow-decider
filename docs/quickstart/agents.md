# Quickstart: decisions inside an agent

Use Sparrow for the small, frequent calls an agent makes, and keep the LLM for open-ended reasoning:

- **Routing:** which tool, which sub-agent, which model, or whether a message needs a person.
- **Labelling:** intent, category, urgency.
- **Low-risk choices only:** pick between described options when a wrong pick is cheap to undo.

**Do not use these models to approve commands, payments or deletions.** They can say "allow" to something
dangerous, with a high probability. Use fixed rules and a person there. Plain yes/no questions are their
weakest kind; see [Limits](../limits.md).

Always handle "unsure". It is the normal way to hand a case to something stronger. It does not catch every
request that fits no tool: read [the cut-off for routing](#the-cut-off-for-routing) before you rely on it.

## As a plain function

```python
from sparrow_decider import connect

decider = connect()     # or connect("http://your-server:8000")

TOOLS = {"search_flights": "find and book flights", "weather": "forecasts for a city",
         "calendar": "create or move meetings"}

def route(user_message: str) -> str:
    return decider.choose(user_message, "Which tool fits this request?", TOOLS).or_else("ask_the_llm")

print(route("will it rain in Paris tomorrow?"), route("hmm"))     # weather ask_the_llm
```

Every integration below takes `decider=`: a decider, a model name, a server URL, or nothing for the
default model.

**Requests that fit no tool.** Do not add a described `escalate` or `none_of_these` answer to the list. A
tester building an agent tried it on made-up requests: the catch-all took in-scope requests away from their
tools and still missed out-of-scope ones, and a cut-off with no such answer handed the out-of-scope requests on.
No words describe "everything else", and these models match words. Use the cut-off, as `route()` does above:
an unsure result is the escalation. To compare the two ways on your own
requests without writing a script, keep examples and test rows in two CSV files and run
`sparrow-decider eval examples.csv --test test.csv`: see [Your own data](../guides/your-own-data.md).

### The cut-off for routing

**The default cut-off is too low for picking a tool.** `route()` above uses it, and it falls as the list of
tools grows: about 0.49 for 7 tools. A blind tester ran 70 made-up requests through 7 tools, 10 of them out of
scope (their data and their harness, not ours):

| Method | Right tool | Wrong tool | Out-of-scope requests handed over, of 10 |
|---|--:|--:|--:|
| Model, default cut-off (0.49) | 44 | 11 | 4 |
| Model, `min_probability=0.7` | 39 | 2 | 8 |
| Lookup with 5 examples per tool, its own 0.90 cut-off (experimental) | 35 | 0 | 10 |
| Model tuned on 42 rows, default cut-off | 51 | 16 | 2 |
| Model tuned on 42 rows, `min_probability=0.7` | 50 | 8 | 7 |

At the default cut-off 11 of the 55 tool calls were wrong, and 6 of the 10 out-of-scope requests got a tool
("What is the capital of Australia" went to a product tool at 0.77). A higher cut-off, or the lookup with
examples at 0.90, did better there, and both handed more requests to the LLM. That is one tester and 70 rows.
So:

- Pass a cut-off of your own, `choose(..., min_probability=0.7)` or higher, and choose it on your own requests.
- For the lookup: `choose(text, question, TOOLS, method="lookup", examples={"weather": ["will it rain", ...]})`.
  It is [experimental](../limits.md#the-experimental-lookup).
- **A tuned model is more sure on requests that fit no tool, not less.** The tester's tuned model was wrong at
  0.98 on one. [What we measured](../limits.md#text-that-fits-no-answer-and-tuned-models).
- Score the out-of-scope requests too. `eval` refuses a label that is not a tool name, such as `handover`, so
  put those requests in a file of their own with a `text` column:
  `sparrow-decider eval examples.csv --test test.csv --off-topic out-of-scope.csv`. The report counts how many
  of them come back sure at each cut-off. Without it, the cut-off table sees in-scope requests only: the
  tester's showed 0 wrong at 0.70, and with the out-of-scope requests there were 2.

## LangChain

`pip install "sparrow-decider[langchain]"`

```python
from langchain_core.runnables import RunnableLambda
from sparrow_decider.integrations.langchain import sparrow_choice, sparrow_tools

route = sparrow_choice("Which team should handle this?",
                       {"billing": "charges, invoices, refunds", "travel": "flights, hotels, trips"})
chain = route | RunnableLambda(lambda r: r.or_else("ask the LLM"))
print(chain.invoke("I was charged twice and want a refund"))      # billing

tools = sparrow_tools()     # for llm.bind_tools(tools) or an agent
```

**LangGraph** needs no extra: call `choose` in the function you pass to `add_conditional_edges`. A short example
that runs is in the [LangGraph guide](../guides/langgraph.md).

## LlamaIndex

`pip install "sparrow-decider[llamaindex]"`

```python
from llama_index.core.tools import ToolMetadata
from sparrow_decider.integrations.llamaindex import SparrowSelector

selector = SparrowSelector()    # fallback=LLMSingleSelector.from_defaults() uses an LLM when unsure
result = selector.select([ToolMetadata("invoices, charges, refunds", name="billing"),
                          ToolMetadata("flights, hotels and trips", name="travel")], "how do I get a refund?")
print(result.ind, result.reason)
```

Pass it as `RouterQueryEngine(selector=...)`; see
[examples/llamaindex_router.py](../../examples/llamaindex_router.py). With no fallback, an unsure
decision still returns the best guess, marked "(unsure)" in the reason.

## Strands Agents

`pip install "sparrow-decider[strands]"`

```python
from sparrow_decider.integrations.strands import SparrowDecisionModel, sparrow_tools

tools = sparrow_tools()     # Agent(tools=tools)
```

`SparrowDecisionModel` fits the SDK's `DecisionModel` interface (recent SDK versions). Give it
`descriptions`, because Strands choices are bare names. Do not pass it to the SDK's
`ClassifierStrategy`: that sends a long prompt written for a language model.

## OpenAI-style model routing

```python
from sparrow_decider.integrations.router import ModelRouter

router = ModelRouter({"small-model": "greeting, thanks or small talk",
                      "large-model": "write code, debug an error, or analyse data"}, default="large-model")
print(router.pick("thanks, have a nice day!").model)
# router.create(OpenAI(), messages=[...]) fills in `model`; router.acreate(AsyncOpenAI(), ...) is the async form
```

It falls back to `default` when unsure, when the message holds an image or audio, and when a remote
decider fails. It reads only the last user message, so a short follow-up ("what about the other one?")
can be sent to the small model. Try it on your own traffic before you rely on it.

## MCP

`pip install "sparrow-decider[mcp]"`, then add this to your MCP host's settings:

```json
{"mcpServers": {"sparrow": {"command": "sparrow-decider", "args": ["mcp"]}}}
```

Add `"--url", "http://your-server:8000"` to `args` to use a server. If the host cannot find the command,
give the full path from `which sparrow-decider`.

## Tips

- Short option descriptions with the words a user would say help most.
- Put the facts the decision depends on in the state, one per line (`battery: 6%`). `nano-robot`
  reads `key: number` pairs as values.
- Tools add a round trip through the LLM. To avoid that, decide in your own code before the LLM call.

**Next:** [Python guide](python.md) · [Limits](../limits.md) · [All docs](../README.md)
