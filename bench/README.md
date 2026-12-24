# Benchmarks

| Bench | What | Files |
|---|---|---|
| RobotBench v0 | 55 hand-written robot decisions: skill routing, navigation from sensors, yes/no checks, recovery, urgency | `robot/` |
| MASSIVE routing | Amazon MASSIVE 1.1 en-US test (CC BY 4.0): 600 domain questions (18-way) and 544 intent questions within a known domain. Held out of all training | `massive/` |
| JevBench public | 231 public JevBench tasks, scored with the local v1.5 proxy | `bench_jev.py` |
| Unsure | how many cases each minimum probability still answers, and how many of those are right | `unsure.py` |
| C parity | the C runtime vs the numpy runtime: probability difference, argmax agreement, time | `../c/tests/parity.py` |
| pico | a compiled pico model vs its teacher and vs the spec's rules | `pico/` |

```bash
bench/evaluate_model.sh path/to/model.sparrow        # RobotBench + JevBench + C parity -> results/
python bench/robot/run_robot.py MODEL --bench bench/massive/massive_domain.jsonl --out results/massive-domain-NAME.json
python bench/aggregate.py                             # results/*.json -> RESULTS.md
```

- **JevBench inputs:** set `SPARROW_JEVBENCH` to the JevBench `all.jsonl` and `SPARROW_JEV_PROXY`
  to the folder holding `v15_proxy.py` (both from the Strands Decider repo, `evaluation/jevbench`).
- **Reference scores:** to score a full Strands Decider on the same benches, run
  `robot/run_reference.py` in an env with strands-decider installed.

All scores in `results/` come from these scripts. The result files also record the time and memory of the machine
each run happened on; those are not published figures and `aggregate.py` leaves them out of `RESULTS.md`. The times
in the README come from `server_cpu.py` on a named server CPU instead.

## Check it in one command

```bash
pip install sparrow-decider
sparrow-decider bench
```

No download, key, GPU or checkout. It runs on macOS and Linux, on one thread, and takes a few seconds:

- **Time.** The workload behind the published figure: one question with four answers and one 12-word message, with a
  counter in front so that every message is different. (The result file calls it `short_11_words`. That label was a
  miscount: "I was charged twice for order 1182, I want my money back" has 12 words, and the times are unchanged.) It prints the median and the 95th percentile with your CPU's
  name. The published 0.53 ms was measured on one core of an Intel Xeon Platinum 8488C (AWS c7i.large) with package
  0.2.0 ([result file](results/server-cpu-c7i-large.json)). Your machine is a different one, so your time will differ.
- **Score.** The 600 MASSIVE domain questions in `massive/massive_domain.jsonl`, which ship inside the package.
  Expect 300 of 600 for the default model, and 70 right of the 72 that reach a probability of 0.9 or more.

`sparrow-decider bench --json` prints the same report for a script. `--model` takes another model name or file.

`server_cpu.py` is the script that made the published times. It needs Linux, a network and write access to `/opt`,
because it also downloads the three models that are not in the package. Use `sparrow-decider bench` unless you
are repeating that run.

## Check the other scores from a checkout

RobotBench and MASSIVE need only this repository and numpy. No download, key or GPU:

```bash
pip install -e .
python bench/robot/run_robot.py python/sparrow_decider/models/sparrow-nano-general-v1.1.sparrow --out /tmp/robot.json
python bench/robot/run_robot.py python/sparrow_decider/models/sparrow-nano-general-v1.1.sparrow \
    --bench bench/massive/massive_domain.jsonl --out /tmp/domain.json
```

Expect 32 of 55 and 300 of 600. JevBench and the 2B reference need the extra inputs named above.

The `p50_ms` these two commands print is not the README's time. It is the time for each test's own questions,
which have up to 18 answers, and the threads are not limited. It can be several times the README figure. To
time the README's workload, use `sparrow-decider bench`.

## File names in `results/`

`<bench>-<model>.json`, one file per run. The first part is the test: `robot` (RobotBench), `massive-domain`,
`massive-intent`, `jev` (**the JevBench test set, not the model called Jev**), `c` (C against Python), `esp32`,
`unsure`, `pico` and `rover-zero`. Names without a `v<major>.<minor>` at the end, such as `sparrow-nano-v16k-s1`, are
experiments behind the research report and were not released.
