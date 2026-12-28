Fixes for faults that testers found in 0.5.0, and one new command, `sort`. Models and default answers are the same.

```bash
pip install -U sparrow-decider
sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv
```

**Fixed**
- `sparrow-decider serve` reset connections that arrived at the same moment: with 0.5.0, 13 to 28 of 50 failed in three bursts. The queue is now 128, not 5: with 0.5.1 none of 50 failed, and none of 1,000 from 50 workers.
- `sparrow-decider tune` printed nothing outside a terminal. It now prints a line after each pass.

**New**
- `sort` answers the rows of a file that has no labels, adding three columns: `answer`, `probability` and `unsure` (`yes` below the cut-off).
- `sort --examples LABELLED.csv` uses labelled rows as examples, with no training, through the lookup below.
- `eval` with under 40 labelled rows gives a reduced report and says what is left out. `eval EXAMPLES.csv --test TEST.csv` learns from one file and scores on the other; so does `tune`.
- **Experimental: a lookup.** `choose(..., method="lookup")`, `ask --method lookup` and `sort --method lookup` pick the answer whose description is nearest to the message in the model file's own embedding table. With no labels it is right on 365 of the 600 benchmark requests, against 300 for the model as shipped. Its losses: it does not read the question. Its cut-off is 0.90, and under that its sure answers are wrong more often: a cut-off set from 10 examples for each answer was under 0.90 in 20 of 20 draws, and in 5 of them under 90% of the sure answers were right (lowest 85.7%). `sort` warns about a lower cut-off. From about 10 labelled rows for each answer, tuning is ahead. It may change in any release, and the server refuses it.
- **A warning.** A tuned model is MORE sure on text unlike its training rows: on one made-up set, 18 to 20 of 20 off-topic messages came back sure after tuning, against 3 before. Unsure is not a reliable "none of these". `tune` prints this; it and `eval` take `--off-topic FILE.csv` to count such rows on your data.
- New [guides](https://github.com/sparrow-decider/sparrow-decider/tree/main/docs/guides); the lookup and the warning are in the [limits](https://github.com/sparrow-decider/sparrow-decider/blob/main/docs/limits.md).

**Please read if you are upgrading**
- Code written for 0.5.0 runs unchanged.
- Without `method`, nothing changes: of 200 default `choose()` results, 0 differ from 0.5.0, and `bench` still gives 300 of 600. The default cut-offs are the same.

**Known limits:** those of 0.5.0: near chance on general yes/no judgement, no general knowledge, English only.

**Model files:** unchanged and attached; the larger ones are on [Hugging Face](https://huggingface.co/sparrow-decider).

Full list: [changelog](https://github.com/sparrow-decider/sparrow-decider/blob/main/CHANGELOG.md)

Independent project. Not affiliated with Google, AWS or the Strands team.
