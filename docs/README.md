# Documentation

**New here?** Run `pip install sparrow-decider && sparrow-decider demo`, then read the Python guide.

| I want to | Read |
|---|---|
| Get a first answer, handle "unsure", call a server | [Python guide](quickstart/python.md) |
| Route or label inside an agent, or use LangChain, LlamaIndex, Strands Agents or MCP | [Agents guide](quickstart/agents.md) |
| Measure it on my own labelled rows, word the answers well, or tune it, without writing code | [Your own data](guides/your-own-data.md) |
| Start from a spreadsheet: sort with no labels, then with a few examples, then eval, then tune | [Your own data: the shortest path](guides/your-own-data.md#the-shortest-path-if-you-have-a-spreadsheet) |
| Sort a CSV file of unlabelled rows into my answers, without writing code | [Your own data: sort](guides/your-own-data.md#sort-new-rows-sparrow-decider-sort) |
| Sort a support inbox, with a review queue and tuning | [Support desk guide](guides/support-desk.md) |
| Decide whether I need this if I already use Jev | [Already using Jev?](guides/compare-jev.md) |
| Run `serve` as a service: systemd, a container, the health check, logs, limits | [Run it as a service](guides/run-as-a-service.md) |
| Install on a machine with no network, with pinned hashes | [Offline install](guides/offline-install.md) |
| Route inside a LangGraph graph with a conditional edge | [LangGraph](guides/langgraph.md) |
| Know what it gets wrong before I rely on it | [Limits](limits.md) |
| Choose a model, or read what each was trained on | [Models](models.md) |
| See scores, or run the tests myself | [Results](../bench/RESULTS.md), [how to reproduce them](../bench/README.md) |
| Know what may change between versions, and what support to expect | [Versions and support](versioning.md) |
| Understand how the models work | [Research report](../research/REPORT.md) |

**Special case: C and microcontrollers**

| I want to | Read |
|---|---|
| Call the models from C | [C library](quickstart/c.md) |
| Run text decisions on an ESP32-S3 | [ESP32-S3 guide](quickstart/esp32.md) |
| Compile one fixed decision into a few KB of C | [pico guide](quickstart/pico.md) |

**Working examples** are in [examples/](../examples). The tests run them.
