Every Python and terminal sample below that shows an output was run on 2026-12-24 with version 0.5.0 on a Mac. The output is what it printed, with timings removed. The two C samples were run from a clone of the repository.

Code written for 0.2.0, with `Decider.load()` and `ask()`, keeps working. [Several questions at once](#ask-several-questions-about-one-text) still uses `ask`.

**Where to start**

| You want to | Go to |
|---|---|
| See it work | [1. What it is](#1-what-it-is) |
| Know if it suits your problem | [2. When to use it](#2-when-to-use-it-and-when-not-to) |
| Get better answers | [3. Writing good questions](#3-writing-good-questions) |
| Decide when to trust an answer | [4. Probabilities and thresholds](#4-probabilities-and-thresholds) |
| Add it to something you already run | [5. Beside an LLM, agent, router or rules engine](#5-beside-an-llm-agent-router-or-rules-engine) |
| Send images, audio or documents | [6. Documents, images and audio](#6-documents-images-and-audio) |
| Run it on a microcontroller | [7. On a device](#7-on-a-device) |
| Use or update a starter pack | [8. Packs](#8-packs), [9. Updates and rollback](#9-updates-and-rollback) |
| Know what happens to your data | [10. Privacy and security](#10-privacy-and-security) |
| Fix a problem | [11. Troubleshooting](#11-troubleshooting) |
| Look something up | [FAQ](/faq/), [12. Glossary](#12-glossary) |

## 1. What it is

Your software keeps asking the same small questions. Which team gets this ticket? Which tool fits this request? What should the robot do next?

You write the question and the answers you will accept. Sparrow picks one and gives each a probability. When it is unsure, your code can ask an LLM or a person.

```bash
pip install sparrow-decider
```

```python
from sparrow_decider import connect

d = connect()
tools = {"flights": "search and book flights", "refunds": "refund a payment",
         "weather": "forecasts for a city", "calendar": "create or move meetings"}
r = d.choose("I was charged twice for order 1182, I want my money back", "Which tool fits this request?", tools)
print(r.value, r.probability)
print(r.or_else("ask a person"))
```

```text
refunds 0.9782
refunds
```

That ran on a CPU, with a 2.2 MB model that comes inside the package. It needed no account, API key or GPU. It is one example and says nothing about accuracy on your data. Section 4 shows how to check that.

`connect()` reads the model once. Keep `d` and use it for every question. `value` is `None` when the model is unsure, and `or_else` gives your fallback.

`sparrow-decider demo` shows three examples without any code. `sparrow-decider doctor` checks your Python version, numpy, the models and the optional extras, and says what to fix.

Models like this are called **decision models**. An LLM writes text. A decision model chooses from the answers you give it.

### The three kinds of question

| Kind | Call | You give | You get |
|---|---|---|---|
| Pick one | `choose` | Your options, each with a description | One of your options |
| Score | `score` | Your levels, lowest first | A position on your scale |
| Yes/no | `yes_no` | Only the question | The probability of yes |

Start with pick one. The small open source models are near chance on general yes/no questions, so avoid those until you have tested your own.

### The models

| Model | Size | Reads | Runs on | Status |
|---|---|---|---|---|
| pico | About 2 KB per question | Sensor values. Its questions are fixed when you compile it | A microcontroller | Open source |
| nano-general | 2.2 MB | Text | CPU, ESP32-S3 | Open source, in the package |
| nano-robot | 1.11 MB | Text with sensor readings | CPU, ESP32-S3 | Open source, in the package |
| micro-general | 7.6 MB | Text | CPU | Open source, separate download |
| tiny-general | 17.9 MB | Text | CPU | Open source, separate download, experimental |
| small-general | 47 MB | Text | CPU | Open source, separate download, experimental |
| The server | For larger open models, built on Google Gemma 4 open weights | Text, documents and images | Your own GPU | **In development.** You cannot install it yet |

Those larger models are built on Google's work, but this project is not affiliated with Google.

A larger model is not always better at your question. Test two sizes on your own examples before you choose.

**Next:** check that your problem suits it.

## 2. When to use it, and when not to

### Good fit

- You know the question in advance, and the answers fit in a list.
- It is asked often, or it must be answered where there is no network.
- A wrong answer can be caught by a fallback, a second check or a person.
- You can collect real examples to test it. A few hundred is a sensible start; that is our judgement, not a measured minimum.

### Poor fit, and what to use

| Your case | Use |
|---|---|
| Writing, summarising, conversation, long reasoning | An LLM |
| Exact rules, such as "refunds over 500 need approval" | An if-statement. It is right every time |
| One question that never changes, with about 200 labelled examples or more | A word-count classifier. On our role-played support test it did as well or better from 200 labels on: 80.5% against 77.2% for tuned nano |
| No labelled examples, and about 30 MB is fine | An embedding lookup. On our test it was right on 414 to 428 of 600 requests, where nano-general was right on 300 |
| General yes/no judgement | A larger model or an LLM |
| Low volume, and your data may leave your systems | A small hosted LLM or a hosted decision API. It will usually cost less than running a GPU |
| Approving or blocking dangerous commands | Hard rules and a person. Do not use the small models for this |
| Credit, health, jobs or liberty | A person decides. Do not automate these with Sparrow |
| The only safety stop on a machine | A proper safety system |

### What we measured, including where it loses

| Test | Result | Conditions |
|---|---|---|
| Sending requests to one of 18 subjects it was not trained on | nano-general is right on 300 of 600. At a cut-off of 0.9 it answers 72 of the 600 and is right on 70 of those 72 | Amazon MASSIVE, English |
| The same 600 requests, embedding lookup with no training | Right on 414 to 428 of 600, so ahead of nano-general | An open embedding of about 30 MB. One run each, accuracy only |
| The same test, all five downloadable text models | 0.37 to 0.67 right, against 0.86 for the open 2B model | 600 requests |
| Mixed public tasks | nano-general gets 122 of 231 right. The open 2B model gets 180 | JevBench, a public set of test tasks for decision models. Our own local scoring, not leaderboard scores |
| Yes/no questions in that set | Every small model is near chance | 74 items |
| Robot decisions | nano-robot gets 36 of 55 right. The open 2B model gets 40 | Our own test set. One item is 1.8 points |

The 2B model is [Strands Decider](https://github.com/strands-labs/strands-decider), an open source project we build on and are not affiliated with. It needs far more memory than the small models.

**Next:** write your first question.

## 3. Writing good questions

The small models match the words in the text to the words in your question and options. They hold no general knowledge and mostly lose word order and negation. Clear option text does more for them than anything else you can change.

### Describe every option

```python
from sparrow_decider import connect

d = connect()
names_only = {"billing": "", "technical": "", "shipping": ""}
described = {"billing": "charges, invoices, refunds",
             "technical": "app errors, crashes, login problems",
             "shipping": "parcel, delivery, tracking, late orders"}

def pick(text, options):
    r = d.choose(text, "Which team should handle this message?", options)
    return r.best, round(r.probability, 2)

for text in ["The app crashes when I open settings", "Where is my parcel?"]:
    print(text)
    print("  names only:", *pick(text, names_only), "| described:", *pick(text, described))
```

```text
The app crashes when I open settings
  names only: shipping 0.47 | described: technical 0.99
Where is my parcel?
  names only: shipping 0.76 | described: shipping 0.99
```

With names alone, the crash went to shipping. Use the words your users would use.

### Give it a way out

If no option fits, the model still has to spread its probability over the options it was given, and one can come out looking sure.

```python
from sparrow_decider import connect

d = connect()
teams = {"billing": "charges, invoices, refunds", "technical": "app errors, crashes, login problems",
         "shipping": "parcel, delivery, tracking, late orders"}
with_other = {**teams, "other": "none of these, thanks, or small talk"}

def pick(text, options):
    r = d.choose(text, "Which team should handle this message?", options)
    return r.best, round(r.probability, 2)

for text in ["Thanks, that is all for today", "I need to get to Delhi on Monday morning"]:
    print(text)
    print("  without other:", *pick(text, teams), "| with other:", *pick(text, with_other))
```

```text
Thanks, that is all for today
  without other: shipping 0.57 | with other: other 0.69
I need to get to Delhi on Monday morning
  without other: technical 0.45 | with other: other 0.59
```

An "other" option helped on these two messages. It will not catch everything, and it can make things worse:
when a tester added a described catch-all to a list of tools, it took requests away from the right tools and
still missed requests that fitted nothing. The threshold is the safer start: an unsure answer is the nearest thing to a
"none of these" that you get. It is not a reliable one, and a tuned model is more sure on off-topic text, not
less: `sparrow-decider tune` and `eval` take `--off-topic FILE.csv` and count how many such rows come back
sure. If you add an "other" option, check both ways on your own rows with `sparrow-decider eval`.

### Describe the levels of a score

```python
from sparrow_decider import connect

d = connect()

def level(levels):
    r = d.score("Love the new colours, thanks", "How urgent is this?", levels)
    return r.label, round(r.probability, 2)

print("bare levels:     ", *level(["can wait", "today", "right now"]))
print("described levels:", *level(["thanks or feedback, can wait", "a question, answer today",
                                   "broken, down or losing money, right now"]))
```

```text
bare levels:      right now 0.99
described levels: thanks or feedback, can wait 0.8
```

The first answer is badly wrong and has a very high probability. A high probability does not prove that a question is well written.

### Checklist

- [ ] One decision per question. Split "is it urgent and about billing?" into two.
- [ ] Options do not overlap. If two people would choose differently, rewrite them.
- [ ] Every option has a short description in the words users write.
- [ ] A message that fits none is handled: by the threshold, or by an "other" option you have checked on your own rows.
- [ ] The facts needed are in the text you send. The model cannot look anything up.
- [ ] Sensor readings are one per line, as `battery: 6%`, and go to `nano-robot`.
- [ ] Long text is cut to the part that matters. The bundled models read the first 512 tokens (roughly 350 to 400 English words) and ignore the rest, with a warning.
- [ ] Positive wording. Avoid "is this not a refund?".
- [ ] You tried it on real messages, including awkward ones.

### Ask several questions about one text

```python
from sparrow_decider import connect

d = connect()
answers = d.ask("I was charged twice for order 1182, I want my money back", {
    "team": {"type": "choice", "instructions": "Which team should handle this message?",
             "criteria": {"billing": "charges, invoices, refunds", "technical": "app errors, crashes"}},
    "urgency": {"type": "score", "instructions": "How urgent is this?",
                "criteria": ["thanks or feedback, can wait", "a question, answer today",
                             "broken, down or losing money, right now"]},
})
print(answers["team"]["choice"], round(answers["team"]["probabilities"]["billing"], 2))
print(answers["urgency"]["score"])
```

```text
billing 0.92
1.9749
```

`ask` uses the same question format as the HTTP API. The urgency answer is a number because a score question returns the average level: 0 is the lowest, 2 the highest here.

**Next:** decide when an answer is sure enough to act on.

## 4. Probabilities and thresholds

### What you get back

`choose`, `score` and `yes_no` each return an answer with these fields:

| Field | Meaning |
|---|---|
| `value` | The answer, or `None` when unsure |
| `best` | The likeliest answer, sure or not |
| `probability` | The probability of `best` |
| `unsure` | `True` when `probability` is under the threshold |
| `or_else(x)` | `value`, or `x` when unsure. `x` can be a function |

The default threshold depends on the number of options. It is a judgement, not a fitted value, and you can set your own with `min_probability`:

| Options | 2, or yes/no | 3 | 4 | Many |
|---|---|---|---|---|
| Default `min_probability` | 0.70 | 0.60 | 0.55 | Falls towards 0.40 |

`score` also has `label`, the level it picked, and its `value` is the average level. `yes_no` also has `p_yes`, the probability of yes.

A probability is a score to compare and to set a threshold on. We have not shown that 0.9 means "right nine times in ten" for these models. No calibration error has been published for the bundled models.

### The threshold

Your code compares the top probability with a threshold you choose. Below it, call your fallback.

```python
from sparrow_decider import connect

d = connect()
tools = {"flights": "search and book flights", "refunds": "refund a payment",
         "weather": "forecasts for a city", "calendar": "create or move meetings"}

def route(text, threshold):
    r = d.choose(text, "Which tool fits this request?", tools, min_probability=threshold)
    return "unsure, best guess " + r.best if r.unsure else r.value

print("at 0.60:", route("I need to get to Delhi on Monday morning", 0.60))
print("at 0.70:", route("I need to get to Delhi on Monday morning", 0.70))
```

```text
at 0.60: calendar
at 0.70: unsure, best guess calendar
```

The right answer was flights. A threshold of 0.60 accepts this mistake, and 0.70 passes it on.

### What a higher threshold buys

A higher threshold gives fewer answers, and more of them are right. In the 18-subject test, nano-general was right on 300 of 600 with no threshold. At 0.9 it answered 72 and was right on 70. The other 528 would go to your fallback.

In an easier test, picking the intent once the subject is known, it was right on 320 of 544 with no threshold. At 0.7 it answered 178 of the 544 and was right on 154 of those.

Confident wrong answers still happen. A cut-off reduces them and does not remove them: in these two tests, 2 of the 72 and 24 of the 178 answers above the cut-off were wrong.

Your numbers will differ. Measure them.

### Choose a threshold from your own examples

1. Collect real cases, picked at random, and have a person write the right answer for each.
2. Put a cost on a wrong answer and on passing a case to your fallback.
3. Try several thresholds and take the one with the lowest cost.
4. Check that threshold on cases you did not use in step 3.

```python
from sparrow_decider import connect

WRONG, PASSED_ON = 10, 1          # what each costs you, in any unit
TEAMS = {"billing": "charges, invoices, refunds", "technical": "app errors, crashes, login problems",
         "shipping": "parcel, delivery, tracking, late orders"}
cases = [("I was charged twice", "billing"), ("Where is my parcel?", "shipping"),
         ("The app crashes on start", "technical"), ("My invoice has the wrong name", "billing"),
         ("I cannot log in", "technical"), ("The box arrived broken", "shipping"),
         ("Can I pay by bank transfer?", "billing"), ("Nothing loads after the update", "technical"),
         ("The driver never came", "shipping"), ("Please cancel my plan", "billing")]

d = connect()
results = [(d.choose(text, "Which team should handle this message?", TEAMS), label) for text, label in cases]
print("threshold  answered  right  cost")
for t in (0.0, 0.5, 0.6, 0.7, 0.8, 0.9):
    kept = [r.best == label for r, label in results if r.probability >= t]
    cost = WRONG * (len(kept) - sum(kept)) + PASSED_ON * (len(cases) - len(kept))
    print(f"{t:9.1f}  {len(kept):8}  {sum(kept):5}  {cost:4}")
```

```text
threshold  answered  right  cost
      0.0        10      7    30
      0.5         9      7    21
      0.6         7      7     3
      0.7         7      7     3
      0.8         7      7     3
      0.9         7      7     3
```

From version 0.5.0, `sparrow-decider eval FILE.csv` prints this kind of table for your own labelled rows, with a word-count classifier beside it.

Ten made-up cases show how the script works. They are far too few to pick a real threshold. Use a few hundred, and look at the mistakes as well as the counts.

### Probability and confidence

A pick-one answer from `ask` or the HTTP server also has a field called `confidence`. It rescales the top probability so that a pure guess is 0 and certainty is 1:

```text
confidence = (probability - 1/n) / (1 - 1/n)        n = number of options
```

With two options, a probability of 0.82 is a confidence of 0.64. A pack's `min_confidence` uses this scale. The thresholds in this guide use the probability. Do not copy a number from one to the other.

### When to check again

Repeat the test when you change the question, the options or the model version, and when your traffic changes. Keep reviewing a small random share of the sure answers. If you review only the unsure ones, you will never see the confident mistakes.

**Next:** connect it to the rest of your system.

## 5. Beside an LLM, agent, router or rules engine

Sparrow takes the small questions with a known list of answers. Your LLM keeps the writing and the hard reasoning, and gets the cases Sparrow is unsure about.

### Beside an LLM

```python
from sparrow_decider import connect

d = connect()
TOOLS = {"flights": "search and book flights", "refunds": "refund a payment",
         "weather": "forecasts for a city", "calendar": "create or move meetings"}

def ask_llm(text, guess):         # put your own LLM call here
    return f"LLM decides (best guess was {guess})"

def route(text):
    r = d.choose(text, "Which tool fits this request?", TOOLS, min_probability=0.70)
    return ask_llm(text, r.best) if r.unsure else r.value

print(route("Will it rain in Chennai tomorrow?"))
print(route("I need to get to Delhi on Monday morning"))
```

```text
weather
LLM decides (best guess was calendar)
```

### Beside a rules engine

Run the exact rules first. Use the model only for what the rules cannot express, and send the rest to a person.

```python
from sparrow_decider import connect

d = connect()
QUEUES = {"billing": "charges, invoices, refunds", "technical": "app errors, crashes, login problems",
         "shipping": "parcel, delivery, tracking, late orders"}

def queue_for(ticket):
    if ticket["amount"] > 500:                       # exact rule: always wins
        return "manager"
    r = d.choose(ticket["text"], "Which team should handle this message?", QUEUES, min_probability=0.80)
    return r.or_else("person")

print(queue_for({"amount": 900, "text": "I want a refund"}))
print(queue_for({"amount": 20, "text": "Where is my parcel?"}))
print(queue_for({"amount": 0, "text": "Hello?"}))
```

```text
manager
shipping
person
```

### In an agent

Put a routing decision in your own code before the LLM call where you can. If the agent itself should decide when to ask, wrap a function like `route` above as one of its tools. Or use the ready-made tools:

```python
from sparrow_decider.integrations.langchain import sparrow_tools   # pip install "sparrow-decider[langchain]"

tools = sparrow_tools()           # pass to llm.bind_tools(tools) or your agent
print([t.name for t in tools])
print(tools[0].invoke({"text": "I was charged twice", "question": "Which team should handle this?",
                       "options": {"billing": "charges, invoices, refunds", "travel": "flights, hotels"}}))
```

```text
['sparrow_choose', 'sparrow_yes_no', 'sparrow_score']
{'answer': 'billing', 'probability': 0.9626, 'best_guess': 'billing'}
```

| Framework | Install | Import |
|---|---|---|
| LangChain | `sparrow-decider[langchain]` | `sparrow_decider.integrations.langchain` |
| LlamaIndex | `sparrow-decider[llamaindex]` | `sparrow_decider.integrations.llamaindex` |
| Strands Agents | `sparrow-decider[strands]` | `sparrow_decider.integrations.strands` |
| MCP hosts | `sparrow-decider[mcp]` | Run `sparrow-decider mcp` |
| OpenAI-style clients | none needed | `sparrow_decider.integrations.router` |

**Do not use the small models to approve or block an agent's actions.** They are too weak at that kind of judgement. Keep deny lists, spending limits and human approval in code.

### As a model router

A pick-one question can choose between a small and a large chat model. Use it only after you have tested it on your own messages.

Try a rule on message length first. In our test a fine-tuned router did no better for the money than a rule on prompt length. That router was a larger model tuned for the task, and it is [in development](/tools/#routers). The bundled model has not been tested on this job.

```python
from sparrow_decider.integrations.router import ModelRouter

router = ModelRouter({"small-model": "greeting, thanks or small talk",
                      "large-model": "write code, debug an error, or analyse data"}, default="large-model")
for text in ["thanks, have a nice day!", "debug this python error in my code", "what about the other one?"]:
    print(text, "|", router.pick(text).model)
```

```text
thanks, have a nice day! | small-model
debug this python error in my code | large-model
what about the other one? | small-model
```

The last answer shows a limit: the router reads only the newest message, so a short follow-up to a hard question can go to the small model.

### Over HTTP

Start a local server. It holds one model and has no login and no encryption, so keep it on 127.0.0.1. Behind a proxy it can run as a small service on one machine; the "Run it as a service" guide in the repository has a systemd unit and a container file.

```bash
sparrow-decider serve --port 8000
```

Then, from another terminal:

```bash
curl -s http://127.0.0.1:8000/v1/systemone -H 'content-type: application/json' -d '{
  "state": "My invoice is wrong",
  "questions": {"team": {"type": "choice", "instructions": "Which team should handle this message?",
    "criteria": {"billing": "charges, invoices, refunds", "technical": "app errors, crashes"}}}}'
```

```text
{"model": "sparrow-nano-general-v1.1", "answers": {"team": {"type": "choice", "choice": "billing", "probabilities": {"billing": 0.985, "technical": 0.015}, "confidence": 0.97}}, "usage": {"input_tokens": 0, "output_tokens": 0}}
```

From Python, the calls are the same as before. Only `connect` changes:

```python
from sparrow_decider import SparrowError, connect

teams = {"billing": "charges, invoices, refunds", "technical": "app errors, crashes"}
try:
    with connect("http://127.0.0.1:8000", timeout=5) as d:
        print(d.choose("My invoice is wrong", "Which team should handle this message?", teams).or_else("person"))
except SparrowError as e:
    print("no answer, use the fallback:", e)
```

```text
billing
```

Our server for larger models, in development, is being built to accept the same request. A larger model gives different probabilities, so set your thresholds again.

**Next:** other kinds of input.

## 6. Documents, images and audio

**In development.** The open source models read text only and refuse anything else. The rest of this section describes [the server](/server/), which cannot be installed yet.

### Documents

Today, extract the text yourself and send the part that matters. Remember the 512-token limit of the bundled models.

The server will also pull fields out of a document, such as an invoice number. The method picks a piece of the original text, so the answer is always text that is in the document. It can still be the wrong piece, or too long.

What we measured on 200 SQuAD 2.0 questions, on one A100, one at a time, without fine-tuning:

| Model | F1 score | Time per question (p50) |
|---|---|---|
| Small (Gemma 4 E2B), on our server | 70.6 | 74 ms |
| Large (26B-A4B) | 86.4 | Not shown. It ran on a different server |

The small model is weaker when the answer is in the text: 57.9 against 85.3. When the answer is missing they are close: 84.4 against 87.5. The test had 104 questions with an answer and 96 without. p50 means half the questions finished within that time.

Very long documents are slow. One long contract took 2.28 s on our server.

### Images and audio

These results come from the open Gemma 4 E4B decision model running on open source Python code, without fine-tuning, in one run on one L40S. They are not results of our server. On 118 image questions our server gave the same answer as that code every time. Our server does not accept audio yet: it answers audio requests with an error.

| Input | Question | Right | Chance | Clips or questions |
|---|---|---|---|---|
| Photo | Is this object in the picture? (POPE) | 83.7% | 50% | 600 |
| Photo | Harder photo questions (NaturalBench) | 75.3% | about 50% | 1,200 |
| Speech | Which of 10 words was said? | 92.8% | 10% | 400 |
| Speech | Does the clip contain this word? | 94.0% | 50% | 400 |
| Everyday sounds | Which of 5 sounds is this? | 49.5% | 20% | 400 |

Good uses to test: is the part in the photo, did the caller say the agreed word. Poor uses: naming everyday sounds, exact counting, and anything where one wrong answer is costly. On speech, the model was right more often than its probability suggested, so a threshold copied from text will be wrong.

One clip of a person saying "no" got 0.76 for "does the speaker say yes?".

A server that cannot read a file must refuse the request; it must never answer as if the file were not there.

**Next:** run it where there is no network.

## 7. On a device

| Your input | Use | Measured on one ESP32-S3 board |
|---|---|---|
| Sensor values, questions fixed when you build | pico | 9.3 microseconds to pick one of 5 actions. 14.3 microseconds if you also want the probabilities |
| Text, or questions that change | nano-general | 3.8 ms median, 8.0 ms at the 95th percentile, 155 questions |
| Text with sensor readings | nano-robot | 3.5 ms median, 7.4 ms at the 95th percentile, 155 questions |

The board ran at 240 MHz with 16 MB of flash and 8 MB of PSRAM. On the chip, nano-general gave the same answer as the desktop version on 152 of 155 questions and nano-robot on 150 of 155. That is agreement between two builds, and says nothing about being right.

### Try the robot model on your computer first

```python
from sparrow_decider import connect

robot = connect("nano-robot")
actions = {"continue": "keep driving toward the goal", "slow": "reduce speed and keep going",
           "stop": "halt immediately", "dock": "go back to the charging dock", "replan": "plan a new route"}
for state in ["battery: 6%\nfront_obstacle_m: 7.0\npath: clear",
              "battery: 80%\nfront_obstacle_m: 0.2\npath: blocked",
              "battery: 80%\nfront_obstacle_m: 7.0\npath: clear"]:
    r = robot.choose(state, "What should the robot do next?", actions, min_probability=0.60)
    print(state.replace("\n", ", "), "|", r.or_else("unsure, keep the last action"), round(r.probability, 2))
```

```text
battery: 6%, front_obstacle_m: 7.0, path: clear | dock 0.99
battery: 80%, front_obstacle_m: 0.2, path: blocked | stop 0.99
battery: 80%, front_obstacle_m: 7.0, path: clear | unsure, keep the last action 0.43
```

The third case is an easy one for a person, and the model is unsure about it. Decide what your device does when unsure before you ship it.

Send every reading each time. When one is missing, this model can give a wrong answer with a very high probability. See [a sensor reading is missing](/limits/#missing-reading).

### Pico: compile a decision into C

You describe the sensors, the rules in plain words and the questions in a JSON file. A larger model labels thousands of sampled readings, and the compiler turns each question into a small C function. The full steps are in `docs/quickstart/pico.md`. The labelling step downloads a 2B model and is best done on a GPU, so it was not run here.

The repository includes a compiled example for a rover. This runs it on your computer, from a clone of the repository:

```bash
cat > rover_test.c <<'C'
#include <stdio.h>
#include "sparrow_pico_rover.h"

int main(void) {
    rover_state s = {.battery = 6, .front_obstacle_m = 7, .goal_m = 30, .path = ROVER_PATH_CLEAR};
    float p[5];
    rover_action(&s, p);
    int k = rover_action_argmax(&s);
    printf("%s %.2f\n", rover_action_options[k], p[k]);
    return 0;
}
C
cc -O2 -I c/examples/esp32s3_robot/main rover_test.c -lm -o rover_test && ./rover_test
```

```text
dock 0.81
```

On 600 held-out simulated states, the compiled rover model follows its written rules 94.0% of the time. The public Strands Decider 2B, which taught it, scores 94.2%. If your rules are few and exact, keep the if-statements: they will be right every time.

### Nano: text on a microcontroller

The C runtime is one source file and one header, and does not allocate memory. This packs the bundled model and runs it on your computer, from a clone of the repository:

```bash
python c/tools/pack.py python/sparrow_decider/models/sparrow-nano-general-v1.1.sparrow -o nano.spb
cat > nano_test.c <<'C'
#include <stdio.h>
#include "sparrow.h"

static unsigned char blob[4 << 20];
static sparrow_model model;
static sparrow_ctx ctx;

int main(void) {
    FILE *f = fopen("nano.spb", "rb");
    size_t n = fread(blob, 1, sizeof blob, f);
    fclose(f);
    if (sparrow_load(&model, blob, n) != SPARROW_OK) return 1;
    sparrow_option teams[] = {{"billing", "charges, invoices, refunds"}, {"technical", "app errors, crashes"}};
    float conf;
    int k = sparrow_choice(&model, &ctx, "My invoice is wrong", "Which team should handle this message?", teams, 2, &conf);
    printf("%s, confidence %.2f\n", teams[k].name, conf);
    return 0;
}
C
cc -O2 -I c/sparrow/include nano_test.c c/sparrow/src/sparrow.c -lm -o nano_test && ./nano_test
```

```text
nano.spb: 2.526 MB
billing, confidence 0.97
```

To flash a real board, follow `docs/quickstart/esp32.md`. That step was not run here because it needs a board.

### Before you ship a device

- [ ] The device has a safe action for "unsure" and for a failed model load.
- [ ] A separate safety stop works with the model switched off.
- [ ] You tested on the board. Small rounding differences can change close answers.
- [ ] Sensor values outside the range in the spec are handled before the model sees them.
- [ ] The model version is recorded in the firmware.

**Next:** packs.

## 8. Packs

**In development.** A starter pack is a ready-made set of questions and answers for one job, with suggested thresholds, saved as one file that can be signed. It can also carry a tuned model layer.

| File in a pack | What it holds |
|---|---|
| `pack.json` | Questions, thresholds, the exact base model version, status |
| `card.md` | What it is for, limits, evidence |
| `calibration.json` | Optional. Temperature settings and how they were fitted. If it is missing, read each probability as a score, not as a hit rate |
| `adapter.safetensors` | Optional. The tuned layer |
| `SHA256SUMS`, `SHA256SUMS.sig` | Proof that nothing changed since it was signed |

Six starter packs exist. One starter pack has a first result: the support pack's own seven-team question was right on 71.6% of 721 role-played messages, with no fine-tuning. The other five have no accuracy result, and their thresholds are the author's starting guesses. None is signed with a release key yet.

Read a pack's status before you rely on it:

| Status | Means |
|---|---|
| `preview` | The questions are written. Nothing has been measured |
| `measured` | `card.md` holds a measured result. Read its conditions, then test on your own data |

A signature shows who made a pack and that nobody changed it. It does not show that the pack is accurate.

You cannot install a pack yet.

**Next:** move to a new version safely.

## 9. Updates and rollback

A new version can change answers even if it is better on average. Treat every update as a change to your software.

### The package and its models

Model names carry a version. Use the full name, so that a package update cannot switch models without you noticing:

```python
from sparrow_decider import available_models, connect

print(available_models())
print(connect("sparrow-nano-general-v1.1").name)
```

```text
['sparrow-nano-general-v1.1', 'sparrow-nano-robot-v1.2']
sparrow-nano-general-v1.1
```

To update:

1. Pin the version you run now, for example `sparrow-decider==0.5.0`.
2. Install the new version somewhere else.
3. Run your saved test cases on both. Compare the answers that changed, one by one.
4. Set thresholds again if the model changed.
5. Switch over. Keep the old version pinned in a note until you are happy.

To go back, install the old version again.

### Packs

**In development.** Old versions will stay on disk, so that you can go back to one.

### Sparrow Loop

**In development.** Sparrow Loop will let you collect corrections from your own traffic, test a new version on cases it has not seen, and switch only when a named person approves. Nothing changes in live use without that approval. An early test with a small model on two public datasets did not meet the bar we had set, so we do not claim that it makes a model better.

**Next:** check what happens to your data.

## 10. Privacy and security

### Open source package

- The model runs inside your own program. The text you judge is not sent anywhere.
- There is no account, key or usage reporting.
- `pip` and the optional model downloads do contact PyPI and Hugging Face.

You can check the first point yourself. This blocks all outgoing connections and still gets an answer:

```python
import socket

def blocked(*args, **kwargs):
    raise RuntimeError("something tried to use the network")

socket.socket.connect = blocked

from sparrow_decider import choose
print(choose("My invoice is wrong", "Which team?", {"billing": "charges, invoices, refunds", "technical": "app errors, crashes"}).value)
```

```text
billing
```

`sparrow-decider serve` has no login and no encryption. Anyone who can reach its address can use it. Leave it on 127.0.0.1, or put your own proxy with a login in front.

### The server

**In development.** We do not host anything. When the server is released, you will run it on your own GPU, in your own cloud account or your own building. We have not yet run the network test that would show no data leaves it, so check this yourself before you send anything sensitive.

What the design says:

| Item | Design |
|---|---|
| Decision log | Records the question name, answer, probabilities, versions and a hash of the input |
| Your input text in that log | Off unless you turn it on |
| Console activity log | Holds a hash and a length, never the text. A short or guessable text can still be recognised from its hash |
| Licence check | A signed file checked offline when the server starts |
| Console | Listens only on this computer unless you set a password |

### Your side

- Send only the fields the decision needs. Remove names and account numbers if they do not matter.
- Text from outside can be written to steer a model. Do not let one answer trigger something you cannot undo.
- Tell people when a machine decides something about them, if your rules or laws require it.

[How to report a security problem](/contact/#security). Do not put the details in a public issue.

**Next:** fix a problem.

## 11. Troubleshooting

| What you see | Why | What to do |
|---|---|---|
| `cannot import name 'connect'` | You have version 0.2.0 | `pip install -U sparrow-decider` |
| `no model 'nano-robt'; available: ...` | The name is wrong, or that model is not downloaded | Pick a name from the list. For micro, tiny and small, put the `.sparrow` file in `~/.cache/sparrow-decider` |
| `a choice question needs criteria ... at least 2` | Fewer than two options, or more than 255 | Change the list |
| `question ... needs instructions` | The question text is empty. 0.2.0 accepted that quietly | Write the question |
| The end of a long text has no effect | nano and micro read only the first 512 tokens, and warn about the rest | Send the part that matters |
| `send the header Content-Type: application/json` | The local server needs it, and curl sends another one by default | Add `-H 'content-type: application/json'` |
| `this server does not answer for host ...` | A server on 127.0.0.1 answers only to that address and `localhost` | Use one of those, or add `--allow-host NAME` to `sparrow-decider serve` |
| `Address already in use` | Something else uses the port | `sparrow-decider serve --port 8001` |
| The shell passes `\n` as two characters | Plain quotes do not make a line break | Use `$'battery: 6%\npath: clear'` |

### The answer is wrong

Work through these in order, and stop when it is good enough:

1. Look at the probability. If it is low, raise the threshold and let the fallback take it.
2. Rewrite the option descriptions with the words in the message that failed.
3. Add an "other" option, and check with `sparrow-decider eval` that it helps on your rows.
4. Turn a yes/no question into pick one, with a description for each side.
5. Try another model. Use `nano-robot` for readings, and a larger model for varied text.
6. Give that question to an LLM or a trained classifier. For some questions this is the right end point.

Rerun all your test cases after each change. A fix for one message often breaks another.

### Ask for help

Open an issue at https://github.com/sparrow-decider/sparrow-decider/issues with the output of `sparrow-decider doctor`, the text, the question, the options, what you got and what you expected. Remove private data first.

**Next:** read the [FAQ](/faq/), or look up a word below.

## 12. Glossary

| Term | Meaning |
|---|---|
| Adapter | A small tuned layer added to a base model |
| Base model | The open model a larger one is built on |
| Confidence | The top probability rescaled so that a guess is 0 and certainty is 1 |
| Console | A web page for trying packs and testing them on your data. In development |
| Criteria | In the HTTP format, the options or levels you allow |
| Decision model | A model that chooses from answers you give it and does not write text |
| Fallback | What your code does when the model is unsure |
| Held-out cases | Examples kept aside and never used for tuning, so a test on them is fair |
| Noul | The name for a yes/no question in the HTTP format |
| p50, p95 | Half the requests finished within the p50 time. 95 in 100 finished within the p95 time |
| Pack | Questions, thresholds and evidence for one job, saved as one file that can be signed. In development |
| Server | Our server for larger open decision models, for your own GPU. In development; it cannot be installed yet |
| State | The text or readings the question is about |
| Temperature | A setting that spreads out or sharpens the probabilities. It does not change which answer comes first |
| Threshold | The lowest probability you will act on |
| Token | A piece of a word. English averages a little more than one per word |
| Unsure | The top probability is under the threshold |
