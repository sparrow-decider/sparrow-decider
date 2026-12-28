# Models

What each released model is, what it was trained on and where it fails. For the weak points in one place, see
[Limits](limits.md).

## Released models

| ID | Tier | Status | Size | Base weights | Training data | Intended use |
|---|---|---|---|---|---|---|
| `sparrow-nano-general-v1.1` | nano | Released | 2.2 MB | potion-base-8M (PCA to 128-d, 16k vocab) | general decision mix + robot | short text decisions on any device (3.8 ms on ESP32-S3) |
| `sparrow-nano-robot-v1.2` | nano | Released | 1.11 MB | potion-base-8M (PCA to 128-d, 8k vocab) | general decision mix + robot, key-value number pooling | decisions over sensor readings and operator commands (3.5 ms on ESP32-S3) |
| `sparrow-micro-general-v1.1` | micro | Released | 7.6 MB | potion-base-8M (full vocab, 256-d) | general decision mix + robot | broader text decisions |
| `sparrow-tiny-general-v1.0` | tiny | **Experimental** | 17.9 MB | Ettin encoder 32M | general decision mix | trying a middle size; not for work you rely on |
| `sparrow-small-general-v1.0` | small | **Experimental** | 47 MB | Ettin encoder 68M | general decision mix | trying the largest size; not for work you rely on |
| `sparrow-pico-rover-v1.1` | pico | Released | ~2 KB per question (501 parameters) | none | 3,000 states labelled by the public Strands Decider 2B | example compiled model for `c/examples/specs/rover.json` (9.3 µs on ESP32-S3) |

- **Experimental** means tiny and small: their answer can change when only the order of the answers changes. On 200
  questions, each asked in four orders, tiny changed its pick on 34.5% and small on 29.0%; nano and micro changed
  none ([Limits](limits.md#the-order-of-the-answers)). The Python package warns once when it loads either of them.
- **Teacher:** the text models learned from a larger model. The teacher was my own unofficial fine-tune of a 4B
  model, made with the open source Strands Decider project. It is not one of that project's releases. The
  pico rover example was taught by the public Strands Decider 2B.
- **Answers:** all text models answer `noul`, `choice` and `score` questions, with one temperature per
  question type fitted on held-out data. No calibration error is published yet, so treat a probability
  as a ranking signal and set thresholds on your own cases.

Superseded versions (nano-robot v1.0 and v1.1, nano-general v1.0, pico-rover v1.0) are listed in
[CHANGELOG.md](../CHANGELOG.md) and the research report.

## Measured quality

See [bench/RESULTS.md](../bench/RESULTS.md) and [research/REPORT.md](../research/REPORT.md).

**Headline numbers:**
- **RobotBench:** `sparrow-nano-robot-v1.2` scores 36/55 and gets 8/10 navigation calls from sensor numbers right. The public Strands Decider 2B scores 40/55 overall, but gets 3/10 on navigation.
- **MASSIVE routing:** the Sparrow models score 0.35-0.67 on domain routing, against 0.86 for the 2B. The low end, 0.35,
  is a research model that was not released; the five released text models score 0.37-0.67.
- **JevBench:** every tier is near chance on yes/no judgement tasks.

## Built with Sparrow

Two projects by the same author. Neither is part of the Python package.

| Project | What it decides | Model | Runs on | Links |
|---|---|---|---|---|
| **Ezhuthu** | which candidate fill fits a gap in a damaged Tamil inscription, or none | `ezhuthu-sparrow-decider-2b`, a 2B fine-tune | GPU, or slowly on a CPU | [app](https://ezhuthu.sparrowdecider.com), [model](https://huggingface.co/sparrow-decider/ezhuthu-sparrow-decider-2b), [code](https://github.com/Vivek0712/ezhuthu) |
| **Drone** | `continue`, `hold`, `land` or `abort`, from five readings | pico, 1,540 parameters, about 6 KB, compiled from written rules | tested on a computer only | [site](https://drone.sparrowdecider.com), [code and results](../examples/drone/README.md) |

### ezhuthu-sparrow-decider-2b

A LoRA fine-tune of the open [Strands Decider 2B](https://huggingface.co/StrandsAgents/strands-decider-2B-qwen3.5-v1-2610)
(Qwen3.5 base). It is a separate, much larger model. `pip install sparrow-decider` does not include or load it.

It ranks up to three candidate fills that retrieval and an LLM have already proposed, plus `none`. It does not read
photographs, write text or handle everyday Tamil. Its input is ISO-15919 transliteration.

```bash
pip install "strands-decider==0.2.0"      # Python 3.11 or newer; downloads the 2B base model at first use
strands-decider serve sparrow-decider/ezhuthu-sparrow-decider-2b --port 8791 --model-name ezhuthu-strands-2b-ft
```

The [model page](https://huggingface.co/sparrow-decider/ezhuthu-sparrow-decider-2b) has an example request to send.

MEASURED on 413 gaps from inscriptions held out of training, 2 November 2026. "Matches" means the same text the DHARMA
editors supplied. That is expert judgement, and it may not be what the stone said.

| Same requests for each model | Matches |
|---|--:|
| This model, choosing among three candidates | 226 of 413 (54.7%) |
| Strands Decider 2B before fine-tuning | 172 of 413 (41.6%) |
| Highest score possible, because the right text is not always among the three | 249 of 413 (60.3%) |

- On an older 60-gap test in a request format it was not trained on, it matched 24. A general hosted model matched 27.
- The app also sends hard gaps to a second LLM. That full setup has not been scored on the 413 gaps.
- The app's hosted copy of this model was taken down on 21 December 2026, so the app page may not be using it now.
  The model itself is still on Hugging Face.
- Weights: Apache-2.0. Training texts come from the [DHARMA project](https://dharmalekha.info) (ERC grant 809994) and the
  editors of each edition, mostly CC BY-SA 4.0.

## Maths threads

numpy hands matrix products to a maths library (OpenBLAS in the Linux wheels), and that library starts one
thread for each core it sees. For these small models the threads cost more than they save.

What we measured, in a python:3.12-slim container with 14 cores on an Apple-silicon laptop, numpy 2.5.5. A
container on a laptop is not a publishable speed, and none of this was measured on bare metal:

| Work | Default threads | `OPENBLAS_NUM_THREADS=1` | `OPENBLAS_NUM_THREADS=4` |
|---|---|---|---|
| One answer from `tiny-general` (experimental), four answers | 485 ms | 47 ms | 36 ms |
| One `nano-general` answer, four answers | 0.4 ms | 0.3 ms | not measured |
| `sparrow-decider tune` on 535 rows with 11 answers, 0.5.0 | 3 min 20 s, 38 CPU-minutes | 17 s | not measured |
| The same `tune` with 0.5.1, which sets the limit itself | 13 s | | |

What the package does about it:

- `sparrow-decider eval`, `tune`, `serve` and `bench` limit the maths library to one thread. They do it by starting
  themselves again with the limit set, because numpy reads it when it loads. If you set `OPENBLAS_NUM_THREADS`,
  `OMP_NUM_THREADS`, `MKL_NUM_THREADS` or `VECLIB_MAXIMUM_THREADS` yourself, your value is kept.
- In your own Python program the package does not change the limit: other code in your process may rely on the
  threads. For `tiny-general` and `small-general`, and for `tune_rows()` called from Python, set
  `OPENBLAS_NUM_THREADS=1` (or 4 for the two larger models) in the environment before Python starts. Setting it
  after numpy is imported has no effect.
- On a machine with more than four cores and no limit set, loading `tiny-general` or `small-general` adds this
  advice to its warning, and `sparrow-decider doctor` has a "maths threads" line.

`nano` and `micro` answers are not affected in a way that matters: the difference above is 0.1 ms.

## Removing the package

`pip uninstall sparrow-decider` removes the package and the two models inside it. It leaves the folder
`~/.cache/sparrow-decider` (or the folders in `$SPARROW_MODELS`), which holds only what you put there: models
saved by `sparrow-decider tune --out NAME` and files added with `sparrow-decider models --add`. Delete that folder
to remove them. To remove one model, delete its `.sparrow` file. The package writes nowhere else.

## Limitations

- **Order of the answers:** tiny and small can change their pick when the answers are listed in another order.
  nano and micro cannot: they score each answer on its own.
- **Static tiers (pico aside):** micro and nano pool words without order, so negation and long
  multi-step reasoning are weak.
- **Language:** the Sparrow models are English only. Normalisation is exact for Latin scripts.
- **Yes/no answers:** near chance on JevBench. Near 0.5 means "don't know": the Python calls return
  `unsure` below 0.70.
- **Knowledge:** they do not know facts.
- **RobotBench:** 55 items only; differences of a few items are noise.
- **Length:** the static models read the first 512 tokens of a state. The Python package warns beyond that.
- **Safety:** these models suggest decisions. Don't use them as the only safety mechanism on a
  physical system, or to approve commands, payments or deletions.

## Licences

| Part | Licence |
|---|---|
| Code | Apache-2.0 |
| micro and nano weights | derived from potion-base-8M (MIT, MinishLab) |
| tiny and small weights | derived from the Ettin encoders (MIT, Johns Hopkins CLSP) |
| Training data | sources keep their own licences; only tasksource rows marked for commercial use were used |
