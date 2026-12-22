# Changelog

What may change between versions is in [docs/versioning.md](docs/versioning.md).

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
