---
license: apache-2.0
library_name: sparrow-decider
pipeline_tag: text-classification
language:
  - en
base_model: minishlab/potion-base-8M
base_model_relation: finetune
tags:
  - sparrow-decider
  - decision-making
  - text-classification
  - tinyml
  - embedded
  - esp32
  - microcontroller
  - static-embeddings
  - distillation
  - agents
  - robotics
---

# sparrow-nano-general (v1.1)

A 2.2 MB general-purpose decision model. It answers yes/no (`noul`), pick-one (`choice`) and
rate-on-a-scale (`score`) questions about a text state, with a probability for every answer. It takes
0.53 ms at the median on one server core with the Python package (Intel Xeon 8488C, AWS c7i.large, one
question with 4 options, an 11-word message, one run). It also runs on an ESP32-S3 microcontroller.
It is the default model of the `sparrow-decider` pip package.

Part of [Sparrow Decider](https://github.com/sparrow-decider/sparrow-decider), a family of decision
models from 47 MB down to a few KB. Same question and answer shapes as
[Strands Decider](https://github.com/strands-labs/strands-decider).

> Independent project. Not affiliated with Google, AWS or the Strands team.

| | |
|---|---|
| Model ID | `sparrow-nano-general-v1.1` |
| Tier | nano (static embeddings + MLP) |
| File | `sparrow-nano-general-v1.1.sparrow` (2.2 MB, Python) · `sparrow-nano-general-v1.1.spb` (2.53 MB packed SPB1 blob, C) |
| Input | text |
| Runs on | ESP32-S3, Raspberry Pi, laptop |
| Dependencies | numpy (Python) · C99 + libm, no malloc (C) |
| Also bundled in | `pip install sparrow-decider` (default model) |

## Intended use

- Tool and intent routing inside an agent, labelling, urgency
  scores, short text decisions on edge devices.
- Any place where a decision must be made in milliseconds without a GPU, network or model server.

**Out of scope:** open-ended language far from its training data, yes/no judgement that needs
reasoning (see Limitations), and being the only safety mechanism on a physical system. Do not use it to approve commands, payments or deletions. For
decisions over sensor numbers, prefer
[sparrow-nano-robot](https://huggingface.co/sparrow-decider/sparrow-nano-robot).

## How to use

### Python

```bash
pip install sparrow-decider
```

```python
from sparrow_decider import Decider

d = Decider.load()                       # the bundled sparrow-nano-general-v1.1
d.ask("User: please move my 3pm meeting with Sam to Friday", {
    "tool": {"type": "choice", "instructions": "Which tool should the agent call?",
             "criteria": {"weather": "get a weather forecast", "calendar": "read or change calendar events",
                          "email": "send or read email", "search": "search the web"}},
    "urgency": {"type": "score", "instructions": "How urgent is this?", "criteria": ["can wait", "today", "now"]},
})
# {"tool": {"type": "choice", "choice": "calendar", "probabilities": {...}, "confidence": ...},
#  "urgency": {"type": "score", "score": ..., ...}}
```

The exact file from this repo, pinned to a version:

```python
from huggingface_hub import hf_hub_download
from sparrow_decider import Decider

path = hf_hub_download("sparrow-decider/sparrow-nano-general", "sparrow-nano-general-v1.1.sparrow", revision="v1.1")
d = Decider.load(path)
```

CLI and HTTP server: `sparrow-decider ask "..." --choice "..." -o name=description`,
`sparrow-decider serve --port 8000` (`POST /v1/systemone`).

### C / ESP32-S3

`sparrow-nano-general-v1.1.spb` is the packed blob for the C99 runtime in
[`c/sparrow`](https://github.com/sparrow-decider/sparrow-decider/tree/main/c/sparrow) (one `.c`, one
`.h`, an ESP-IDF component). It is read in place from flash; no malloc.

```c
#include "sparrow.h"
static sparrow_model m;
static sparrow_ctx ctx;   /* working memory; keep it static */

sparrow_load(&m, blob, blob_len);            /* blob = contents of the .spb, e.g. in flash */
sparrow_option opts[] = {{"weather", "get a weather forecast"}, {"calendar", "read or change calendar events"},
                         {"email", "send or read email"}, {"search", "search the web"}};
const char *state = "User: please move my 3pm meeting with Sam to Friday";
float conf;
int k = sparrow_choice(&m, &ctx, state, "Which tool should the agent call?", opts, 4, &conf);
float p_true = sparrow_noul(&m, &ctx, state, "Is the user upset?");
```

Build with `-DSPARROW_MAX_DIM=128` to halve RAM for nano. On an ESP32-S3, follow the
[ESP32-S3 guide](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/quickstart/esp32.md);
to compile the model in as a C array use
`python c/tools/pack.py sparrow-nano-general-v1.1.sparrow -o model.spb --header nano_model.h --symbol nano_model`.

## Measured results

All numbers are from the project's
[bench/RESULTS.md](https://github.com/sparrow-decider/sparrow-decider/blob/main/bench/RESULTS.md) and
`site/facts.json`. Local runs, not leaderboard scores.

**Speed** (Python package 0.2.0, one core of an Intel Xeon 8488C (AWS c7i.large), one question with 4 options, one run)

| Where | Time per decision (p50) |
|---|--:|
| ESP32-S3, 240 MHz (int8 SIMD) | **3.8 ms** (first on-chip build: 9.6 ms) |
| Server CPU, 1 core, 11-word message | 0.53 ms p50, 0.67 ms p95 |
| Server CPU, 1 core, about 180 words | 1.29 ms p50 |

**Quality**

| Benchmark | sparrow-nano-general-v1.1 | Strands Decider 2B (public) |
|---|--:|--:|
| JevBench public, 231 tasks (local v1.5 proxy) | **122/231** | |
| MASSIVE 1.1 en-US, held-out utterances: domain (600) / intent (544) | 0.50 / 0.588 | 0.86 / 0.871 |
| RobotBench v0, 55 hand-written robot decisions | 32/55 | 40/55 |

**C parity:** on the host, the C runtime agrees with numpy on 286/286 argmaxes, max probability
difference 1e-6. On the ESP32-S3, int8 builds agree with the host on 150-155 of 155 decisions; the
few mismatches are rounding near ties.

## Limitations

- Static embeddings pool words without order: negation and multi-step reasoning are weak.
- Open-ended language it never trained on is well behind the 2B (MASSIVE routing above).
- Yes/no judgement on JevBench is near chance at every Sparrow tier. A `noul` near 0.5 means
  "don't know"; treat it that way, or use a full decider or an LLM for those questions.
- Close calls between similar options can have low confidence; read `confidence`, not just
  `choice`.
- English only. Text normalisation is exact for Latin scripts.
- It suggests decisions. Never use it as the only safety stop on a physical system.

## Training

- **Init:** potion-base-8M static embeddings, PCA-reduced to 128-d, vocabulary pruned to 16k
  pieces (every single character kept, so any word still tokenizes).
- **Architecture:** mean-pooled state / question / option vectors and an MLP (128 hidden) that
  scores every option against the state and the question.
- **Data:** a general decision mix plus generated robot decisions. Only tasksource rows marked for
  commercial use were used; sources keep their own licences.
- **Teacher:** the author's own unofficial fine-tune of a 4B model, made with the open source Strands Decider
  project. It is not one of that project's releases. Targets are 50% teacher and 50% gold on
  about 430k decisions; one fitted temperature per question type.
- **Compression:** int8 matrices with a per-row scale.

Details: [research report](https://github.com/sparrow-decider/sparrow-decider/blob/main/research/REPORT.md).

## Licence and credits

- **Licence:** Apache-2.0 (see `LICENSE` and `NOTICE` in this repo).
- **Base weights:** derived from [potion-base-8M](https://huggingface.co/minishlab/potion-base-8M)
  ([Model2Vec](https://github.com/MinishLab/model2vec), MinishLab), released under the MIT licence.
  Its copyright notice and full MIT text are in `LICENSE-potion-base-8M.txt` in this repo and apply
  to the corresponding weights.
- **Teacher and prompt format:** [Strands Decider](https://github.com/strands-labs/strands-decider)
  (Apache-2.0).
- **Evaluation only:** Amazon MASSIVE 1.1 (CC BY 4.0), JevBench (MIT).

Independent project. Not affiliated with Google, AWS or the Strands team.

## Contact

- Email: vivek@sparrowdecider.com
- Issues: https://github.com/sparrow-decider/sparrow-decider/issues
- Discussions: https://github.com/sparrow-decider/sparrow-decider/discussions

## Citation

```bibtex
@software{sparrow_decider,
  author  = {Raja P S, Vivek},
  title   = {Sparrow Decider: decision models from 47 MB down to a few KB},
  year    = {2026},
  version = {0.3.0},
  url     = {https://github.com/sparrow-decider/sparrow-decider}
}
```
