"""Each integration against the real framework, plus every script in examples/. A framework that
is not installed is skipped: pip install -e ".[dev,integrations]" runs them all."""
import asyncio
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from sparrow_decider import SparrowConnectionError, connect
from sparrow_decider.integrations._tools import tool_functions
from sparrow_decider.integrations.router import ModelRouter
from sparrow_decider.server import make_server

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEAMS = {"billing": "charges, invoices, refunds", "travel": "flights and hotels"}
CHARGED = "I was charged twice, refund me"
UNCLEAR = "hmm"
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("SPARROW_", "OPENAI_"))}


@pytest.fixture(scope="module")
def d():
    return connect("nano-general")


def _serve(srv):
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}"


@pytest.fixture(scope="module")
def url(d):
    srv = make_server(d, port=0)
    yield _serve(srv)
    srv.shutdown()
    srv.server_close()


# ---- shared tools ------------------------------------------------------------------------------

def test_tools_local_and_remote_agree(d, url):
    for a, b in zip(tool_functions(d), tool_functions(url)):
        args = {"sparrow_choose": (CHARGED, "Which team?", TEAMS), "sparrow_yes_no": (CHARGED, "Is it urgent?"),
                "sparrow_score": (CHARGED, "How urgent?", ["low", "high"])}[a.__name__]
        assert a(*args) == b(*args) and json.dumps(a(*args))


def test_tool_says_unsure(d):
    r = tool_functions(d)[0](UNCLEAR, "Which team?", TEAMS)
    assert r["answer"] == "unsure" and r["best_guess"] in TEAMS


# ---- OpenAI-style router -----------------------------------------------------------------------

MODELS = {"small": "greeting, thanks or small talk", "large": "write code, debug an error, or analyse data"}


def test_router_picks(d):
    r = ModelRouter(MODELS, default="large", decider=d)
    assert r.pick("thanks, have a nice day!").model == "small"
    chat = [{"role": "system", "content": "be brief"}, {"role": "user", "content": "debug this python error in my code"},
            {"role": "assistant", "content": "thanks"}]
    assert (r.pick(chat).model, r.pick(chat).reason) == ("large", "chosen")
    parts = [{"role": "user", "content": [{"type": "text", "text": "thanks, have a nice day!"}]}]
    assert r.pick(parts).model == "small"


def test_router_defaults(d):
    r = ModelRouter(MODELS, default="large", decider=d, min_probability=1.0)
    assert (r.pick("thanks").model, r.pick("thanks").reason) == ("large", "unsure")
    r = ModelRouter(MODELS, default="large", decider=d)
    image = [{"role": "user", "content": [{"type": "text", "text": "thanks"}, {"type": "image_url", "image_url": {"url": "x"}}]}]
    assert r.pick(image).reason == "not text" and r.pick([]).reason == "no user message" and r.pick(" ").reason == "not text"

    class Down:
        def choose(self, *a, **k):
            raise SparrowConnectionError("down")
    assert ModelRouter(MODELS, default="large", decider=Down()).pick("thanks").reason == "decider error"
    for wrong in (KeyError("zz"), RecursionError(), TypeError("x")):  # a decider of any kind may fail in any way
        class Broken:
            def choose(self, *a, error=wrong, **k):
                raise error
        assert ModelRouter(MODELS, default="large", decider=Broken()).pick("thanks").model == "large"
    with pytest.raises(ValueError, match="between 0 and 1"):
        ModelRouter(MODELS, default="large", decider=d, min_probability=7)
    for bad in ({"a": "x"}, {"a": "x", "b": "x"}, {"a": "x", "b": ""}):
        with pytest.raises(ValueError):
            ModelRouter(bad, default="a", decider=d)


def test_router_with_the_openai_client(d):
    openai = pytest.importorskip("openai")

    class Chat(BaseHTTPRequestHandler):
        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["content-length"])))
            b = json.dumps({"id": "1", "object": "chat.completion", "created": 0, "model": req["model"], "choices": [
                {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": f"t={req['temperature']}"}}]}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Chat)
    base = _serve(srv) + "/v1"
    r = ModelRouter(MODELS, default="large", decider=d)
    messages = [{"role": "user", "content": "thanks, have a nice day!"}]
    with openai.OpenAI(base_url=base, api_key="test") as c:
        out = r.create(c, messages=messages, temperature=0)
    assert out.model == "small" and out.choices[0].message.content == "t=0"

    async def go():
        async with openai.AsyncOpenAI(base_url=base, api_key="test") as c:
            return await r.acreate(c, messages=messages, temperature=0)
    assert asyncio.run(go()).model == "small"
    srv.shutdown()
    srv.server_close()


# ---- LangChain ---------------------------------------------------------------------------------

def test_langchain(d):
    pytest.importorskip("langchain_core")
    from langchain_core.messages import AIMessage, HumanMessage
    from langchain_core.prompts import ChatPromptTemplate

    from sparrow_decider.integrations.langchain import sparrow_choice, sparrow_tools
    choose = sparrow_tools(d)[0]
    assert set(choose.args) == {"text", "question", "options"} and "option name" in choose.args["options"]["description"]
    ok = {"text": CHARGED, "question": "Which team?", "options": TEAMS}
    assert choose.invoke(ok)["answer"] == "billing" == asyncio.run(choose.ainvoke(ok))["answer"]
    assert "at least 2" in choose.invoke({**ok, "options": {"only": "one"}})  # the model sees the error
    msg = choose.invoke({"type": "tool_call", "id": "1", "name": choose.name, "args": ok})
    assert msg.type == "tool" and json.loads(msg.content)["answer"] == "billing"

    route = sparrow_choice("Which team?", TEAMS, decider=d)
    chat = [HumanMessage(CHARGED), AIMessage("flights and hotels")]
    for value in (CHARGED, HumanMessage(CHARGED), chat):
        assert route.invoke(value).value == "billing"
    assert (ChatPromptTemplate.from_messages([("human", "{x}")]) | route).invoke({"x": CHARGED}).value == "billing"
    assert [r.value for r in route.batch([CHARGED, "book a flight and hotel"])] == ["billing", "travel"]
    with pytest.raises(ValueError, match="text only"):
        route.invoke(HumanMessage([{"type": "text", "text": "x"}, {"type": "image_url", "image_url": {"url": "x"}}]))


# ---- LlamaIndex --------------------------------------------------------------------------------

def test_llamaindex(d):
    pytest.importorskip("llama_index.core")
    from llama_index.core.base.base_selector import BaseSelector, SelectorResult, SingleSelection
    from llama_index.core.tools import ToolMetadata

    from sparrow_decider.integrations.llamaindex import SparrowSelector, sparrow_tools
    choices = [ToolMetadata(description=v, name=k) for k, v in TEAMS.items()]
    s = SparrowSelector(d)
    assert s.select(choices, CHARGED).ind == 0 and s.select(choices, "book a flight and hotel").ind == 1
    assert asyncio.run(s.aselect(choices, CHARGED)).ind == 0
    assert s.select(list(TEAMS.values()), CHARGED).ind == 0  # descriptions without names
    assert s.select(choices[:1], UNCLEAR).ind == 0
    same = [ToolMetadata(description=v, name="docs") for v in TEAMS.values()]
    assert s.select(same, "book a flight and hotel").ind == 1
    assert "unsure" in s.select(choices, UNCLEAR).reason

    class Last(BaseSelector):
        def _get_prompts(self):
            return {}

        def _update_prompts(self, p):
            pass

        def _select(self, choices, query):
            return SelectorResult(selections=[SingleSelection(index=len(choices) - 1, reason="fallback")])

        async def _aselect(self, choices, query):
            return self._select(choices, query)
    s = SparrowSelector(d, fallback=Last())
    assert s.select(choices, UNCLEAR).reason == "fallback" == asyncio.run(s.aselect(choices, UNCLEAR)).reason
    assert s.select(choices, CHARGED).reason != "fallback"
    out = sparrow_tools(d)[0].call(text=CHARGED, question="Which team?", options=TEAMS)
    assert out.raw_output["answer"] == "billing"


# ---- Strands Agents ----------------------------------------------------------------------------

def test_strands_agent_calls_the_tool(d):
    pytest.importorskip("strands")
    from strands import Agent
    from strands.models import Model

    from sparrow_decider.integrations.strands import sparrow_tools

    class Scripted(Model):
        """Calls sparrow_choose once, then repeats the tool result."""
        def update_config(self, **kw): ...
        def get_config(self): return {}
        async def structured_output(self, *a, **k):
            yield {}

        async def stream(self, messages, tool_specs=None, system_prompt=None, **kw):
            last = messages[-1]["content"][0]
            yield {"messageStart": {"role": "assistant"}}
            if "toolResult" in last:
                yield {"contentBlockDelta": {"delta": {"text": json.dumps(last["toolResult"], default=str)}}}
                yield {"contentBlockStop": {}}
                yield {"messageStop": {"stopReason": "end_turn"}}
            else:
                assert {t["name"] for t in tool_specs} == {"sparrow_choose", "sparrow_yes_no", "sparrow_score"}
                yield {"contentBlockStart": {"start": {"toolUse": {"name": "sparrow_choose", "toolUseId": "1"}}}}
                args = {"text": last["text"], "question": "Which team?", "options": TEAMS}
                yield {"contentBlockDelta": {"delta": {"toolUse": {"input": json.dumps(args)}}}}
                yield {"contentBlockStop": {}}
                yield {"messageStop": {"stopReason": "tool_use"}}
    text = str(Agent(model=Scripted(), tools=sparrow_tools(d), callback_handler=None)(CHARGED))
    assert "success" in text and "billing" in text


def test_strands_decision_model(d):
    pytest.importorskip("strands.decisions")
    from strands.decisions import Uncertain

    from sparrow_decider.integrations.strands import SparrowDecisionModel
    m = SparrowDecisionModel(d, descriptions=TEAMS)
    q = {"question": "Which team?", "choices": ["billing", "travel"]}
    r = asyncio.run(m.ask([{"role": "user", "content": [{"text": CHARGED}]}], {
        "team": q, "flag": {"question": "Is it raining?", "choices": "boolean", "uncertainty": False}}))
    assert r.answers["team"] == "billing" and isinstance(r.answers["flag"], bool)
    assert r.metadata.provider_name == "sparrow" and abs(sum(r.metadata.probabilities["flag"].values()) - 1) < 1e-6
    assert isinstance(asyncio.run(m.ask(UNCLEAR, {"team": q})).answers["team"], Uncertain)
    forced = {**q, "uncertainty": {"min_confidence": 0.0}}
    assert asyncio.run(m.ask(UNCLEAR, {"team": forced})).answers["team"] in TEAMS
    with pytest.raises(ValueError, match="text only"):
        asyncio.run(m.ask([{"image": {"format": "png", "source": {"bytes": b"x"}}}], {"team": q}))


# ---- MCP ---------------------------------------------------------------------------------------

def test_mcp_over_stdio_to_a_remote_model(url):
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def go():
        server = StdioServerParameters(command=sys.executable, args=["-m", "sparrow_decider.cli", "mcp", "--url", url])
        async with stdio_client(server) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            tools = (await s.list_tools()).tools
            good = await s.call_tool("sparrow_choose", {"text": CHARGED, "question": "Which team?", "options": TEAMS})
            bad = await s.call_tool("sparrow_choose", {"text": CHARGED, "question": "?", "options": {"a": "b"}})
            return tools, good, bad
    tools, good, bad = asyncio.run(go())
    assert [t.name for t in tools] == ["sparrow_choose", "sparrow_yes_no", "sparrow_score"]
    assert json.loads(good.content[0].text)["answer"] == "billing"
    assert (getattr(bad, "is_error", None) or getattr(bad, "isError", None)) and bad.content[0].text
    assert "at least 2" in bad.content[0].text, "the caller is told why: " + bad.content[0].text


# ---- every example runs ------------------------------------------------------------------------

@pytest.mark.parametrize("name,needs,want", [
    ("quickstart.py", None, "refunds"), ("openai_router.py", None, "large-model (chosen)"),
    ("langchain_routing.py", "langchain_core", "billing takes: I was charged twice"),
    ("llamaindex_router.py", "llama_index.core", "from the travel docs"),
    ("langgraph_routing.py", "langgraph", "unsure, so your chat model takes: hmm"),
    ("strands_tools.py", "strands.decisions", "{'team': 'billing'}"), ("mcp_client.py", "mcp", '"answer": "billing"')])
def test_example(name, needs, want):
    if needs:
        pytest.importorskip(needs)
    p = subprocess.run([sys.executable, os.path.join(ROOT, "examples", name)], capture_output=True, text=True,
                       timeout=60, env=ENV)
    # mcp 2.4 writes JSON with no space after the colon, older versions with one
    assert p.returncode == 0 and want.replace(": ", ":") in p.stdout.replace(": ", ":"), p.stdout + p.stderr


def test_remote_example(url):
    p = subprocess.run([sys.executable, os.path.join(ROOT, "examples", "remote.py"), url], capture_output=True,
                       text=True, timeout=60, env=ENV)
    assert p.returncode == 0 and "'I want a refund' -> billing" in p.stdout, p.stdout + p.stderr
