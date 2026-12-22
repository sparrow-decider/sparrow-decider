<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/sparrow-decider/sparrow-decider/main/site/brand/previews/logo-wordmark.png">
    <img src="https://raw.githubusercontent.com/sparrow-decider/sparrow-decider/main/site/brand/previews/logo-wordmark-light.png" alt="Sparrow Decider" width="360">
  </picture>
</p>

<p align="center"><b>A decision step inside any software.</b></p>

<p align="center">
  <a href="https://pypi.org/project/sparrow-decider/"><img alt="PyPI version" src="https://img.shields.io/pypi/v/sparrow-decider"></a>
  <a href="https://github.com/sparrow-decider/sparrow-decider/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/sparrow-decider/sparrow-decider/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/sparrow-decider/sparrow-decider/blob/main/LICENSE"><img alt="Licence: Apache-2.0" src="https://img.shields.io/badge/licence-Apache--2.0-blue"></a>
</p>

Your software keeps asking the same small questions. Sparrow picks from the answers you write, inside your
own program, and gives each a probability, so unsure cases can go to an LLM or a person. It needs no server,
GPU, account or network.

```bash
pip install sparrow-decider        # Python 3.10 or newer
```

```python
from sparrow_decider import choose

message = "User: I was charged twice for order 1182, I want my money back"
tools = {"flights": "search and book flights", "refunds": "refund a payment",
         "weather": "forecasts for a city", "calendar": "create or move meetings"}
r = choose(message, "Which tool fits this request?", tools)
print(r.or_else("ask a person"), r.probability)      # refunds 0.9795
```

- **Small.** A 3.4 MB download with two models inside. numpy is the only dependency.
- **Quick on an ordinary CPU.** The default model takes 0.53 ms at the median on one server core
  ([conditions](#speed)).
- **Honest about doubt.** When it is unsure, `r.value` is `None` and `or_else` returns your fallback.
- **Yours to keep.** Open code and model files that do not change unless you change them.

[Documentation](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/README.md) ·
[Models](#pick-a-model-by-job) ·
[Limits](#limits) ·
[Benchmarks](#benchmarks) ·
[Changelog](https://github.com/sparrow-decider/sparrow-decider/blob/main/CHANGELOG.md)

## Pick a model by job

| Job | Model | Size | Time, one server core |
|:--|:--|--:|--:|
| Route a message, pick a tool or category, rate urgency | `nano-general`, included, the default | 2.2 MB | 0.53 ms |
| Decide from readings written as text, such as `battery: 6%` | `nano-robot`, included | 1.11 MB | not measured |
| Route across many topics | `micro-general` | 7.6 MB | 0.94 ms |
| Route across many topics, when time matters less | `small-general` | 47 MB | 127 ms |
| Middle size, seldom the best pick (see the benchmarks) | `tiny-general` | 17.9 MB | 39 ms |
| Repeat one fixed decision from numbers, in C | `pico`, compiled for your inputs | about 2 KB a question | see the guide |

Start with the default. A larger model is not always better: `tiny-general` is behind `nano-general` on
topic routing. The ones not included are on [Hugging Face](https://huggingface.co/sparrow-decider);
[how to add one](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/quickstart/python.md#pick-a-model).

<sub>Special case: pico and the nano models also run on microcontrollers, through a C99 library. See the
<a href="https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/quickstart/esp32.md">ESP32-S3 guide</a>.</sub>

## Use it

**Three kinds of question.** Describe the options: the models match words, so a short description helps.

```python
from sparrow_decider import connect

d = connect()                                       # the default model, in this process
team = d.choose(message, "Which team?", {"billing": "charges, refunds", "travel": "flights, hotels"})
urgency = d.score(message, "How urgent is this?", ["can wait", "today", "right now"])
upset = d.yes_no(message, "Is the user upset?")     # the weak spot of these models: see Limits
print(team.value, "|", urgency.label, "|", upset.value)      # billing | right now | None
```

**The same code against a server.** Change one argument. The server keeps its terminal busy, so use a second one.

```bash
sparrow-decider serve --port 8000
```

```python
d = connect("http://127.0.0.1:8000", timeout=5, retries=2)
```

**From the command line.** `sparrow-decider demo` shows three decisions, `sparrow-decider doctor` checks
the install, and `sparrow-decider ask --help` has examples.

**In your framework.** Each is an optional extra with an example that the tests run.

| Framework | Install | What you get |
|---|---|---|
| LangChain | `sparrow-decider[langchain]` | tools, and a Runnable that routes a chain ([example](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/langchain_routing.py)) |
| LlamaIndex | `sparrow-decider[llamaindex]` | a selector for `RouterQueryEngine`, and tools ([example](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/llamaindex_router.py)) |
| Strands Agents | `sparrow-decider[strands]` | tools, and a `DecisionModel` ([example](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/strands_tools.py)) |
| MCP | `sparrow-decider[mcp]` | `sparrow-decider mcp`, a stdio server ([example](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/mcp_client.py)) |
| OpenAI-style clients | `sparrow-decider[openai]` | `ModelRouter`: choose a chat model per message ([example](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/openai_router.py)) |

**A finished job: a support desk.** A web page that sends each customer message to a team, leaves the unsure ones
to a person, keeps corrections and tunes on them. It runs on your computer. On 1,002 role-played messages it
picked the right one of ten teams for 54.3% as shipped and 87.7% after tuning on 1,000 labelled messages. A
word-count classifier with the same labels reached 90.2%, and the desk can compare both on your messages.
It comes with a ready-made model for ten sample teams. On 220 new messages written by an AI agent, that model sent 50
to a team, 4 of them wrongly, down from 35 of 52 for an earlier version. About two in three messages that have a team
now wait for a person.
[Guide](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/support-desk.md) ·
[Results](https://github.com/sparrow-decider/sparrow-decider/blob/main/examples/support-desk/evaluation/RESULTS.md)

## When to use something else

| You have | Use |
|---|---|
| Exact rules | Code. It will be right every time |
| One question that never changes, with plenty of labelled examples | A trained classifier. It can do much better (see [Limits](#limits)) |
| Writing, long reasoning, facts, or general yes/no judgement | An LLM, or a larger decision model |
| Images, or a hosted API with a vendor behind it | A hosted decision model such as Jev. It accepts images and needs an account and a key |

Sparrow fits when the answers are a short list, the question is asked often, the text should stay in
your process, and a wrong answer can be caught. We have not run Sparrow against Jev or other hosted
decision models, so we make no accuracy or speed claim against them. Try both on your own examples.
[Already using Jev?](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/compare-jev.md) says where each fits.

## Limits

Read these before you rely on an answer. The full list, with numbers, is in
[docs/limits.md](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/limits.md).

- **Do not let it approve commands, payments or deletions,** and never make it the only safety check.
- **Yes/no questions are weak.** On general yes/no judgement every model here is near chance. In the
  example above, "Is the user upset?" comes back unsure.
- **It does not know facts or follow reasoning.** The nano and micro models mostly ignore word order and
  negation.
- **Unfamiliar topics are hard.** On 18-way routing it never trained on, `nano-general` is right on half of 600
  requests. The public Strands Decider 2B, a far larger model, is right on 86%.
- **With plenty of labelled examples, a simple text classifier does much better.** On 2,028 messages, 18-way
  routing, a TF-IDF classifier trained on 11,514 labelled messages is right on 1,840. `nano-general` as
  shipped, trained on none of them, is right on 1,044.
- **A probability is a score, not a promise.** Sure answers can be wrong. Set the cut-off on your own cases.
- **Short English text.** The included models read the first 512 tokens.

## Benchmarks

Right answers, higher is better. All of these are local runs, not leaderboard scores.

| Model | Topic routing<br><sub>MASSIVE, 600</sub> | Intent<br><sub>MASSIVE, 544</sub> | General tasks<br><sub>JevBench public, 231</sub> | Robot decisions<br><sub>RobotBench, 55</sub> |
|:--|--:|--:|--:|--:|
| Strands Decider 2B, public, for reference | 0.86 | 0.87 | 180 | 40 |
| `nano-general` v1.1 | 0.50 | 0.59 | 122 | 32 |
| `nano-robot` v1.2 | 0.52 | 0.52 | 115 | 36 |
| `micro-general` v1.1 | 0.64 | 0.54 | 117 | 30 |
| `tiny-general` v1.0 | 0.37 | 0.59 | 123 | 20 |
| `small-general` v1.0 | 0.67 | 0.60 | 122 | 24 |

**What a cut-off buys you.** On the 544 intent questions, `nano-general` is right on 320 if it always
answers. If you accept only answers at 0.70 or more, it answers 178 and is right on 154. The rest go to
your fallback.

No Sparrow model here trained on MASSIVE. RobotBench is small, and the author of the robot training data
wrote it. The 2B JevBench figure is from an earlier run.
[How to reproduce these](https://github.com/sparrow-decider/sparrow-decider/blob/main/bench/README.md) ·
[all results](https://github.com/sparrow-decider/sparrow-decider/blob/main/bench/RESULTS.md)

### Speed

Measured on 22 December 2026 on one core of an Intel Xeon 8488C (AWS c7i.large) with the 0.2.0 Python
package: one question with 4 options, an 11-word message, one run, no network. For `nano-general`, 95 in
100 decisions finish within 0.67 ms, and a message of about 180 words takes 1.29 ms.
[Result file](https://github.com/sparrow-decider/sparrow-decider/blob/main/bench/results/server-cpu-c7i-large.json) ·
[script](https://github.com/sparrow-decider/sparrow-decider/blob/main/bench/server_cpu.py)

## Built with Sparrow

Two projects by the same author. Neither is part of the package.

- **[Ezhuthu](https://ezhuthu.sparrowdecider.com)** suggests fills for gaps in damaged Tamil inscriptions. It
  uses a separate 2B model, trained on texts that are mostly CC BY-SA 4.0.
- **[Drone](https://github.com/sparrow-decider/sparrow-decider/tree/main/examples/drone)** compiles written rules
  into a small C function. It has run on a computer only, and it is not a safety system.

[Results and limits of both](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/models.md#built-with-sparrow)

## Project

- **Status:** beta, version 0.x. [What stays stable, and what support to
  expect](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/versioning.md).
- **Next:** [ROADMAP.md](https://github.com/sparrow-decider/sparrow-decider/blob/main/ROADMAP.md).
- **Help:** [Discussions](https://github.com/sparrow-decider/sparrow-decider/discussions) for questions,
  [Issues](https://github.com/sparrow-decider/sparrow-decider/issues) for bugs and wrong answers.
- **Security:** [SECURITY.md](https://github.com/sparrow-decider/sparrow-decider/blob/main/SECURITY.md). Please do
  not put details in a public issue.
- **Contributing:** [CONTRIBUTING.md](https://github.com/sparrow-decider/sparrow-decider/blob/main/CONTRIBUTING.md).
  To cite, use [CITATION.cff](https://github.com/sparrow-decider/sparrow-decider/blob/main/CITATION.cff).

## Licence and credits

Apache-2.0. The nano and micro models start from
[potion-base-8M](https://huggingface.co/minishlab/potion-base-8M) (MinishLab, MIT), and tiny and small from the
[Ettin encoders](https://huggingface.co/jhu-clsp) (Johns Hopkins CLSP, MIT). The question format follows
[Strands Decider](https://github.com/strands-labs/strands-decider) (Apache-2.0). The teacher was my own
unofficial fine-tune of a 4B model, made with the open source Strands Decider project. It is not one of that
project's releases. Tests use Amazon MASSIVE (CC BY 4.0) and JevBench (MIT). Details are in
[NOTICE](https://github.com/sparrow-decider/sparrow-decider/blob/main/NOTICE).

Independent project. Not affiliated with Google, AWS or the Strands team.
