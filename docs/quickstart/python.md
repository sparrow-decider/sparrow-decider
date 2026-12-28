# Quickstart: Python

Needs Python 3.10 or newer. The `python3` that comes with macOS is older, and `pip` then says "No matching distribution
found": use another one, such as `python3.12`.

```bash
pip install sparrow-decider            # or, from a clone: pip install -e .
sparrow-decider demo                   # three example decisions
```

numpy is the only required dependency. The download is 3.4 MB with two models bundled, so the first
answer needs no download, no key and no server.

## Ask one question

```python
from sparrow_decider import connect

d = connect()   # sparrow-nano-general-v1.1, bundled
message = "User: I was charged twice for order 1182, I want my money back"

tool = d.choose(message, "Which tool fits this request?",
                {"flights": "search and book flights", "refunds": "refund a payment",
                 "weather": "forecasts for a city", "calendar": "create or move meetings"})
urgency = d.score(message, "How urgent is this?", ["can wait", "today", "right now"])
upset = d.yes_no(message, "Is the user upset?")

print(tool.value, tool.probability)    # refunds 0.9795
print(urgency.label, urgency.value)    # right now 1.7702
print(upset.unsure, upset.p_yes)       # True 0.3803
# upset.value is None: 0.62 for "no" is below the default cut-off of 0.70, so the answer is unsure.
# Any result can be unsure. Use .best for the top answer or .or_else(x) for a fallback; print(r) says why.
```

`from sparrow_decider import choose, score, yes_no` gives the same calls on the default model, without
`connect()`. Each takes `model=` to ask another one, such as `choose(..., model="nano-robot")`.

Describe the options. `{"refunds": "refund a payment"}` works much better than a bare `"refunds"`,
because these models match words and do not reason. How to word them, with a before and after, is in
[Your own data](../guides/your-own-data.md#writing-good-answers).

**`value` can be `None` even when you pass no cut-off.** There is a default cut-off, and an answer below it
comes back unsure: `value` is `None`, and `best` holds the top answer. Code that formats or compares `value`
must handle that case:

```python
queues = {"billing": "invoices and charges", "feature_request": "asking for a new feature", "bug": "something is broken"}
r = d.choose("please add bulk edit for tags", "Which queue?", queues)
if r.unsure:                           # r.value is None: 0.5305 is below the default 0.60 for three answers
    print("unsure, top answer:", r.best, r.probability)      # unsure, top answer: feature_request 0.5305
else:
    print(r.value)
```

## When the model is unsure

| Field | Meaning |
|---|---|
| `value` | the answer, or `None` when unsure. This happens with the default cut-off too, when you pass none |
| `best` | the likeliest answer, sure or not |
| `probability` | the probability of `best` (for `score`, of the likeliest single level) |
| `unsure` | `True` when `probability` is below the minimum |
| `or_else(x)` | `value`, or `x` when unsure. If `x` is a function it is called with the result |

```python
def ask_llm(result):                   # your own fallback: a person, a rule, a larger model
    return f"escalated, best guess was {result.best}"

print(d.choose("hmm", "Which team?", {"billing": "charges, refunds", "travel": "flights, hotels"}).or_else(ask_llm))
print(d.yes_no(message, "Is the user upset?", min_probability=0.9).value)   # None
```

The default minimum is 40% of the way from chance to certainty: 0.70 for yes/no and for two options,
0.60 for three, 0.55 for four, towards 0.40 for many. This is a judgement, not a fitted value.
`bench/unsure.py` measures what it does. Set `min_probability` from your own cases: `sparrow-decider eval
your-rows.csv` prints, for several cut-offs, how many of your rows are answered and how many of those are right
([Your own data](../guides/your-own-data.md)). `min_probability=0` always answers, so `value` is never `None`.

**If your script fails with `TypeError: unsupported format string passed to NoneType.__format__`**, or with
another error that names `NoneType`, it formatted or compared `r.value` on an unsure result. `print(r)` shows the
result, and for an unsure one it adds a line with the probability, the cut-off that was applied (also in
`r.min_probability`) and what to use instead.

`if d.yes_no(...):` raises a `TypeError` on purpose, because an unsure answer is neither yes nor no.
Use `.value` or `.or_else(False)`.

## Ask several questions at once

```python
answers = d.ask(message, {
    "tool":    {"type": "choice", "instructions": "Which tool fits this request?",
                "criteria": {"flights": "search and book flights", "refunds": "refund a payment"}},
    "upset":   {"type": "noul",   "instructions": "Is the user upset?"},
    "urgency": {"type": "score",  "instructions": "How urgent is this?",
                "criteria": ["can wait", "today", "right now"]},
})
print(answers["tool"]["choice"], answers.model)
print(answers.decision("upset").unsure)          # the typed view of one answer
```

`ask` returns a plain dict in the `/v1/systemone` format of
[Strands Decider](https://github.com/strands-labs/strands-decider):

| type | criteria | answer |
|---|---|---|
| `noul` (yes/no) | optional `{"false": ..., "true": ...}` | `{"noul": P(true)}` |
| `choice` | `{name: description}`, 2-255 | `{"choice", "probabilities", "confidence"}` |
| `score` | list of 2-10 levels, lowest first | `{"score": expected level, "legend", "probabilities", "confidence"}` |

A malformed question raises `ValueError`, locally and before anything is sent to a server.

## Use a server

The calls are the same. Only `connect` changes. The server keeps its terminal busy, so run the Python code in a second one.
Stop the server with Ctrl+C.

```bash
sparrow-decider serve --port 8000          # one local model, on this computer only; no sign-in and no TLS
```

| Route | What it gives |
|---|---|
| `POST /v1/systemone` | answers; the body is `{"state": ..., "questions": {...}}` |
| `GET /health` | `{"status": "ok", "model": ..., "version": ...}`. Use it as the health check; `GET /` gives the same |
| `GET /metrics` | requests by HTTP status and seconds spent since the start, in the Prometheus text format |
| `GET /v1/packs` | always empty: this server loads no packs |

The route is called `/v1/systemone` because the request and the answer follow Strands Decider's contract of that
name, so a client written for one works with the other. The server is small on purpose: one model, one process,
no sign-in and no TLS. It is fit for a program on the same computer and, behind a proxy, as a small service on
one machine; [Run it as a service](../guides/run-as-a-service.md) says how and where it stops.

The server prints its start line and then nothing, unless you start it with `--access-log`: then it prints one
line on stderr for each request, with the time, the client address, the method, the path, the status, the bytes
sent and the milliseconds. The line never holds the text that was sent or the answer. A unit file, a container
file and the limits are in [Run it as a service](../guides/run-as-a-service.md).

```python
from sparrow_decider import SparrowError, connect

try:
    with connect("http://127.0.0.1:8000", timeout=5, retries=2) as remote:
        print(remote.choose(message, "Which team?", {"billing": "charges, refunds", "travel": "flights"}).value)
except SparrowError as e:
    print("no answer:", e)
```

```python
import asyncio
from sparrow_decider import connect_async

async def main():
    async with connect_async("http://127.0.0.1:8000") as a:      # connect_async() runs the local model
        teams = {"billing": "charges, refunds", "travel": "flights, hotels"}
        return await asyncio.gather(*(a.choose(t, "Which team?", teams) for t in ["refund me", "book a hotel"]))

print([r.best for r in asyncio.run(main())])
```

| Option | Default | |
|---|---|---|
| `timeout` | 10 | seconds for the whole call, retries included |
| `retries` | 2 | after a failed connection or HTTP 429, 502, 503, 504; `Retry-After` is obeyed |
| `api_key` | none | sent as `Authorization: Bearer ...` |
| `model`, `pack` | none | sent in the request, for servers that use them |

- **From the environment:** `connect()` with no argument uses `SPARROW_URL` (and `SPARROW_API_KEY`) if
  set. The same program then runs locally or remotely with no code change.
- **Checked answers:** a reply with an option you did not offer, or a probability outside 0 to 1, raises
  `SparrowAPIError`. You never get it as an answer.
- **Errors:** `SparrowTimeout`, `SparrowConnectionError` and `SparrowAPIError` (with `.status` and
  `.code`), all under `SparrowError`.
- **Images and audio:** `remote.ask(..., images=[...])` passes them on. The local models and
  `sparrow-decider serve` refuse them; they read text only.
- **Async** runs the calls on up to 32 threads. A cancelled call stops being waited for, but its request
  still runs to its timeout.
- **Not supported:** proxy environment variables, and redirects.
- **`serve` has no sign-in and no TLS.** By default it listens on 127.0.0.1, which only programs on the same computer
  can reach. `--host ::1` is the same over IPv6; connect with `http://[::1]:8000`. `--host 0.0.0.0` (or `::`) listens
  on every network interface: anyone who can reach the computer on that port can ask the model and read its answers,
  and the server then answers to any host name. Use that only on a network you trust, or put a proxy with sign-in
  and TLS in front.
- **`serve` needs** `Content-Type: application/json`, and it refuses requests that a web page of another site sends.
  On 127.0.0.1 or ::1 it answers only to that address and `localhost`. For another name, such as
  `host.docker.internal`, add `--allow-host NAME`: a host name or an IP address, with no `http://`, port or path.
- **Option names are text.** A name that is not text is written as Python's `str()` gives it, in this process and
  through a server alike: `True` is `"True"` and `None` is `"None"`. Two names that become the same text are refused.
- **Type checkers:** `connect()` is typed as `Decider | RemoteDecider`, because a model name and a URL are both text.
  The calls on this page are on both. For `health()` or `packs()`, build `RemoteDecider(url)` directly.

## Pick a model

```python
from sparrow_decider import available_models, connect

print(available_models())            # ['sparrow-nano-general-v1.1', 'sparrow-nano-robot-v1.2', ...]
robot = connect("nano-robot")        # names can be short; a path to a .sparrow file works too
print(robot.choose("battery: 6%\nfront_obstacle_m: 7.0", "What next?",
                   {"continue": "keep driving toward the goal", "dock": "go back to the charging dock"}).value)
```

| Need | Model |
|---|---|
| Any short text decision, the usual starting point | `nano-general` (bundled) |
| Decisions that depend on sensor readings such as `battery: 6%` | `nano-robot` (bundled) |
| Routing across many topics | `micro-general` |
| Trying a larger model, when 100 ms or more is fine and a changed pick is acceptable | `small-general` (experimental) |

Larger is not always better: see the [benchmarks](../../bench/RESULTS.md). `tiny-general` and `small-general` are
**experimental**: their pick can change when only the order of the answers changes (34.5% and 29.0% of 200
questions, [Limits](../limits.md#the-order-of-the-answers)), and the package warns once when it loads either.

micro, tiny and small are on [Hugging Face](https://huggingface.co/sparrow-decider) and the GitHub releases. Put the
`.sparrow` files in `~/.cache/sparrow-decider/` (or a folder listed in `$SPARROW_MODELS`) to load them by name:

```bash
pip install huggingface_hub
hf download sparrow-decider/sparrow-micro-general sparrow-micro-general-v1.1.sparrow --local-dir ~/.cache/sparrow-decider
```

If you already have the file somewhere else, let the package check it and copy it into place:

```bash
sparrow-decider models --add ~/Downloads/sparrow-micro-general-v1.1.sparrow
```

`add_model(path)` does the same from Python. The copy is made under a temporary name, so stopping it halfway
leaves no model behind, and adding the same file twice makes no second copy. A file that was cut short, is not a
model, or declares sizes it has no data for is refused with a `ValueError` that names the file and the reason;
it is never loaded. Files such as `name (1).sparrow` are not found by name. `sparrow-decider doctor` lists what it
finds in the model folders.

## Command line

```bash
sparrow-decider demo                     # example decisions
sparrow-decider doctor                   # check the install; add --url to check a server
sparrow-decider models
sparrow-decider ask $'battery: 6%\nfront_obstacle_m: 7.0' --model nano-robot \
    --choice "What next?" -o "continue=keep driving toward the goal" -o "dock=go back to the charging dock"
cat message.txt | sparrow-decider ask - --choice "Which team?" -o "billing=charges, refunds" -o "travel=flights, hotels" \
    --url http://127.0.0.1:8000
sparrow-decider serve --port 8000        # add --access-log for one line on stderr for each request
sparrow-decider eval rows.csv -o "billing=charges, refunds" -o "shipping=parcels, delivery"   # score your own labelled rows
sparrow-decider tune rows.csv --out desk-v1      # tune on them; then --model desk-v1 loads the result
sparrow-decider tune rows.csv --out desk-v1 --options answers.txt --question "Which team should handle this?"
sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv    # rows with no label: adds answer, probability, unsure
sparrow-decider sort inbox.csv --model desk-v1 --out sorted-tuned.csv    # the same, with the tuned model
sparrow-decider sort inbox.csv --examples labelled.csv --out sorted-examples.csv   # experimental: labelled rows as examples, no training
sparrow-decider eval examples.csv --test test.csv                        # your own split: learn from one file, score on the other
```

**If you have a spreadsheet and no code,** the shortest path is `sort` with no labels, then `sort --examples`
with a few labelled rows, then `eval`, then `tune` from 40 rows:
[Your own data](../guides/your-own-data.md#the-shortest-path-if-you-have-a-spreadsheet). `sort --examples` is an
experimental lookup that does not run the model; its cut-off is 0.90, and the guide gives what was measured.

`ask`, `eval`, `tune` and `sort` take the same flags for the question and the answers: `--question` (or
`--choice`), `-o "name=description"` once for each answer, or `--options FILE` with one `name=description` on
each line. A flag that a command does not have is answered with the nearest one it does have.

`eval` and `tune` read a CSV file with the columns `text` and `label`, or the ones you name with `--text-column`
and `--label-column`; `sort` needs the `text` column only: see [Your own data](../guides/your-own-data.md). `eval`,
`tune`, `sort`, `serve` and `bench` limit the maths library to one thread unless you set a limit yourself: see
[Maths threads](../models.md#maths-threads).
In the JSON that `ask` prints, `"unsure": true` means the top answer is below the default cut-off.

**Rows that fit none of the answers.** Do not add a described "other" or "none of these" answer for them: in a
trial on made-up requests that made results worse. Leave it out and read an unsure result as "this may fit
none of them": `r.value is None`, or `unsure = yes` in the file that `sort` writes. That reading has a limit:
text unlike anything in your answers can still come back sure, and a tuned model does this far more often than
the shipped one. See [Limits](../limits.md#text-that-fits-no-answer-and-tuned-models), and check your own
off-topic rows with `--off-topic`.

Write line breaks as `$'...\n...'` or pipe the text in: inside plain quotes the shell passes `\n` as two
characters.

## Limits

- **Yes/no judgement is weak.** On JevBench's yes/no tasks every tier is near chance.
- **No general knowledge**, little sense of word order or negation, English only.
- **Long text:** the bundled models read the first 512 tokens of the state, then warn.
- **Probabilities** use one temperature per question type, fitted on held-out data. No calibration error
  is published, so treat them as a ranking and set thresholds on your own cases.
- **Evidence:** RobotBench has only 55 items. See the [research report](../../research/REPORT.md).
- **Safety:** never the only safety mechanism on a physical system, and never the approval for commands,
  payments or deletions.

**Next:** [All limits, with numbers](../limits.md) · [Use it in an agent](agents.md) · [Versions and support](../versioning.md)
