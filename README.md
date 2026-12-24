<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/sparrow-decider/sparrow-decider/main/site/brand/previews/logo-wordmark.png">
    <img src="https://raw.githubusercontent.com/sparrow-decider/sparrow-decider/main/site/brand/previews/logo-wordmark-light.png" alt="Sparrow Decider" width="360">
  </picture>
</p>

<p align="center"><b>A decision model small enough to call like a function.</b></p>

<p align="center">
  <a href="https://pypi.org/project/sparrow-decider/"><img alt="PyPI version" src="https://img.shields.io/pypi/v/sparrow-decider"></a>
  <a href="https://github.com/sparrow-decider/sparrow-decider/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/sparrow-decider/sparrow-decider/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/sparrow-decider/sparrow-decider/blob/main/LICENSE"><img alt="Licence: Apache-2.0" src="https://img.shields.io/badge/licence-Apache--2.0-blue"></a>
</p>

Sparrow is a decision model small enough to call like a function: you write the question and the answers
you allow, and it picks one, with a probability for each, inside your own program. It needs no server, GPU,
account or network.

```bash
pip install sparrow-decider        # Python 3.10 or newer; numpy is the only dependency
sparrow-decider bench              # times it on your CPU and scores 600 test requests, in a few seconds
```

**One decision takes 0.53 ms at the median on one server core, from a 3.4 MB download.** The cost of being
that small: on 18 subjects it never trained on, it is right on 300 of 600 requests. The open Strands Decider
2B, a far larger model, scores 0.86.

| | Sparrow nano | Compared with |
|:--|--:|:--|
| Download, two models inside | 3.4 MB | Smaller than any numpy wheel it can use (5.0 MB or more) |
| One decision, one server core, median | 0.53 ms | Nothing else was timed on that machine |
| 18 subjects it never trained on, 600 requests | 300 right | 0.86 of the same 600: Strands Decider 2B.<br>414 to 428 right: lookup in an open embedding model, no training |
| Support desk, role-played, tuned on 50 labelled messages | 65.2% | 57.3%: a word-count classifier with the same labels |
| Support desk, role-played, tuned on 1,000 labelled messages | 87.7% | 90.2%: a word-count classifier with the same labels |

<sub>Time: one core of an Intel Xeon 8488C (AWS c7i.large), package 0.2.0, one question with four answers, one
12-word message, every message different, one run, no network. 95 in 100 decisions finish within 0.67 ms. Your machine is
a different one, so your time will differ. Subjects: Amazon MASSIVE topic routing, 18 answers. If you accept only
answers at a probability of 0.9 or more, nano answers 72 of the 600 and is right on 70. Support desk: 1,002
role-played messages to a made-up online store, ten teams, not real customer mail. At 50 labels neither method was
ready to work without a person. [Limits](#limits) | [how each number was measured](https://github.com/sparrow-decider/sparrow-decider/blob/main/bench/README.md)</sub>

```python
from sparrow_decider import choose

message = "I was charged twice for order 1182, I want my money back"
tools = {"flights": "search and book flights", "refunds": "refund a payment",
         "weather": "forecasts for a city", "calendar": "create or move meetings"}
r = choose(message, "Which tool fits this request?", tools)
print(r.or_else("ask a person"), r.probability)      # refunds 0.9782
```

An LLM writes text. A decision model chooses from the answers you give it. When Sparrow is unsure, `r.value` is
`None` and `or_else` returns your fallback, so your code can pass those cases to a person or an LLM.

**`r.value` can be `None` even when you pass no cut-off.** There is a default one: 0.70 for two answers, 0.60 for
three, 0.55 for four, towards 0.40 for many. Below it the result is unsure. `r.best` always holds the top answer:

```python
queues = {"billing": "invoices and charges", "feature_request": "asking for a new feature", "bug": "something is broken"}
weak = choose("please add bulk edit for tags", "Which queue?", queues)
if weak.unsure:                                      # weak.value is None: 0.5305 is below 0.60
    print("unsure, top answer:", weak.best, weak.probability)      # unsure, top answer: feature_request 0.5305
```

Pass `min_probability=` to set your own cut-off; `min_probability=0` always answers.

**Do not use it for** general yes/no judgement, long text, or approving commands, payments or deletions.

[Documentation](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/README.md) |
[Models](#models) |
[Limits](#limits) |
[All results](https://github.com/sparrow-decider/sparrow-decider/blob/main/bench/RESULTS.md) |
[Changelog](https://github.com/sparrow-decider/sparrow-decider/blob/main/CHANGELOG.md)

## Check the numbers

`sparrow-decider bench` uses one thread and no network. It prints two things, with your CPU's name beside them:

- **Time.** The median and 95th percentile of 2,000 decisions on the workload behind the 0.53 ms: one question,
  four answers, one 12-word message. That figure comes from one core of a Xeon 8488C. A laptop or another
  server will give a different time, and the command prints yours as measured, slower or quicker.
- **Score.** The 600 test requests, which ship in the package. Expect 300 right, and 70 right of the 72 that
  reach 0.9.

`sparrow-decider bench --json` prints the same report for a script.

## Use it

**Three kinds of question.** Describe the answers: the models match words, so a short description helps.

```python
from sparrow_decider import connect

d = connect()                                       # the default model, in this process
team = d.choose(message, "Which team?", {"billing": "charges, refunds", "travel": "flights, hotels"})
urgency = d.score(message, "How urgent is this?", ["can wait", "today", "right now"])
upset = d.yes_no(message, "Is the user upset?")     # the weak spot of these models: see Limits
print(team.value, "|", urgency.label, "|", upset.value)      # billing | right now | None
```

**From the command line.** `sparrow-decider demo` shows three decisions, `sparrow-decider doctor` checks the
install, `sparrow-decider ask --help` has examples, and `sparrow-decider eval` and `tune` work on a file of your
own labelled rows ([below](#measure-it-on-your-own-data)).

**From another process.** `sparrow-decider serve --port 8000` puts one of these small models behind HTTP on
your own machine, and `connect("http://127.0.0.1:8000")` asks it with the same calls. The server has no sign-in. By
default only programs on the same computer can reach it; `--host 0.0.0.0` opens it to everyone on your network.

**In your framework.** Optional extras, each with an example that the tests run:
[LangChain](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/langchain_routing.py),
[LlamaIndex](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/llamaindex_router.py),
[Strands Agents](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/strands_tools.py),
[MCP](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/mcp_client.py) and
[OpenAI-style clients](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/openai_router.py).
Install one with, for example, `pip install "sparrow-decider[langchain]"`.

## A finished job: a support desk

A web page that sends each customer message to a team, leaves the unsure ones to a person, keeps your
corrections and tunes on them. It runs on your computer and comes with a ready-made model for ten sample teams.

```bash
git clone https://github.com/sparrow-decider/sparrow-decider
cd sparrow-decider/examples/support-desk
echo "I forgot my password and the reset email never arrives" | python desk.py route -
python desk.py --sample            # the web page, with 26 made-up messages; stop it with Ctrl+C
```

The third line prints a CSV row that ends `Sign-in,0.961,False`: the team, its probability, and that no person is needed.

On 1,002 role-played messages the model picked the right one of ten teams for 54.3% as shipped and 87.7% after
tuning on 1,000 labelled messages. A word-count classifier with the same labels reached 90.2%, and
`python desk.py compare your-labels.csv` compares both on your own messages with nothing more to install. On 220 new messages written by an AI agent, the ready-made model sent 50
to a team, 4 of them wrongly, and left the rest to a person.
[Guide](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/support-desk.md) |
[Results](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/support-desk/evaluation/RESULTS.md)

## Measure it on your own data

The numbers above are ours. `sparrow-decider eval` gives you yours, from a CSV file with the columns `text` and
`label`, with nothing more to install and nothing to write:

```bash
printf 'text,label\n"I was charged twice for one order",billing\n"Where is my parcel? It was due on Tuesday",shipping\n' > rows.csv
sparrow-decider eval rows.csv -o "billing=charges, payments, refunds" -o "shipping=parcels, delivery, tracking"
```

It prints how many rows are right when the model always answers and, for several cut-offs, how many rows it
answers and how many of those are right, so accuracy never stands without coverage. It lists the wrong answers
the model gave at a probability of 0.70 or more. From 40 labelled rows on, it holds one row in four apart and
prints a word-count classifier's count on those rows beside the model's, and says which is ahead.

`sparrow-decider tune rows.csv --out desk-v1` tunes the default model on your rows, in numpy, on your computer.
It needs at least 40 labelled rows. It reports the held-apart rows before and after tuning, again beside the
word-count classifier, and says so plainly when that classifier is ahead. The tuned model then loads by name:
`--model desk-v1` on the command line, `choose(..., model="desk-v1")` in Python. To try it on the 535 role-played
messages of the support desk example, from that folder of the clone:

```bash
sparrow-decider tune extra-messages.csv --out ./desk-v1.sparrow
```

How you word the answers changes the score a great deal, and wording them against your own test rows overstates
it. [Guide: your own data, and writing good answers](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/your-own-data.md)

## Models

| Model | Status | File | Time, one server core |
|:--|:--|--:|--:|
| `nano-general`, included, the default | Released | 2.2 MB | 0.53 ms |
| `nano-robot`, included, for readings written as text such as `battery: 6%` | Released | 1.11 MB | not measured |
| `micro-general` | Released | 7.6 MB | 0.94 ms |
| `tiny-general` | Experimental | 17.9 MB | 39 ms |
| `small-general` | Experimental | 47 MB | 127 ms |
| `pico`, one fixed question about numbers, compiled to C | Released | about 2 KB a question | see the [guide](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/quickstart/pico.md) |

Start with the default. `tiny-general` and `small-general` are experimental: when we changed only the order of
the answers, tiny changed its pick on 34.5% of 200 questions and small on 29.0%. nano and micro changed none.
Loading either one prints a warning that says so.
The models that are not included are on [Hugging Face](https://huggingface.co/sparrow-decider);
[how to add one](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/quickstart/python.md#pick-a-model).
The times have the same conditions as the table at the top.

<sub>pico and the nano models also run on microcontrollers, through a C99 library:
<a href="https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/quickstart/esp32.md">ESP32-S3 guide</a>.</sub>

## When to use something else

| You have | Use |
|---|---|
| Exact rules | Code. It will be right every time |
| One question that never changes, with plenty of labelled examples | A trained classifier. It can do much better (see [Limits](#limits)) |
| Unfamiliar subjects and no labelled examples | Try a lookup in an embedding model first (see [Limits](#limits)) |
| Writing, long reasoning, facts, or general yes/no judgement | An LLM, or a larger decision model such as Strands Decider |
| Images, or a hosted API with a vendor behind it | A hosted decision model such as Jev. It needs an account and a key |

Sparrow fits when the answers are a short list, the question is asked often, the text should stay in your
process, and a wrong answer can be caught. We have not run Sparrow against Jev or other hosted decision models,
so we make no accuracy or speed claim against them.
[Already using Jev?](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/compare-jev.md)

## Limits

Read these before you rely on an answer. The full list, with numbers, is in [docs/limits.md](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/limits.md).

- **Do not let it approve commands, payments or deletions,** and never make it the only safety check.
- **Yes/no questions are weak.** On general yes/no judgement every model here is near chance. In the example
  above, "Is the user upset?" comes back unsure.
- **Unfamiliar subjects are hard.** On 18-way routing it never trained on, every model here scores 0.37 to 0.67.
  Strands Decider 2B scores 0.86.
- **With no labelled examples, a simpler free method does better on those subjects.** Picking the answer whose
  description is closest to the message, in an open embedding model of about 30 MB, was right on 414 of the 600
  requests, and on 428 with the answer's name added. `nano-general` was right on 300. Other ways of joining the
  text scored 191 to 406, so that method depends on how the text is put together.
- **With plenty of labelled examples, a simple text classifier does much better.** On 2,028 messages, 18-way
  routing, a TF-IDF classifier trained on 11,514 labelled messages is right on 1,840. `nano-general` as shipped,
  trained on none of them, is right on 1,044.
- **It does not know facts or follow reasoning.** The nano and micro models mostly ignore word order and negation.
- **A probability is a score, not a promise.** Sure answers can be wrong, and a cut-off does not remove them.
  `sparrow-decider eval` lists the ones in your own rows. Set the cut-off on your own cases.
- **Short English text.** The included models read the first 512 tokens.

## What else exists, and its status

| | Status | What that means today |
|:--|:--|:--|
| Models: pico, nano, micro | Released | In this package, this repository or on Hugging Face. Free, Apache-2.0 |
| Models: tiny, small | Experimental | On Hugging Face. They can change their pick when the answers are reordered |
| A server for larger open decision models, on your own GPU | In development | Timed by us on rented GPUs. It has no installer and no container image. You cannot install it |
| Tools around that server: routers, a gateway, a console, packs of questions | In development | Built and tested by us. None can be downloaded |

We do not host anything. There is no Sparrow cloud, account or API key. The licence for the server and the tools
is not decided, and nothing is on sale. `sparrow-decider serve` in this package is a different thing: a small
local server for the models above.

## Project

- **Status:** beta, version 0.x. [What stays stable, and what support to expect](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/versioning.md).
- **Next:** [ROADMAP.md](https://github.com/sparrow-decider/sparrow-decider/blob/main/ROADMAP.md).
- **Help:** [Discussions](https://github.com/sparrow-decider/sparrow-decider/discussions) for questions,
  [Issues](https://github.com/sparrow-decider/sparrow-decider/issues) for bugs and wrong answers.
- **Security:** [SECURITY.md](https://github.com/sparrow-decider/sparrow-decider/blob/main/SECURITY.md). Please do not put details in a public issue.
- **Contributing:** [CONTRIBUTING.md](https://github.com/sparrow-decider/sparrow-decider/blob/main/CONTRIBUTING.md). To cite, use [CITATION.cff](https://github.com/sparrow-decider/sparrow-decider/blob/main/CITATION.cff).
- **Built with Sparrow:** two projects by the same author, neither part of the package.
  [Results and limits of both](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/models.md#built-with-sparrow).

## Licence and credits

Apache-2.0. The nano and micro models start from
[potion-base-8M](https://huggingface.co/minishlab/potion-base-8M) (MinishLab, MIT), and tiny and small from the
[Ettin encoders](https://huggingface.co/jhu-clsp) (Johns Hopkins CLSP, MIT). The question format follows
[Strands Decider](https://github.com/strands-labs/strands-decider) (Apache-2.0). The teacher was my own
unofficial fine-tune of a 4B model, made with the open source Strands Decider project. It is not one of that
project's releases. Tests use Amazon MASSIVE (CC BY 4.0) and JevBench (MIT). Details are in
[NOTICE](https://github.com/sparrow-decider/sparrow-decider/blob/main/NOTICE).

Independent project. Not affiliated with Google, AWS or the Strands team.
