Your software keeps asking the same small questions. Sparrow picks from the answers you write, inside your own program, and gives each a probability, so unsure cases can go to an LLM or a person.

This release makes the first answer quicker to reach and "unsure" easy to handle. The models are the same as in 0.2.0.

```bash
pip install -U sparrow-decider
```

```python
from sparrow_decider import choose

r = choose("I was charged twice", "Which team?", {"billing": "charges, refunds", "travel": "flights, hotels"})
print(r.or_else("ask a person"))
```

**New**
- `choose`, `yes_no` and `score` return a value, a probability and `unsure`. The value is `None` when the model is unsure, and `or_else` gives your fallback.
- `connect()` makes the same calls in your own process or against a server. Change one argument. A server reply with an option you did not offer, or a probability outside 0 to 1, raises an error and is never returned.
- LangChain, LlamaIndex, Strands Agents, MCP and OpenAI-style clients, each with a tested example.
- A [support desk](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/guides/support-desk.md) that sends messages to a team, leaves unsure ones to a person and tunes on your corrections. On 1,002 role-played messages it was right on 54.3% as shipped and 87.7% after tuning on 1,000 labelled ones. A word-count classifier with the same labels was right on 90.2%, and the desk can compare both on your messages. Its ready-made model is cautious: on 220 new messages written by an AI agent it sent 50 to a team, 4 of them wrongly (an earlier version: 35 of 52), and about two in three messages that have a team wait for a person.
- `sparrow-decider demo` and `sparrow-decider doctor`.
- One page for [limits](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/limits.md) and one for [versions and support](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/versioning.md).

**Please read if you are upgrading**
- Code written for 0.2.0 with `Decider.load()` and `ask()` keeps working.
- `ask()` now refuses input it used to accept quietly: no questions, a question with no instructions, `None` or a number as the text, more than 255 options, and unknown yes/no criteria.
- `sparrow-decider serve` errors are now `{"error": {"code", "message"}}`. They were `{"error": "text"}`. Unknown routes return 404, and a body that is not JSON returns 400.
- `sparrow-decider serve` now needs the header `Content-Type: application/json`. curl sends another one by default, so add `-H 'Content-Type: application/json'`. It refuses calls from web pages of other sites. On 127.0.0.1 it answers only to that address and `localhost`; add other names with `--allow-host NAME`.
- The ESP32-S3 example now sizes its working memory for the nano models (73 KB, was 149 KB). For micro, build with the two settings in the ESP32 guide.
- `sparrow-decider ask` adds an `unsure` field to its output.
- **Do not use these models to approve commands, payments or deletions.** An earlier guide suggested them for gating. That advice was wrong and has been removed.
- Earlier pages called the probabilities "calibrated". We have not shown that. Treat them as a score to set a cut-off on.

**Known limits:** near chance on general yes/no judgement, no general knowledge, English only. With plenty of labelled examples, a simple text classifier does much better.

**Model files:** the two nano models and the pico example are attached. micro, tiny and small are on the [v0.1.0 release](https://github.com/sparrow-decider/sparrow-decider/releases/tag/v0.1.0) and on [Hugging Face](https://huggingface.co/sparrow-decider).

The full list is in the [changelog](https://github.com/sparrow-decider/sparrow-decider/blob/main/CHANGELOG.md).

Independent project. Not affiliated with Google, AWS or the Strands team.
