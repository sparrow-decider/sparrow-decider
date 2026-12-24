"""The sparrow-decider command: ask, demo, bench, eval, tune, doctor, serve, mcp and models."""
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
import warnings
import zipfile

from . import SparrowError, __version__, _search_dirs, _stems, add_model, available_models, connect, decide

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


VERBS = ("ask", "demo", "bench", "eval", "tune", "doctor", "serve", "mcp", "models")
EXAMPLES = {
    "ask": """examples:
  sparrow-decider ask "I was charged twice" --choice "Which team?" -o "billing=charges, refunds" -o "travel=flights, hotels"
  sparrow-decider ask "The site is down for everyone" --score "How urgent is this?" -o "can wait" -o "today" -o "right now"
  cat message.txt | sparrow-decider ask - --yes-no "Is this about a refund?" --url http://127.0.0.1:8000
The answer is printed as JSON. "unsure" is true when the top answer is below the default cut-off:
0.70 for yes/no and for two answers, 0.60 for three, 0.55 for four, towards 0.40 for many. In
Python that is when choose() returns value=None; .best still holds the top answer.""",
    "demo": """examples:
  sparrow-decider demo
  sparrow-decider demo --url http://127.0.0.1:8000""",
    "bench": """examples:
  sparrow-decider bench
  sparrow-decider bench --json
  sparrow-decider bench --model nano-robot --skip-accuracy
It uses one thread and no network, and takes well under a minute for the included models.
The times it prints describe this machine. They are not the published results.""",
    "eval": """examples:
  sparrow-decider eval tickets.csv
  sparrow-decider eval tickets.csv -o "billing=charges, refunds, invoices" -o "shipping=parcels, delivery"
  sparrow-decider eval tickets.csv --options answers.json --question "Which team should handle this?"
  sparrow-decider eval new-tickets.csv --model desk-v1 --json

FILE is a CSV file with a header row and two columns, text and label:
  text,label
  "I was charged twice for one order",billing
  "Where is my parcel?",shipping
With no -o and no --options, the answers are the labels themselves, as names only. The model
matches words, so a short description of each answer usually helps. --options FILE is a JSON
object {"name": "description"} or one name=description on each line.

It prints how many rows are right when the model always answers; for each cut-off, how many rows
it answers and how many of those are right; the wrong answers at a probability of 0.70 or more;
and, from 40 labelled rows on, a word-count classifier's count on rows held apart, beside the
model's count on the same rows. Nothing is sent anywhere and nothing more is installed.""",
    "tune": """examples:
  sparrow-decider tune tickets.csv --out desk-v1
  sparrow-decider tune tickets.csv --out desk-v1 --options answers.json --question "Which team?"
  sparrow-decider tune tickets.csv --out ./models/desk-v1.sparrow --overwrite --json

FILE is the same CSV as for eval: a header row, then the columns text and label. It needs at
least 40 labelled rows; 200 or more is better. One row in four is held apart. The model is tuned
on the others, in numpy, on this computer. The report gives the right answers on the held-apart
rows before and after tuning, beside a word-count classifier that learned from the same rows,
and it says so when that classifier is ahead.

--out NAME saves the tuned model where models are found by name, so that --model NAME and
choose(..., model="NAME") load it. A path saves it there instead. The tuned model answers one
question with one list of answers: the ones it was tuned on. nano-general (the default) and
micro-general can be tuned; nano-robot, tiny and small cannot.""",
    "doctor": """examples:
  sparrow-decider doctor
  sparrow-decider doctor --url http://127.0.0.1:8000
  sparrow-decider doctor --json
The exit code is 1 when a check fails.""",
    "serve": """examples:
  sparrow-decider serve
  sparrow-decider serve --model nano-robot --port 8010
  sparrow-decider serve --host ::1                    this computer only, over IPv6
  sparrow-decider serve --host 0.0.0.0 --allow-host desk.example.com
It keeps this terminal busy: ask from a second one, and stop it with Ctrl+C.

The server has no sign-in and no TLS. With the default --host, only programs on this computer
can reach it. With --host 0.0.0.0 (or :: for IPv6) it listens on every network interface: anyone
who can reach this computer on that port can ask the model and read its answers, and the server
answers to any host name unless you give --allow-host. Use that only on a network you trust, or
put a proxy with sign-in and TLS in front.""",
    "mcp": """examples:
  sparrow-decider mcp
  sparrow-decider mcp --url http://127.0.0.1:8000""",
    "models": """examples:
  sparrow-decider models
  sparrow-decider models --json
  sparrow-decider models --add ~/Downloads/sparrow-micro-general-v1.1.sparrow
--add checks the file and copies it to ~/.cache/sparrow-decider (or the first folder in
$SPARROW_MODELS), so that it loads by name. An interrupted copy leaves no model behind.""",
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
        g.add_argument("--model", default=default, help="model name (e.g. nano-robot, or one saved by tune) or .sparrow file")
        g.add_argument("--url", default=default, help="ask a server instead, e.g. http://127.0.0.1:8000 "
                                                      "(API key: $SPARROW_API_KEY)")

    where(ap, None)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="{ask,demo,bench,eval,tune,doctor,serve,mcp,models}")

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
    b = verb("bench", "time one decision on this machine and score 600 test requests")
    where(b, argparse.SUPPRESS)
    b.add_argument("--picks", type=int, default=None, metavar="N",
                   help="decisions to time (default 2000; 300 for a model that takes over 5 ms)")
    b.add_argument("--skip-accuracy", action="store_true", help="time only; leave out the 600 test requests")
    b.add_argument("--json", action="store_true", help="print the report as JSON")

    def labelled(p):
        p.add_argument("file", metavar="FILE.csv", help="a CSV file with a header row and the columns text and label")
        p.add_argument("--option", "-o", action="append", default=[], metavar="NAME=DESCRIPTION",
                       help="one answer and a short description of it; give it once for each answer")
        p.add_argument("--options", metavar="FILE", help='the answers from a file: a JSON object {"name": "description"}, '
                                                         "or one name=description on each line")
        p.add_argument("--question", metavar="TEXT", help='the question asked about each row (default: "Which answer fits this message?")')
        p.add_argument("--seed", type=int, default=0, help="which rows are held apart (default 0); the same seed holds the same rows")
        p.add_argument("--json", action="store_true", help="print the report as JSON")

    e = verb("eval", "score a model on your own labelled rows, with coverage beside accuracy")
    where(e, argparse.SUPPRESS)
    labelled(e)
    e.add_argument("--cutoff", type=float, action="append", metavar="P",
                   help="a cut-off to report, 0 to 1; may be given several times (default: 0.5, 0.7, 0.9 and the default cut-off)")
    t = verb("tune", "tune a model on your own labelled rows and save it under a name")
    where(t, argparse.SUPPRESS)
    labelled(t)
    t.add_argument("--out", required=True, metavar="NAME", help="the name to save the tuned model under, or a path to a .sparrow file")
    t.add_argument("--overwrite", action="store_true", help="replace a tuned model that is already at --out")
    c = verb("doctor", "check the install, the models and, with --url, a server")
    where(c, argparse.SUPPRESS)
    c.add_argument("--json", action="store_true", help="print {ok, checks: [{status, check, detail}]}")
    s = verb("serve", "serve one local model at POST /v1/systemone")
    s.add_argument("--model", default=argparse.SUPPRESS, help="model name or .sparrow file")
    s.add_argument("--host", default="127.0.0.1", metavar="ADDRESS",
                   help="the address to listen on. Default 127.0.0.1: this computer only. ::1 is the same over IPv6. "
                        "0.0.0.0 (or ::) is every network interface, and there is no sign-in: anyone who can reach this "
                        "computer on the port can use the model")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--allow-host", action="append", default=[], metavar="NAME",
                   help="a host name or IP address this server also answers to, with no http://, port or path; without it a "
                        "server on 127.0.0.1 or ::1 answers only to that address and localhost. May be given several times")
    where(verb("mcp", "run an MCP server on stdio (needs the mcp extra)"), argparse.SUPPRESS)
    m = verb("models", "list the models available by name, or add one from a file")
    m.add_argument("--json", action="store_true", help="print a JSON list")
    m.add_argument("--add", metavar="FILE", help="check a .sparrow file and copy it to where models are found by name")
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
    print(r.best)                      # the top answer, sure or not

There is a default cut-off even when you pass none: 0.70 for two answers, 0.60 for three, 0.55
for four. Below it r.value is None. Set your own with min_probability.

These are very small models. They are useful for picking between described options in a known
domain, and weak at yes/no questions and general knowledge. Test them on your own cases:

    sparrow-decider eval your-rows.csv       # a CSV file with the columns text and label""")
    return 0


def _bench(a) -> int:
    from .bench import main as bench
    return bench(a)


def _eval(a) -> int:
    from .evaluate import main as evaluate
    return evaluate(a)


def _tune(a) -> int:
    from .tuning import main as tune
    return tune(a)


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
    for folder in _search_dirs():
        n = len(_stems(folder)) if os.path.isdir(folder) else None
        line(True if n else None, "model folder", f"{folder} ({'not there; optional' if n is None else f'{n} models'})")
        if n is not None:
            odd = sorted(f for f in os.listdir(folder) if f.endswith((".sparrow", ".part")) and f[:-8] not in _stems(folder))
            for f in odd[:5]:
                line(None, "not a model", f"{os.path.join(folder, f)}: a copy, a folder or an unfinished download; it is never loaded, "
                                          "and you can delete it")
            for stem in _stems(folder):
                try:
                    with zipfile.ZipFile(os.path.join(folder, stem + ".sparrow")) as z:
                        missing = {"config.json", "tokenizer.json", "model.npz"} - set(z.namelist())
                    if missing:
                        raise ValueError(f"no {sorted(missing)[0]} inside")
                except (OSError, ValueError, zipfile.BadZipFile) as e:
                    line(False, "model file", f"{os.path.join(folder, stem + '.sparrow')} is not a complete model ({e}). "
                                              "Delete it and fetch it again")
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
    import errno

    from .server import _is_loopback, _bare, make_server, url_host
    if a.url:
        raise ValueError("serve runs a local model; it cannot take --url")
    # Not $SPARROW_URL: serving always means a model in this process.
    from . import Decider
    d = Decider.load(a.model)
    host = _bare(a.host.strip())
    try:
        srv = make_server(d, host, a.port, allow_hosts=a.allow_host)
    except (OSError, OverflowError) as e:
        used = isinstance(e, OSError) and e.errno == errno.EADDRINUSE
        hint = ("Try another --port." if used or isinstance(e, OverflowError) else
                "Check --host: use an address of this computer, such as 127.0.0.1, ::1 or 0.0.0.0.")
        raise ValueError(f"cannot listen on {url_host(host)}:{a.port}: {e}. {hint}") from None
    print(f"sparrow-decider {__version__} ({d.name}) on http://{url_host(host)}:{srv.server_port}/v1/systemone", file=sys.stderr,
          flush=True)
    if not _is_loopback(host.lower()):
        print("warning: no sign-in and no TLS; anyone who can reach this address can use the model", file=sys.stderr)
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
    if a.add:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            path = add_model(os.path.expanduser(a.add))
        name = os.path.basename(path)[:-8]
        notes = [str(w.message) for w in caught]
        if a.json:
            print(json.dumps({"added": name, "path": path, "notes": notes}))
        else:
            print(f"{name} is at {path}\nUse it with: sparrow-decider ask ... --model {name}   or   connect({name!r})")
            for n in notes:
                print(f"note: {n}", file=sys.stderr)
        return 0
    print(json.dumps(available_models()) if a.json else "\n".join(available_models()))
    return 0


def _note(message, category, filename, lineno, line=None) -> str:
    return f"sparrow-decider: note: {message}\n"


def main(argv=None) -> int:
    if argv is None:                # the command itself, not a test or a program calling main([...])
        warnings.formatwarning = _note
    try:
        try:
            a = _parser().parse_args(argv)
        except SystemExit:  # --help and --version print, then exit
            sys.stdout.flush()
            raise
        try:
            code = {"ask": _ask, "demo": _demo, "bench": _bench, "eval": _eval, "tune": _tune, "doctor": _doctor, "serve": _serve, "mcp": _mcp, "models": _models}[a.cmd](a)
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
