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

All numbers in `results/` come from these scripts on one Apple M4 Pro core unless stated. The times in the README
come from `server_cpu.py` on a named server CPU instead.

## Check a score in two minutes

RobotBench and MASSIVE need only this repository and numpy. No download, key or GPU:

```bash
pip install -e .
python bench/robot/run_robot.py python/sparrow_decider/models/sparrow-nano-general-v1.1.sparrow --out /tmp/robot.json
python bench/robot/run_robot.py python/sparrow_decider/models/sparrow-nano-general-v1.1.sparrow \
    --bench bench/massive/massive_domain.jsonl --out /tmp/domain.json
```

Expect 32 of 55 and 300 of 600. JevBench and the 2B reference need the extra inputs named above.

## File names in `results/`

`<bench>-<model>.json`, one file per run. The first part is the test: `robot` (RobotBench), `massive-domain`,
`massive-intent`, `jev` (**the JevBench test set, not the model called Jev**), `c` (C against Python), `esp32`,
`unsure`, `pico` and `rover-zero`. Names without a `v<major>.<minor>` at the end, such as `sparrow-nano-v16k-s1`, are
experiments behind the research report and were not released.
