"""The sparrow-decider command: ask, demo, doctor, serve, mcp and models."""
from __future__ import annotations

import argparse
import difflib
import importlib.metadata
import importlib.util
import json
import os
import platform
import re
import sys
import time

from . import SparrowError, __version__, _search_dirs, available_models, connect, decide

DEMO = [
    ("nano-general", "A support message", "User: I was charged twice for order 1182, I want my money back",
     "Which tool fits this request?",
     {"flights": "search and book flights", "refunds": "refund a payment", "weather": "forecasts for a city",
      "calendar": "create or move meetings"}),
    ("nano-robot", "A robot low on battery", "battery: 6%\nfront_obstacle_m: 7.0\npath: clear",
     "What should the robot do next?",
     {"continue": "keep driving toward the goal", "dock": "go back to the charging dock", "stop": "halt immediately"}),
    ("nano-general", "A yes/no question, where these models are weak",
     "User: I was charged twice for order 1182, I want my money back", "Is the user upset?", None),
]
EXTRAS = {"langchain": "langchain_core", "llamaindex": "llama_index.core", "strands": "strands", "mcp": "mcp",
          "openai": "openai", "fast": "regex"}


VERBS = ("ask", "demo", "doctor", "serve", "mcp", "models")
EXAMPLES = {
    "ask": """examples:
  sparrow-decider ask "I was charged twice" --choice "Which team?" -o "billing=charges, refunds" -o "travel=flights, hotels"
  sparrow-decider ask "The site is down for everyone" --score "How urgent is this?" -o "can wait" -o "today" -o "right now"
  cat message.txt | sparrow-decider ask - --yes-no "Is this about a refund?" --url http://127.0.0.1:8000
The answer is printed as JSON.""",
    "demo": """examples:
  sparrow-decider demo
  sparrow-decider demo --url http://127.0.0.1:8000""",
    "doctor": """examples:
  sparrow-decider doctor
  sparrow-decider doctor --url http://127.0.0.1:8000
  sparrow-decider doctor --json
The exit code is 1 when a check fails.""",
    "serve": """examples:
  sparrow-decider serve
  sparrow-decider serve --model nano-robot --port 8010
It keeps this terminal busy: ask from a second one, and stop it with Ctrl+C.""",
    "mcp": """examples:
  sparrow-decider mcp
  sparrow-decider mcp --url http://127.0.0.1:8000""",
    "models": """examples:
  sparrow-decider models
  sparrow-decider models --json""",
}


class _Parser(argparse.ArgumentParser):
    """Names the closest verb after a typo."""

    def error(self, message: str):
        wrong = re.search(r"invalid choice: '([^']*)'", message)
        close = difflib.get_close_matches(wrong[1], VERBS, 1, 0.5) if wrong and "meant" not in message else []
        super().error(message + (f". Did you mean {close[0]!r}?" if close else ""))


def _parser() -> argparse.ArgumentParser:
    ap = _Parser(prog="sparrow-decider", description="Small decision models: yes/no, pick one, score.",
                 epilog="New here? Run: sparrow-decider demo")
    ap.add_argument("--version", action="version", version=f"sparrow-decider {__version__}")

    def where(p, default):  # accepted before or after the subcommand
        g = p.add_mutually_exclusive_group()
        g.add_argument("--model", default=default, help="model name (e.g. nano-robot) or .sparrow file")
        g.add_argument("--url", default=default, help="ask a server instead, e.g. http://127.0.0.1:8000 "
                                                      "(API key: $SPARROW_API_KEY)")

    where(ap, None)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="{ask,demo,doctor,serve,mcp,models}")

    def verb(name, text):
        return sub.add_parser(name, help=text, description=text[0].upper() + text[1:] + ".", epilog=EXAMPLES[name],
                              formatter_class=argparse.RawDescriptionHelpFormatter)

    a = verb("ask", "answer one question about a state")
    where(a, argparse.SUPPRESS)
    a.add_argument("state", help="the text to decide about, or - to read it from stdin")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--noul", "--yes-no", dest="noul", metavar="QUESTION", help="a yes/no question")
    g.add_argument("--choice", metavar="QUESTION", help="pick one of the -o options")
    g.add_argument("--score", metavar="QUESTION", help="rate on the -o levels, lowest first")
    a.add_argument("--option", "-o", action="append", default=[], help="name=description (choice) or level text (score)")
    a.add_argument("--json", action="store_true", help="accepted for symmetry: the answer is always JSON")
    where(verb("demo", "three example decisions, with the code that makes them"), argparse.SUPPRESS)
    c = verb("doctor", "check the install, the models and, with --url, a server")
    where(c, argparse.SUPPRESS)
    c.add_argument("--json", action="store_true", help="print {ok, checks: [{status, check, detail}]}")
    s = verb("serve", "serve one local model at POST /v1/systemone")
    s.add_argument("--model", default=argparse.SUPPRESS, help="model name or .sparrow file")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                   help="a name this server also answers to; without it a server on 127.0.0.1 answers only to that address and "
                        "localhost. May be given several times")
    where(verb("mcp", "run an MCP server on stdio (needs the mcp extra)"), argparse.SUPPRESS)
    verb("models", "list the models available by name").add_argument("--json", action="store_true", help="print a JSON list")
    return ap


def _connect(a):
    if a.url and a.model:
        raise ValueError("give --model or --url, not both")
    if a.url:
        key = os.environ.get("SPARROW_API_KEY")
        return connect(a.url, **({"api_key": key} if key else {}))
    return connect(a.model)


def _ask(a) -> int:
    state = sys.stdin.read() if a.state == "-" else a.state
    if "\\n" in state and "\n" not in state:
        print("note: the state holds a literal \\n, not a line break. In bash and zsh write $'line 1\\nline 2', "
              "or pipe the text in and pass - as the state.", file=sys.stderr)
    if a.noul:
        if a.option:
            raise ValueError("-o is for --choice and --score; a yes/no question takes no options")
        q = {"type": "noul", "instructions": a.noul}
    elif a.choice:
        q = {"type": "choice", "instructions": a.choice,
             "criteria": dict(o.split("=", 1) if "=" in o else (o, "") for o in a.option)}
        if len(q["criteria"]) < 2:
            raise ValueError('--choice needs at least two options: -o "name=description" -o "name=description"')
    else:
        q = {"type": "score", "instructions": a.score, "criteria": a.option}
        if len(a.option) < 2:
            raise ValueError('--score needs 2-10 levels, lowest first: -o "can wait" -o "today" -o "now"')
    with _connect(a) as d:
        t = time.perf_counter()
        ans = d.ask(state, {"q": q})["q"]
        ms = (time.perf_counter() - t) * 1000
    print(json.dumps({**ans, "unsure": decide(ans).unsure, "latency_ms": round(ms, 2)}, indent=1))
    return 0


def _demo(a) -> int:
    one = _connect(a) if a.url or a.model else None
    models = {}
    for model, title, state, question, options in DEMO:
        d = one or models.get(model) or connect(model)
        models[model] = d
        print(f"\n{title}  [{d.name}]")
        for line in state.splitlines():
            print(f"    {line}")
        r = d.choose(state, question, options) if options else d.yes_no(state, question)
        best = r.best if options else ("yes" if r.best else "no")
        verdict = f"unsure (leans {best}, p = {r.probability:.2f})" if r.unsure else f"{best} (p = {r.probability:.2f})"
        print(f"  {question}\n  -> {verdict}")
    print("""
In Python:

    from sparrow_decider import choose
    r = choose("User: I was charged twice", "Which tool fits this request?",
               {"refunds": "refund a payment", "weather": "forecasts for a city"})
    print(r.value, r.probability)      # r.value is None when the model is unsure

These are very small models. They are useful for picking between described options in a known
domain, and weak at yes/no questions and general knowledge. Test them on your own cases.""")
    return 0


def _doctor(a) -> int:
    failed, report = False, []

    def line(ok, what, detail=""):
        nonlocal failed
        failed |= ok is False
        report.append({"status": "ok" if ok else "optional" if ok is None else "fail", "check": what, "detail": detail})
        if not a.json:
            print(f"[{'ok' if ok else '--' if ok is None else 'FAIL'}] {what}{': ' + detail if detail else ''}")

    line(True, "sparrow-decider", f"{__version__} in {os.path.dirname(__file__)}")
    line(sys.version_info >= (3, 10), "python", f"{platform.python_version()} on {platform.system()} {platform.machine()}")
    line(True, "numpy", importlib.metadata.version("numpy"))
    for d in _search_dirs():
        n = len([f for f in os.listdir(d) if f.endswith(".sparrow")]) if os.path.isdir(d) else None
        line(True if n else None, "model folder", f"{d} ({'not there; optional' if n is None else f'{n} models'})")
    checks = [("nano-general", "User: I was charged twice, I want my money back",
               {"refunds": "refund a payment", "weather": "forecasts for a city"}, "refunds"),
              ("nano-robot", "battery: 5%\nfront_obstacle_m: 6.0\npath: clear",
               {"continue": "keep driving toward the goal", "dock": "go back to the charging dock"}, "dock")]
    for model, state, options, want in checks:
        try:
            d = connect(model)
            got = d.choose(state, "What fits best?", options).best
            line(got == want, d.name, "loads and answers a known case" if got == want else f"expected {want}, got {got}")
        except Exception as e:  # noqa: BLE001 - doctor reports every failure
            line(False, model, f"{type(e).__name__}: {e}")
    if a.model:
        try:
            line(True, "--model", connect(a.model).name)
        except Exception as e:  # noqa: BLE001
            line(False, "--model", str(e))
    url = a.url or os.environ.get("SPARROW_URL")
    if url:
        try:
            with _connect(argparse.Namespace(url=url, model=None)) as r:
                h = r.health()
                line(h.get("status") == "ok", "server health", f"{r.url} serves {h.get('model', 'an unnamed model')}")
                r.choose("User: hello", "What is this?", {"greeting": "says hello", "order": "buys something"})
                line(True, "server answers", "POST /v1/systemone works")
        except (SparrowError, ValueError) as e:
            line(False, "server", str(e))
    for extra, module in EXTRAS.items():
        try:
            found = importlib.util.find_spec(module) is not None
        except ModuleNotFoundError:
            found = False
        line(True if found else None, f"extra {extra}",
             "installed" if found else f"not installed; optional: pip install 'sparrow-decider[{extra}]'")
    if a.json:
        print(json.dumps({"ok": not failed, "checks": report}, indent=1))
        return int(failed)
    print("\nSomething is wrong: see the FAIL lines." if failed else "\nAll required checks passed.")
    return int(failed)


def _serve(a) -> int:
    from .server import make_server
    if a.url:
        raise ValueError("serve runs a local model; it cannot take --url")
    # Not $SPARROW_URL: serving always means a model in this process.
    from . import Decider
    d = Decider.load(a.model)
    try:
        srv = make_server(d, a.host, a.port, allow_hosts=a.allow_host)
    except (OSError, OverflowError) as e:
        raise ValueError(f"cannot listen on {a.host}:{a.port}: {e}. Try another --port.") from None
    print(f"sparrow-decider {__version__} ({d.name}) on http://{a.host}:{srv.server_port}/v1/systemone", file=sys.stderr,
          flush=True)
    if a.host not in ("127.0.0.1", "localhost", "::1"):
        print("warning: no authentication and no TLS; anyone who can reach this address can use it", file=sys.stderr)
    with srv:
        srv.serve_forever()
    return 0


def _mcp(a) -> int:
    try:
        from .integrations.mcp import make_server
    except ModuleNotFoundError as e:
        if (e.name or "").split(".")[0] != "mcp":
            raise
        raise ValueError("the MCP server needs an extra: pip install 'sparrow-decider[mcp]'") from None
    make_server(_connect(a)).run()
    return 0


def _models(a) -> int:
    print(json.dumps(available_models()) if a.json else "\n".join(available_models()))
    return 0


def main(argv=None) -> int:
    try:
        try:
            a = _parser().parse_args(argv)
        except SystemExit:  # --help and --version print, then exit
            sys.stdout.flush()
            raise
        try:
            code = {"ask": _ask, "demo": _demo, "doctor": _doctor, "serve": _serve, "mcp": _mcp, "models": _models}[a.cmd](a)
        except (SparrowError, ValueError, FileNotFoundError) as e:
            print(f"sparrow-decider: {e}", file=sys.stderr)
            code = 2
        sys.stdout.flush()
        return code
    except BrokenPipeError:
        # The reader (head, less) closed the pipe. Point stdout at /dev/null so the interpreter's
        # own flush at exit stays quiet, and exit as a program stopped by SIGPIPE would.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 141
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
