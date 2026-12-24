# Changelog

What may change between versions is in [docs/versioning.md](docs/versioning.md).

## 0.5.0 (2026-12-24)

Models are unchanged. This release adds three commands (`bench`, `eval`, `tune`) and corrects faults found in
0.3.0.

**Why 0.5.0 and not 0.3.1:** it adds commands, a function (`add_model`) and a warning, which is more
than a patch release may carry under [docs/versioning.md](docs/versioning.md). There is no 0.3.1 and no 0.4.0.
Code written for 0.3.0 runs unchanged. The few cases that behave differently were faults before, and each is
listed under **Changed**.

**New**
- `sparrow-decider bench`: one command that times a decision on your own CPU and scores 600 test requests. It uses
  one thread and no network, needs nothing beyond the package, and runs on macOS and Linux in a few seconds. It
  times the workload behind the published 0.53 ms (one question, four answers, one 12-word message, every message
  different) and prints the median and 95th percentile with the CPU's name, the core count and the package and
  model versions. The published figure came from one core of an Intel Xeon 8488C, so the time on another machine
  will differ, and the command prints it as measured. `--json` gives the same report for a script.
- `sparrow-decider eval FILE.csv`: score a model on your own labelled rows (a CSV file with the columns `text` and
  `label`), with nothing to write and nothing more to install. It prints how many rows are right when the model
  always answers; for the default cut-off and 0.5, 0.7 and 0.9, how many rows it answers and how many of those are
  right, so accuracy always stands beside coverage; and the wrong answers at a probability of 0.70 or more, with
  their row numbers. From 40 labelled rows on, it holds one row in four apart and prints a word-count classifier's
  count on those rows beside the model's, and says which is ahead. The answers come from the labels, from
  `-o "name=description"` or from `--options FILE`. `--json` gives the same report for a script.
- `sparrow-decider tune FILE.csv --out NAME`: tune `nano-general` or `micro-general` on your own labelled rows,
  from the package alone. Before, tuning needed a clone of the repository and the support desk example. It holds
  one row in four apart, tunes on the others in numpy, and reports the right answers on the held-apart rows
  before and after tuning, beside a word-count classifier that learned from the same rows. It says so plainly
  when that classifier is ahead and when tuning did not help. It needs at least 40 labelled rows. The tuned model
  is saved where models are found by name, so `--model NAME`, `connect("NAME")` and `choose(..., model="NAME")`
  load it. It answers one question, the one it was tuned on, and stores that question and its answers.
- `choose`, `yes_no` and `score` imported from the package take `model=`: a name, a path, a URL or a decider.
- A word-count classifier (TF-IDF and logistic regression) in numpy is in the package, as the private module
  `sparrow_decider._wordcount`. `eval` and `tune` use it, so the comparison needs no other library.
- [docs/guides/your-own-data.md](docs/guides/your-own-data.md): how to use `eval` and `tune`, and a section on
  writing good answers with a before and after. It says that rewording the answers against your own test rows
  overstates the gain.
- The 600 MASSIVE topic-routing requests now ship inside the package (about 30 KB, Amazon MASSIVE 1.1, CC BY 4.0),
  so the score needs no checkout or download. Expect 300 of 600 for the default model. `NOTICE` names them.
- `sparrow-decider serve --host ::1` listens on the IPv6 loopback address. It used to fail with "nodename nor
  servname provided". An IPv6 address is printed as `http://[::1]:8000`.
- `sparrow-decider models --add FILE` and `add_model(path)` check a `.sparrow` file and copy it to where models are
  found by name. The copy is made under a temporary name, so an interrupted copy leaves no model behind, and
  adding the same file twice makes no second copy.
- `python desk.py compare` and the support desk's **Accuracy** page now set a word-count classifier beside the
  Sparrow model with nothing more to install: the numpy one from the package. With scikit-learn installed the desk
  uses that, as the published results did, and the output says which one made the numbers.
  `examples/support-desk/tune.py` and `wordcount.py` now pass through to the package's code.
- [docs/limits.md](docs/limits.md): the order test for all four text models, and a plain embedding lookup with no
  training, which is right on 414 to 428 of the same 600 requests where `nano-general` is right on 300. Result
  files for the lookup are in `bench/results/embedding-lookup-massive*.json`.

**Changed**
- The default cut-off is now written down where a first reader looks. With no `min_probability` passed, an answer
  below the default (0.70 for two answers, 0.60 for three, 0.55 for four, towards 0.40 for many) comes back with
  `value` set to `None` and the top answer in `best`. That was already so in 0.3.0, and the behaviour is unchanged.
  The README, the Python guide, the docstrings of `choose`, `yes_no` and `score`, `ask --help` and `demo` now say
  it, with an example that handles the unsure case.
- A model name is looked up exactly before it is looked up as the start of a released name, so a model saved by
  `tune --out desk` is the one `--model desk` loads. A full released name such as `sparrow-nano-general-v1.1` now
  means that file even when a later `v1.10` is present.
- `tiny-general` and `small-general` are marked **experimental** in the README, the docs and their model pages:
  when only the order of the answers changed, tiny changed its pick on 34.5% of 200 questions and small on 29.0%.
  nano and micro changed none. Loading either one now gives a `UserWarning`, once for each model in a process.
- A damaged model file is refused when it is loaded, with a `ValueError` that names the file and the reason. This
  covers a file that was cut short, an empty file, a folder, an archive that is not a model, parts that do not fit
  together, and sizes or offsets the file has no data for. Before, these raised `zipfile.BadZipFile`, `KeyError`
  or `IsADirectoryError`, or could ask for a very large amount of memory. `sparrow-decider doctor` now fails when a
  model folder holds such a file.
- Lookup by name skips files that are not models: copies such as `name (1).sparrow`, unfinished downloads and
  folders. A path to such a file still loads. The newest version is now chosen by number, so v1.10 is after v1.9.
- Option names that are not text give the same answer through `connect(url)` as in this process. `True`, `False`
  and `None` are written as `"True"`, `"False"` and `"None"`. Before, the request to a server carried JSON's
  `"true"`, `"false"` and `"null"`, and the call failed with `SparrowAPIError`. Two names that become the same
  text, such as `1` and `"1"`, are now refused with `ValueError`; before, one silently replaced the other.
- A state that cannot be written as JSON, such as one that holds a set, raises `ValueError` for a local model too.
  It was `TypeError` there and `ValueError` for a server.
- `serve --allow-host` refuses a value that is not a host name or an IP address, such as one with `http://`, a
  port or a path. Before, it was accepted and never matched. `serve --help` and the Python guide say what
  `--host 0.0.0.0` opens: every network interface, with no sign-in.
- Types: `connect()` is declared as returning `Decider | RemoteDecider`, and a decider passed in keeps its own
  type. Before, a type checker saw an untyped result. `AsyncDecider.health()` on a local model raises `TypeError`;
  it was `AttributeError`.
- README: the first screen is now the one-command check, the published numbers with what each was compared with,
  and the first example. A new section says what else exists and that it cannot be installed.
- The message behind the published 0.53 ms has 12 words. Earlier pages said 11, a miscount. The times and the
  result file are unchanged; its key is still named `short_11_words`.
- `bench/README.md` says that the `p50_ms` printed by `bench/robot/run_robot.py` is a different workload from the
  README's time.

**Fixed**
- `NOTICE` lists the MASSIVE requests that ship in the package, with their licence and what was changed.

## 0.3.0 (2026-12-23)

Models are unchanged. This release is about getting to a useful answer quickly.

**New**
- `connect()`: the same calls on a model in this process or a server at a URL. `connect_async()` is the
  awaitable form. Total timeout, retries with backoff, connection reuse, typed errors. Standard library
  only: numpy is still the one required dependency. A server's answer is checked against the question: an option you
  did not offer, or a probability outside 0 to 1, raises `SparrowAPIError` and is never returned.
- `choose`, `yes_no` and `score` return a typed result with a value, a probability and `unsure`. The value
  is `None` when unsure; `or_else()` supplies a fallback. `bench/unsure.py` measures the default rule.
- Optional integrations, each with a tested example in `examples/`: LangChain, LlamaIndex, Strands
  Agents, an OpenAI-style `ModelRouter`, and an MCP server (`sparrow-decider mcp`).
- Commands `demo` and `doctor`. `ask` takes `--url`, `--yes-no` and `-` for stdin, and its output has an
  `unsure` field.
- `examples/support-desk`: a web page and command that send customer messages to a team, leave unsure ones to a
  person, and tune the model on your corrections. On 1,002 role-played messages it was right on 54.3% as
  shipped and 87.7% after tuning on 1,000 labelled ones. A word-count classifier with the same labels was right on
  90.2%. A ready-made model for ten sample teams comes with it. On 220 new messages written by an AI agent it sent
  50 to a team, 4 of them wrongly. An earlier version sent 52, 35 of them wrongly. In return, about two in three
  messages that have a team now wait for a person. The desk is in the repository, not in the package. [Guide](docs/guides/support-desk.md),
  [results](examples/support-desk/evaluation/RESULTS.md), and [where it fits beside Jev](docs/guides/compare-jev.md).
- `examples/drone`: a drone decision compiled from written rules, with a C-against-Python test. It runs on a
  computer and controls nothing.
- `models --json` and `doctor --json`, examples in every `--help`, and the closest name after a typo in a command or a
  model name.
- `serve --allow-host NAME`, for a server that is reached under another name.
- `python -m sparrow_decider` works, and the package ships type information.
- Docs: one page for [limits](docs/limits.md), one for [versions and support](docs/versioning.md), an index, a
  [roadmap](ROADMAP.md), and a [security policy](SECURITY.md).

**Changed**
- `ask()` returns `Answers`, a dict with the same content plus `.model`, `.latency_ms` and `.decision(name)`.
- `ask()` now refuses what it used to accept quietly: no questions, a question with no instructions, a
  state that is not text, a dict or a list (such as `None` or a number), more than 255 options, and unknown
  yes/no criteria. A missing `type` is read from the
  criteria, as the server does.
- A state longer than the model reads (512 tokens for the bundled models) now gives a warning.
- `serve` errors are `{"error": {"code", "message"}}` (was `{"error": "text"}`). It refuses images, audio
  and packs, limits the body to 1 MB, returns 404 for unknown routes and 400 for a body that is not JSON (was 422), answers `GET /v1/packs`, and keeps
  connections open.
- `serve` needs `Content-Type: application/json` and refuses requests from web pages of other sites. On 127.0.0.1 it
  answers only to that address and `localhost`. **To migrate:** add the header to your HTTP calls (with curl:
  `-H 'Content-Type: application/json'`).
- The ESP32-S3 example sizes its working memory for the nano models: 73 KB, was 149 KB. For micro, see the ESP32 guide.

**Fixed**
- The wheel carries the MIT licence text of potion-base-8M.
- `BrokenPipeError` when output is piped to `head`.
- `--model` after the subcommand, as the docs showed it, was rejected.
- Bad input, an unknown model, a used port and Ctrl-C printed tracebacks.
- False numpy `RuntimeWarning`s (divide by zero in matmul) with numpy 2.2 on Apple silicon. The result
  itself is now checked for non-finite values.
- The documented `ask "battery: 6%\nfront..."` passed a literal `\n`; the docs are fixed and the command
  prints a note.
- `docs/quickstart/pico.md` quoted the v1.0 rover results next to v1.1 sizes. It now matches the README.
- Docs called the probabilities "calibrated". They are temperature-fitted, and no calibration error is
  published.
- The agents guide suggested these models for gating. They can say "allow" to something dangerous. The docs, the
  agent tools and the MCP server now say not to use them to approve commands, payments or deletions.
- Docs gave a board price with no source, and times from a laptop. The README and model pages now use a named
  server CPU. MASSIVE intent has 544 questions, not 600.

**Known limits:** yes/no judgement is near chance on JevBench, there is no general knowledge, and
RobotBench has only 55 items. English only.

## 0.2.0 (2026-10-23)

- **New models:**
  - `sparrow-nano-general-v1.1` (128 hidden): 3.8 ms per decision on an ESP32-S3.
  - `sparrow-nano-robot-v1.1` (7.6 ms) and `sparrow-nano-robot-v1.2` (64 hidden, 3.5 ms).
  - `sparrow-pico-rover-v1.1` (16 hidden): 9.3 µs on an ESP32-S3.
- **The pip package** bundles `sparrow-nano-general-v1.1` and `sparrow-nano-robot-v1.2`.
- **C runtime:**
  - options are scored in batches
  - ESP32-S3 int8 SIMD port (ESP-NN dot kernel)
  - `sparrow_mlp_bytes` / `sparrow_move_mlp`
  - block-balanced packing (`pack.py --balance`)
  - optional per-stage profiling (`SPARROW_PROFILE`)
- **pico headers** add `<q>_logits` and `<q>_argmax`, and a faster dense kernel.
- **On-device benchmarks:** `bench/esp32/run.py`, `bench/esp32/pico_run.py` and results from a real
  ESP32-S3.

## 0.1.0

First public release.

- **Models:** `sparrow-nano-general-v1.0`, `sparrow-nano-robot-v1.0`, `sparrow-micro-general-v1.1`,
  `sparrow-tiny-general-v1.0`, `sparrow-small-general-v1.0` and the example `sparrow-pico-rover-v1.0`.
- **Python runtime:** numpy only, with load by name, a CLI and a `/v1/systemone` HTTP server.
- **C99 runtime:** an ESP-IDF component, with an ESP32-S3 example that also runs in QEMU.
- **sparrow-pico compiler:** turns a device spec plus a Strands Decider teacher into a C header.
- **Benchmarks:** RobotBench v0, MASSIVE routing, JevBench public, C parity.
