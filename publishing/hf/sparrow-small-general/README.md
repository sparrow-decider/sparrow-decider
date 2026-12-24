---
license: apache-2.0
library_name: sparrow-decider
pipeline_tag: text-classification
language:
  - en
base_model: jhu-clsp/ettin-encoder-68m
base_model_relation: finetune
tags:
  - sparrow-decider
  - decision-making
  - text-classification
  - encoder
  - edge
  - distillation
  - agents
  - robotics
---

# sparrow-small-general (v1.0), experimental

The largest Sparrow Decider model: 47 MB, built on the Ettin 68M bidirectional encoder. It answers
yes/no (`noul`), pick-one (`choice`) and rate-on-a-scale (`score`) questions about a text state,
with a probability for every answer. It takes 127 ms at the median on one server core with numpy only
(Intel Xeon 8488C, AWS c7i.large, one question with 4 options, a 12-word message, one run).

Part of [Sparrow Decider](https://github.com/sparrow-decider/sparrow-decider), a family of decision
models from 47 MB down to a few KB. Same question and answer shapes as
[Strands Decider](https://github.com/strands-labs/strands-decider).

> **Experimental.** This model can change its answer when only the order of the answers changes. On 200
> questions, each asked in four orders, it changed its pick on 29.0% (tiny: 34.5%; nano and micro: none).
> Start with [sparrow-nano-general](https://huggingface.co/sparrow-decider/sparrow-nano-general) or
> [sparrow-micro-general](https://huggingface.co/sparrow-decider/sparrow-micro-general). The Python package warns
> once when it loads this model.
> [Details](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/limits.md#the-order-of-the-answers)

> Independent project. Not affiliated with Google, AWS or the Strands team.

| | |
|---|---|
| Model ID | `sparrow-small-general-v1.0` |
| Tier | small (Ettin 68M encoder + pointer head) |
| File | `sparrow-small-general-v1.0.sparrow` (47 MB) |
| Input | text |
| Runs on | laptop, Raspberry Pi, Jetson |
| Runtime | Python, numpy only (no C runtime for encoder tiers) |

## Intended use

- The most general Sparrow tier: text decisions (routing, labelling, urgency) where 100 to 350
  milliseconds on a CPU are fine and no GPU or model server is available.
- Best MASSIVE domain routing of the released Sparrow models (0.673).

**Out of scope:** microcontrollers (use a nano), open-ended language far from its training data,
yes/no judgement that needs reasoning, and being the only safety mechanism on a physical system. Do not use it to approve commands, payments or deletions.

## How to use

```bash
pip install sparrow-decider huggingface_hub
```

```python
from huggingface_hub import hf_hub_download
from sparrow_decider import Decider

path = hf_hub_download("sparrow-decider/sparrow-small-general", "sparrow-small-general-v1.0.sparrow", revision="v1.0")
d = Decider.load(path)
d.ask("User: please move my 3pm meeting with Sam to Friday", {
    "tool": {"type": "choice", "instructions": "Which tool should the agent call?",
             "criteria": {"weather": "get a weather forecast", "calendar": "read or change calendar events",
                          "email": "send or read email", "search": "search the web"}},
})  # -> calendar
```

To load it by name (`Decider.load("small-general")`, `sparrow-decider --model small-general ...`),
put the file in `~/.cache/sparrow-decider/` or any folder listed in `$SPARROW_MODELS`:

```bash
hf download sparrow-decider/sparrow-small-general sparrow-small-general-v1.0.sparrow --local-dir ~/.cache/sparrow-decider
```

## Measured results

All numbers are from the project's
[bench/RESULTS.md](https://github.com/sparrow-decider/sparrow-decider/blob/main/bench/RESULTS.md) and
`site/facts.json`. Local runs, not leaderboard scores.

**Speed** (Python package 0.2.0, one core of an Intel Xeon 8488C (AWS c7i.large), one question with 4 options, one run)

| Where | Time per decision |
|---|--:|
| Server CPU, 1 core, 12-word message | 127 ms p50, 129 ms p95 |
| Server CPU, 1 core, about 180 words | 336 ms p50 |

**Quality**

| Benchmark | sparrow-small-general-v1.0 | Strands Decider 2B (public) |
|---|--:|--:|
| MASSIVE 1.1 en-US, held-out utterances: domain (600) / intent (544) | 0.673 / 0.599 | 0.86 / 0.871 |
| JevBench public, 231 tasks (local v1.5 proxy) | 122/231 | |
| RobotBench v0, 55 hand-written robot decisions | 24/55 | 40/55 |

## Limitations

- Weak on robot decisions (RobotBench 24/55); for robots use
  [sparrow-nano-robot](https://huggingface.co/sparrow-decider/sparrow-nano-robot), which is 1.11 MB and
  scores 36/55.
- Open-ended language it never trained on is still well behind the 2B (MASSIVE above).
- Yes/no judgement on JevBench is near chance at every Sparrow tier. A `noul` near 0.5 means
  "don't know".
- Peak memory is about 0.95 GB with the numpy runtime.
- English only.
- It suggests decisions. Never use it as the only safety stop on a physical system.

## Training

- **Init:** [Ettin encoder 68M](https://huggingface.co/jhu-clsp/ettin-encoder-68m).
- **Architecture:** the encoder plus a pointer head: each option's logit is a scaled dot product
  between the mean encoder state over the `<answer>` tokens and the mean over that option's span.
  One forward pass answers the question.
- **Prompt:** states, questions and numbered options rendered exactly as Strands Decider renders
  them.
- **Data:** a general decision mix. Only tasksource rows marked for commercial use were used;
  sources keep their own licences.
- **Teacher:** the author's own unofficial fine-tune of a 4B model, made with the open source Strands Decider
  project. It is not one of that project's releases. Targets are 50% teacher and 50% gold;
  one fitted temperature per question type.

Details: [research report](https://github.com/sparrow-decider/sparrow-decider/blob/main/research/REPORT.md).

## Licence and credits

- **Licence:** Apache-2.0 (see `LICENSE` and `NOTICE` in this repo).
- **Base weights:** derived from the [Ettin encoders](https://huggingface.co/jhu-clsp) (Johns
  Hopkins University CLSP), released under the MIT licence. Their copyright notice and full MIT
  text are in `LICENSE-ettin.txt` in this repo and apply to the corresponding weights.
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
  version = {0.5.0},
  url     = {https://github.com/sparrow-decider/sparrow-decider}
}
```
