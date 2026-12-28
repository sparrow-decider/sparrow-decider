"""The sparrow-decider command: ask, demo, bench, eval, tune, sort, doctor, serve, mcp and models."""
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

from . import THREAD_VARS, SparrowError, __version__, _search_dirs, _stems, add_model, available_models, connect, decide
from .client import is_url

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


VERBS = ("ask", "demo", "bench", "eval", "tune", "sort", "doctor", "serve", "mcp", "models")
EXAMPLES = {
    "ask": """examples:
  sparrow-decider ask "I was charged twice" --choice "Which team?" -o "billing=charges, refunds" -o "travel=flights, hotels"
  sparrow-decider ask "The site is down for everyone" --score "How urgent is this?" -o "can wait" -o "today" -o "right now"
  cat message.txt | sparrow-decider ask - --choice "Which team?" -o "billing=charges, refunds" -o "travel=flights, hotels" --url http://127.0.0.1:8000
  sparrow-decider ask "I was charged twice" --question "Which team?" --options answers.txt
--question is another name for --choice, and --options FILE reads the answers from a file, as in eval,
tune and sort: a JSON object {"name": "description"} or one name=description on each line.
--yes-no "Is the user upset?" asks a yes/no question. These models are weak at yes/no: describe two
answers with --choice when you can.
The answer is printed as JSON. "unsure" is true when the top answer is below the default cut-off:
0.70 for yes/no and for two answers, 0.60 for three, 0.55 for four, towards 0.40 for many. In
Python that is when choose() returns value=None; .best still holds the top answer.
The cut-off reads the top value under "probabilities". "confidence" is that value on another scale,
0 at chance and 1 at certainty, as Strands Decider's contract has it; no cut-off reads it.
--method lookup is experimental, and its cut-off is 0.90: see sparrow-decider sort --help.""",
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
If your columns have other names, say which: --text-column body --label-column bucket. Lines that
start with # above the header row are skipped.
With no -o and no --options, the answers are the labels themselves, as names only. The model
matches words, so a short description of each answer usually helps. --options FILE is a JSON
object {"name": "description"} or one name=description on each line.

It prints how many rows are right when the model always answers; for each cut-off, how many rows
it answers and how many of those are right; the wrong answers at a probability of 0.70 or more;
and, from 40 labelled rows on, a word-count classifier's count on rows held apart, beside the
model's count on the same rows. Nothing is sent anywhere and nothing more is installed.

With fewer than 40 labelled rows the report is reduced. Left out: the word-count classifier and
the table of all arms, because one row in four held apart would be under 10 rows, too few to
tell two methods apart. In their place each row is scored by the lookup with the other rows as
examples (leave-one-out), beside the model and the lookup with no labels.

Your own split: sparrow-decider eval examples.csv --test test.csv
The arms that use labels learn from every row of examples.csv, every arm is scored on every row
of test.csv, and nothing is held apart, whatever the number of rows. sparrow-decider tune takes
the same two files, so a tuned model can be put beside the table on the same test rows.

Rows that fit no answer: sparrow-decider eval tickets.csv --off-topic off-topic.csv
A label must be one of the answers, so rows that should get none (out of scope, hand over) go in
a file of their own with a text column. The report counts how many of them come back sure at
each cut-off. The other tables cannot see such rows.

It also prints an experimental lookup beside the model: the answer whose description is nearest
to the text in the model file's own embedding table, with no training, and the same lookup with
the labelled rows as examples. The report ends with every arm on the held-apart rows, which was
best, and the smallest arm within 2 points of it. That is a prompt to look, not a guarantee. If
you have installed model2vec yourself and its potion-base-8M table is already on this computer, a
lookup in that table is one more row; those are someone else's embeddings, and eval fetches nothing.""",
    "sort": """examples:
  sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv
  sparrow-decider sort inbox.csv -o "billing=charges, refunds, invoices" -o "shipping=parcels, delivery" --out sorted.csv
  sparrow-decider sort inbox.csv --model desk-v1 --out sorted.csv --cutoff 0.8
  sparrow-decider sort inbox.csv --options answers.txt --text-column body --out - > sorted.csv

FILE is a CSV file with a header row and a column called text (or message); --text-column NAME
names another. It needs no label column. --out is the same file with three columns added:
  answer        the model's top answer for the row
  probability   the probability of that answer, 0 to 1
  unsure        yes when the probability is below the cut-off: leave these rows to a person
The rows stay in the order of the file, so sort or filter on the new columns in a spreadsheet.
Every other column is kept as it is. A row with no text gets no answer and unsure = yes.

The answers come from -o or --options FILE, as in eval. A model saved by sparrow-decider tune
carries its question and its answers: --model NAME needs neither. Without --cutoff, the cut-off
is the default for the number of answers (0.70 for two, 0.60 for three, 0.55 for four, towards
0.40 for many). Run sparrow-decider eval on labelled rows first, to see what a cut-off gives you.

It prints how many rows it answered and how many it left for a person. An existing --out file
is kept unless you pass --overwrite. Nothing is sent anywhere.

If a row has more cells than the header row, its extra cells are kept under columns with no
name, so the new columns line up, and the summary counts such rows. The sorted file keeps the
line endings and the byte-order mark of FILE. Past 5,000 rows a progress line goes to stderr.

Do not add a described "other", "escalate" or "none of these" answer to catch rows that fit
nothing: no words describe "everything else", and in our trial on made-up requests it made
results worse. Leave it out and use the cut-off: unsure = yes is the nearest thing to a "none of
these" that you get. It is not a reliable one, least of all with a tuned model.

With a few labelled rows and no training (EXPERIMENTAL):
  sparrow-decider sort inbox.csv --examples labelled.csv --out sorted.csv
  sparrow-decider sort inbox.csv --examples labelled.csv --options answers.txt --out sorted.csv
  sparrow-decider sort inbox.csv --examples labelled.csv --cutoff from-examples --out sorted.csv
--examples LABELLED.csv is a CSV file with the columns text and label. Its rows become examples
of each answer; nothing is trained and no file is saved. With no -o and no --options the
answers are its labels; descriptions usually help as well. This does not run the model: it is
a lookup in the model file's own embedding table (--method lookup, which also works with no
examples), and its probabilities follow another rule. So its cut-off is 0.90, not the default
above. Measured on two tasks from one public set, with 2 to 25 example rows per answer: rows at
or above 0.90 were right 92 to 98% of the time in each of 40 runs, which on average was 15 to
24% of rows with 60 answers and 32 to 42% with 18; in an independent check one draw of 20 gave
89.4%. With the model's default cut-off the rows the lookup answered were right only 75 to 83%
of the time. 0.90 does not mean 90% on your rows.
--cutoff from-examples sets the cut-off from the examples by leaving each one out. It needs 10
or more example rows for every answer and falls back to 0.90 otherwise; the summary says how the
cut-off was set, and warns when it is under 0.90: there the share right can fall under 90%. With 2 to 5 rows per answer the lookup was level with sparrow-decider tune on
those two tasks; from 10 rows per answer tuning was ahead. sparrow-decider eval scores both on
your rows.""",
    "tune": """examples:
  sparrow-decider tune tickets.csv --out desk-v1
  sparrow-decider tune tickets.csv --out desk-v1 --options answers.json --question "Which team?"
  sparrow-decider tune tickets.csv --out ./models/desk-v1.sparrow --overwrite --json

FILE is the same CSV as for eval: a header row, then the columns text and label (or the ones
named by --text-column and --label-column). It needs at least 40 labelled rows; 200 or more is
better. One row in four is held apart. The model is tuned on the others, in numpy, on this
computer. The report gives the right answers on the held-apart rows before and after tuning,
beside a word-count classifier that learned from the same rows, and it says so when that
classifier is ahead.

Your own split: sparrow-decider tune examples.csv --test test.csv --out desk-v1
tunes on every row of examples.csv (still 40 or more) and reports on the rows of test.csv.

Warning: a tuned model is MORE sure on text unlike its training rows, so its unsure mark is not
a reliable "none of these". Test that: --off-topic off-topic.csv, a CSV file with a text column
of rows that fit no answer, counts how many come back sure before and after tuning.

How long it takes: six passes over the rows, and a line on stderr after each (--quiet turns
them off). 535 rows with 11 answers took 13 to 17 seconds in a container on a laptop; expect
seconds for a hundred rows and minutes for thousands. The command limits the maths library to
one thread, which is the quickest setting for these small matrices; set OPENBLAS_NUM_THREADS
or OMP_NUM_THREADS yourself to choose another.

--out NAME saves the tuned model where models are found by name, so that --model NAME and
choose(..., model="NAME") load it: ~/.cache/sparrow-decider of the user who runs the command, or
the first folder in $SPARROW_MODELS. A path saves it there instead. The saved model learned from
the rows that were not held apart, three in four; the held-apart rows are not in it.
sparrow-decider sort FILE.csv --model NAME --out sorted.csv then sorts new rows with it. The tuned model answers one
question with one list of answers: the ones it was tuned on, and it warns when it is asked
anything else. nano-general (the default) and micro-general can be tuned; nano-robot, tiny and
small cannot.""",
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
  sparrow-decider serve --access-log                  one line on stderr for each request
It keeps this terminal busy: ask from a second one, and stop it with Ctrl+C.

Routes:
  POST /v1/systemone   ask; the body is {"state": ..., "questions": {...}}
  GET  /health         {"status": "ok", "model": ..., "version": ...}: use it as the health check
  GET  /metrics        requests by status and seconds spent, since the start (Prometheus text)
  GET  /v1/packs       always empty: this server loads no packs
Models are found by name in the package, then in ~/.cache/sparrow-decider of the user who runs the
server, or in the folders of $SPARROW_MODELS when that is set: a service account needs one of the two.
Without --access-log the server prints its start line and nothing more. The log line holds the
time, the client address, the method, the path, the status, the bytes sent and the milliseconds;
never the text that was sent or the answer.
How to run it as a service: docs/guides/run-as-a-service.md in the repository.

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


def flags_of(parser: argparse.ArgumentParser) -> list[str]:
    """The flags a command lists in its help, long names first."""
    out = []
    for action in parser._actions:
        if action.help is not argparse.SUPPRESS and not isinstance(action, argparse._HelpAction):
            out += sorted(action.option_strings, key=lambda f: (not f.startswith("--"), f))
    return out


def unknown_flags(given: list[str], verbs: dict) -> list[str]:
    """The arguments that look like flags and are no flag of the command, nor the start of one."""
    verb = next((a for a in given if a in verbs), None)
    known = {f for p in (verbs.get(None), verbs.get(verb)) if p is not None for a in p._actions for f in a.option_strings}
    out = []
    for token in given:
        if token == "--":
            break
        flag = token.split("=", 1)[0]
        if not flag.startswith("-") or flag == "-" or re.fullmatch(r"-\d[\d.]*", flag) or flag in known:
            continue
        if flag.startswith("--") and any(k.startswith(flag) for k in known):       # argparse reads --quest as --question
            continue
        if not flag.startswith("--") and flag[:2] in known:                          # -oNAME: a short flag with its value attached
            continue
        out.append(token)
    return out


def flag_hint(given: list[str], unknown: list[str], verbs: dict) -> str:
    """What to say after a flag that the command does not have: the nearest flag it does have, the command the
    flag belongs to when there is one, and every flag when nothing is close."""
    verb = next((a for a in given if a in verbs), None)
    parser = verbs.get(verb) or verbs.get(None)
    if parser is None:
        return ""
    flags, what = flags_of(parser), f"sparrow-decider {verb}" if verb else "sparrow-decider"
    out = []
    for token in unknown:
        if not token.startswith("-") or token == "-" or re.fullmatch(r"-\d[\d.]*", token):
            continue
        token = token.split("=", 1)[0]
        near = difflib.get_close_matches(token, flags, 1, 0.0)
        if not near:
            continue
        close = difflib.SequenceMatcher(None, token, near[0]).ratio() >= 0.6
        home = [v for v, p in verbs.items() if v and v != verb and token in flags_of(p)]
        hint = f"{what} has no flag {token}. "
        if home:
            hint += f"{token} is a flag of sparrow-decider {' and '.join(home)}. "
        hint += f"Did you mean {near[0]}?" if close and not home else f"Its nearest flag is {near[0]}."
        if not close and not home:
            hint += f" The flags of {what} are: {', '.join(f for f in flags if f.startswith('--'))}."
        out.append(hint)
    return " ".join(out)


class _Once(argparse.Action):
    """A flag with two names that may be given once: the second time is refused, not silently taken."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error(f"{' and '.join(self.option_strings)} are the same flag: give the question once")
        setattr(namespace, self.dest, values)


class _Parser(argparse.ArgumentParser):
    """Names the closest verb after a typo, and the nearest flag after a flag the command does not have."""

    given: list[str] = []          # the arguments of this run, set by _main
    verbs: dict = {}               # verb -> its parser; None -> the top one

    def error(self, message: str):
        wrong = re.search(r"invalid choice: '([^']*)'", message)
        close = difflib.get_close_matches(wrong[1], VERBS, 1, 0.5) if wrong and "meant" not in message else []
        message += f". Did you mean {close[0]!r}?" if close else ""
        hint = flag_hint(_Parser.given, unknown_flags(_Parser.given, _Parser.verbs), _Parser.verbs)
        super().error(message + (f". {hint}" if hint else ""))


def _parser() -> argparse.ArgumentParser:
    ap = _Parser(prog="sparrow-decider", description="Small decision models: yes/no, pick one, score.",
                 epilog="New here? Run: sparrow-decider demo\n\n"
                        "An answer can be unsure. There is a default cut-off even when you set none: 0.70 for yes/no and\n"
                        "for two answers, 0.60 for three, 0.55 for four, towards 0.40 for many. Below it the JSON says\n"
                        '"unsure": true, and in Python r.value is None while r.best still holds the top answer.',
                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"sparrow-decider {__version__}")

    def where(p, default):  # accepted before or after the subcommand
        g = p.add_mutually_exclusive_group()
        g.add_argument("--model", default=default, help="model name (e.g. nano-robot, or one saved by tune) or .sparrow file")
        g.add_argument("--url", default=default, help="ask a server instead, e.g. http://127.0.0.1:8000 "
                                                      "(API key: $SPARROW_API_KEY)")

    where(ap, None)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="{ask,demo,bench,eval,tune,sort,doctor,serve,mcp,models}")
    _Parser.verbs = {None: ap}

    def verb(name, text):
        p = sub.add_parser(name, help=text, description=text[0].upper() + text[1:] + ".", epilog=EXAMPLES[name],
                           formatter_class=argparse.RawDescriptionHelpFormatter)
        _Parser.verbs[name] = p
        return p

    a = verb("ask", "answer one question about a state")
    where(a, argparse.SUPPRESS)
    a.add_argument("state", help="the text to decide about, or - to read it from stdin")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--noul", "--yes-no", dest="noul", metavar="QUESTION", help="a yes/no question")
    g.add_argument("--choice", "--question", dest="choice", metavar="QUESTION", action=_Once,
                   help="pick one of the -o options; --question is the same flag, as eval, tune and sort call it")
    g.add_argument("--score", metavar="QUESTION", help="rate on the -o levels, lowest first")
    a.add_argument("--option", "-o", action="append", default=[], help="name=description (choice) or level text (score)")
    a.add_argument("--options", metavar="FILE", help='the answers of a --choice question from a file: a JSON object '
                                                     '{"name": "description"}, or one name=description on each line')
    a.add_argument("--method", choices=["lookup"], help="EXPERIMENTAL, for --choice: lookup in the model file's own embedding "
                                                        "table; the model is not run")
    a.add_argument("--json", action="store_true", help="accepted for symmetry: the answer is always JSON")
    where(verb("demo", "three example decisions, with the code that makes them"), argparse.SUPPRESS)
    def here(p):  # a command that runs a model in this process: --url is taken so that it can be refused in plain words
        p.add_argument("--model", default=argparse.SUPPRESS, help="model name (e.g. micro-general, or one saved by tune) or .sparrow file")
        p.add_argument("--url", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    b = verb("bench", "time one decision on this machine and score 600 test requests")
    here(b)
    b.add_argument("--picks", type=int, default=None, metavar="N",
                   help="decisions to time (default 2000; 300 for a model that takes over 5 ms)")
    b.add_argument("--skip-accuracy", action="store_true", help="time only; leave out the 600 test requests")
    b.add_argument("--json", action="store_true", help="print the report as JSON")

    def rows_and_answers(p, columns):
        p.add_argument("file", metavar="FILE.csv", help=f"a CSV file with a header row and {columns}")
        p.add_argument("--option", "-o", action="append", default=[], metavar="NAME=DESCRIPTION",
                       help="one answer and a short description of it; give it once for each answer")
        p.add_argument("--options", metavar="FILE", help='the answers from a file: a JSON object {"name": "description"}, '
                                                         "or one name=description on each line")
        p.add_argument("--question", "--choice", dest="question", metavar="TEXT",
                       help='the question asked about each row (default: "Which answer fits this message?"); --choice is the '
                            "same flag, as ask calls it")
        p.add_argument("--text-column", metavar="NAME", help="the column that holds the text, when it is not called text or message")

    def labelled(p):
        rows_and_answers(p, "the columns text and label")
        p.add_argument("--label-column", metavar="NAME", help="the column that holds the right answer, when it is not called label or team")
        p.add_argument("--seed", type=int, default=0, help="which rows are held apart (default 0); the same seed holds the same rows")
        p.add_argument("--off-topic", metavar="FILE.csv", help="a CSV file with a text column whose rows fit NO answer (out of scope, "
                       "hand over): the report then counts how many of them come back sure at each cut-off")
        p.add_argument("--json", action="store_true", help="print the report as JSON")

    e = verb("eval", "score a model on your own labelled rows, with coverage beside accuracy")
    where(e, argparse.SUPPRESS)
    labelled(e)
    e.add_argument("--test", metavar="TEST.csv", help="your own split: score on the rows of this file, and let the arms that use "
                                                       "labels learn from all rows of FILE.csv; no rows are held apart")
    e.add_argument("--cutoff", type=float, action="append", metavar="P",
                   help="a cut-off to report, 0 to 1; may be given several times (default: 0.5, 0.7, 0.9 and the default cut-off)")
    t = verb("tune", "tune a model on your own labelled rows and save it under a name")
    here(t)
    labelled(t)
    t.add_argument("--test", metavar="TEST.csv", help="your own split: tune on every row of FILE.csv and report on the rows of "
                                                       "this file; no rows are held apart")
    t.add_argument("--quiet", action="store_true", help="no progress lines on stderr")
    t.add_argument("--out", required=True, metavar="NAME", help="the name to save the tuned model under, or a path to a .sparrow file")
    t.add_argument("--overwrite", action="store_true", help="replace a tuned model that is already at --out")
    o = verb("sort", "sort the rows of an unlabelled CSV file: add each row's answer, its probability and whether it is unsure")
    where(o, argparse.SUPPRESS)
    rows_and_answers(o, "a column called text; no labels are needed")
    o.add_argument("--out", required=True, metavar="FILE.csv", help="where to write the sorted file; - writes it to the terminal")
    o.add_argument("--overwrite", action="store_true", help="replace a file that is already at --out")
    o.add_argument("--cutoff", metavar="P", help="below this probability a row is marked unsure, 0 to 1 (default: the default "
                                                 "cut-off for the number of answers; 0.90 with --examples or --method lookup). "
                                                 "With --examples, the words from-examples set it from the example rows")
    o.add_argument("--method", choices=["lookup"], help="EXPERIMENTAL: lookup in the model file's own embedding table; the "
                                                        "model is not run")
    o.add_argument("--examples", metavar="LABELLED.csv", help="EXPERIMENTAL: a CSV file with the columns text and label, whose rows "
                                                              "become examples of each answer; no training step. It selects "
                                                              "--method lookup")
    o.add_argument("--json", action="store_true", help="print the summary as JSON")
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
    s.add_argument("--access-log", action="store_true",
                   help="print one line on stderr for each request: time, client address, method, path, status, bytes, milliseconds")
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
        if not is_url(a.url):
            raise ValueError(f"--url takes a server address that starts with http:// or https://, such as "
                             f"http://127.0.0.1:8000; got {a.url!r}. A model name or file goes to --model")
        key = os.environ.get("SPARROW_API_KEY")
        return connect(a.url, **({"api_key": key} if key else {}))
    return connect(a.model)


def _ask(a) -> int:
    state = sys.stdin.read() if a.state == "-" else a.state
    if "\\n" in state and "\n" not in state:
        print("note: the state holds a literal \\n, not a line break. In bash and zsh write $'line 1\\nline 2', "
              "or pipe the text in and pass - as the state.", file=sys.stderr)
    flag, question = next((f, v) for f, v in (("--yes-no", a.noul), ("--choice", a.choice), ("--score", a.score)) if v is not None)
    if not question.strip():
        example = "Is the user upset?" if flag == "--yes-no" else "Which team should handle this?"
        raise ValueError(f'{flag} needs a question, such as {flag} "{example}"; it got an empty one')
    if a.noul is not None:
        if a.option or a.options:
            flag_given = "--options FILE is for --choice" if a.options and not a.option else "-o is for --choice and --score"
            raise ValueError(f"{flag_given}; a yes/no question takes no options")
        q = {"type": "noul", "instructions": a.noul}
    elif a.choice is not None and a.options:
        from .evaluate import read_options
        q = {"type": "choice", "instructions": a.choice, "criteria": read_options(a.option, a.options)}
        if len(q["criteria"]) < 2:
            raise ValueError(f"--choice needs at least two options, and {a.options} holds {len(q['criteria'])}")
    elif a.choice is not None:
        pairs = [o.split("=", 1) if "=" in o else (o, "") for o in a.option]
        names = [n.strip() for n, _ in pairs]
        if "" in names:
            raise ValueError('an option needs a name before the = sign: -o "name=description"')
        twice = sorted({n for n in names if names.count(n) > 1})
        if twice:
            raise ValueError(f"the option {twice[0]!r} is given twice; give each option its own name")
        q = {"type": "choice", "instructions": a.choice, "criteria": dict(pairs)}
        if len(q["criteria"]) < 2:
            raise ValueError('--choice needs at least two options: -o "name=description" -o "name=description"')
    else:
        if a.options:
            raise ValueError('--options FILE holds the answers of a --choice question; give --score its levels with -o, '
                             'lowest first: -o "can wait" -o "today" -o "now"')
        q = {"type": "score", "instructions": a.score, "criteria": a.option}
        if len(a.option) < 2:
            raise ValueError('--score needs 2-10 levels, lowest first: -o "can wait" -o "today" -o "now"')
    if a.method and a.choice is None:
        raise ValueError("--method lookup is for a --choice question")
    with _connect(a) as d:
        t = time.perf_counter()
        if a.method:
            ans = d._other_method(a.method, state, q["instructions"], q["criteria"], None)
        else:
            ans = d.ask(state, {"q": q})["q"]
        ms = (time.perf_counter() - t) * 1000
    extra, cut = {}, None
    if a.method:
        from .lookup import CUTOFF as cut                  # the lookup's own cut-off, not the default for the number of answers
        extra = {"method": a.method, "experimental": True, "cutoff": cut}
    print(json.dumps({**ans, "unsure": decide(ans, cut).unsure, "latency_ms": round(ms, 2), **extra}, indent=1))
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


def _sort(a) -> int:
    from .sorting import main as sort
    return sort(a)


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
    limits = [f"{v}={os.environ[v]}" for v in THREAD_VARS if os.environ.get(v)]
    line(True if limits else None, "maths threads",
         ", ".join(limits) if limits else f"no limit set, {os.cpu_count()} cores; optional: the two larger models (tiny, small) "
         "can be much slower with many threads, so set OPENBLAS_NUM_THREADS=1 for them. eval, tune, serve and bench set it themselves")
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
             ("installed" if found else f"not installed; optional: pip install 'sparrow-decider[{extra}]'")
             + ("; the regex package, for exact letter and digit classes in the tokenizer of tiny and small. nano and micro "
                "do not use it" if extra == "fast" else ""))
    if a.json:
        print(json.dumps({"ok": not failed, "checks": report}, indent=1))
        return int(failed)
    print("\nSomething is wrong: see the FAIL lines." if failed else "\nAll required checks passed.")
    return int(failed)


class _Stopped(BaseException):
    """SIGTERM arrived while serving."""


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
        srv = make_server(d, host, a.port, allow_hosts=a.allow_host, access_log=a.access_log)
    except (OSError, OverflowError) as e:
        used = isinstance(e, OSError) and e.errno == errno.EADDRINUSE
        hint = ("Try another --port." if used or isinstance(e, OverflowError) else
                "Check --host: use an address of this computer, such as 127.0.0.1, ::1 or 0.0.0.0.")
        raise ValueError(f"cannot listen on {url_host(host)}:{a.port}: {e}. {hint}") from None
    print(f"sparrow-decider {__version__} ({d.name}) on http://{url_host(host)}:{srv.server_port}/v1/systemone", file=sys.stderr,
          flush=True)
    if not _is_loopback(host.lower()):
        print("warning: no sign-in and no TLS; anyone who can reach this address can use the model", file=sys.stderr)
    import signal
    import threading

    def stop(signum, frame):
        raise _Stopped
    # Process 1 of a container gets no default action for SIGTERM, so `docker stop` and a Kubernetes pod
    # ending would wait for the kill. With a handler the server stops at once there too.
    handled = os.name == "posix" and threading.current_thread() is threading.main_thread()
    before = signal.signal(signal.SIGTERM, stop) if handled else None
    try:
        with srv:
            srv.serve_forever()
    except _Stopped:
        sys.stderr.flush()
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        os.kill(os.getpid(), signal.SIGTERM)      # end as a program stopped by SIGTERM does: systemd counts that as a clean stop
        return 143                                # only process 1 gets here; 143 is what a shell reports for SIGTERM
    finally:
        if handled and signal.getsignal(signal.SIGTERM) is stop:
            signal.signal(signal.SIGTERM, before)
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


ONE_THREAD = ("eval", "tune", "sort", "serve")     # many small matrix products; bench does the same in its own way


def one_thread_env(cmd: str, env) -> dict | None:
    """The environment to start `cmd` again in, with the maths library limited to one thread; None when the
    command needs no limit or the user has set one. numpy reads these when it loads, so a new process is the
    only way. Measured in a container with 14 cores: tune on 535 rows took 13 to 17 s with one thread and
    3 min 20 s with the default, and one tiny-general answer 47 ms against 485 ms."""
    if cmd not in ONE_THREAD or any(env.get(v) for v in THREAD_VARS):
        return None
    return {**env, **dict.fromkeys(THREAD_VARS, "1")}


def _again(env: dict) -> int:
    """Start this command again in `env`, as it was started: the same program name, the same interpreter
    flags, the same arguments. On POSIX the new program takes this one's place, so the process id, the
    terminal and the signals stay the same; a service manager sees one process, and `ps`, `pgrep` and
    `systemctl status` show `sparrow-decider serve ...` as before the restart."""
    orig = list(getattr(sys, "orig_argv", None) or [sys.executable, *sys.argv])
    script = sys.argv[0] if sys.argv else ""
    # Started as the installed `sparrow-decider` script: start that file itself, so the kernel names the
    # process after it. Otherwise (python -m sparrow_decider, with or without flags) repeat the first command.
    as_script = (os.name == "posix" and len(orig) > 1 and script and os.path.isfile(script) and os.access(script, os.X_OK)
                 and os.path.abspath(orig[1]) == os.path.abspath(script) and orig[2:] == sys.argv[1:])
    sys.stdout.flush()
    sys.stderr.flush()
    if as_script:
        os.execve(script, [script, *sys.argv[1:]], env)
    args = [sys.executable, *orig[1:]]
    if os.name == "posix":
        os.execve(sys.executable, args, env)
    import subprocess
    return subprocess.run(args, env=env).returncode


def main(argv=None) -> int:
    """Run one command and return its exit code. argv None reads sys.argv. A program may call this: it runs in
    the caller's process and returns to it. Only the installed command and `python -m sparrow_decider`, which
    call command(), start themselves again to limit the maths threads."""
    return _main(argv, restart=False)


def command() -> int:
    """The `sparrow-decider` command and `python -m sparrow_decider`. The same as main(), and eval, tune and
    serve start themselves again once with one maths thread unless a thread limit is already set."""
    return _main(None, restart=True)


def _main(argv, restart: bool) -> int:
    if argv is None:                # the command line, not a test or a program calling main([...])
        warnings.formatwarning = _note
    try:
        _Parser.given = list(sys.argv[1:] if argv is None else argv)
        try:
            a = _parser().parse_args(argv)
        except SystemExit:  # --help and --version print, then exit
            sys.stdout.flush()
            raise
        env = one_thread_env(a.cmd, os.environ) if restart and sys.executable else None
        if env:
            return _again(env)
        try:
            code = {"ask": _ask, "demo": _demo, "bench": _bench, "eval": _eval, "tune": _tune, "sort": _sort, "doctor": _doctor, "serve": _serve, "mcp": _mcp, "models": _models}[a.cmd](a)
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
    sys.exit(command())
