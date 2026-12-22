# Quickstart: decisions inside an agent

Use Sparrow for the small, frequent calls an agent makes, and keep the LLM for open-ended reasoning:

- **Routing:** which tool, which sub-agent, which model, or whether a message needs a person.
- **Labelling:** intent, category, urgency.
- **Low-risk choices only:** pick between described options when a wrong pick is cheap to undo.

**Do not use these models to approve commands, payments or deletions.** They can say "allow" to something
dangerous, with a high probability. Use fixed rules and a person there. Plain yes/no questions are their
weakest kind; see [Limits](../limits.md).

Always handle "unsure". It is the normal way to hand a case to something stronger.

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
