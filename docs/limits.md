# Limits

What these models get wrong, in one place. Every number has a file in [bench/results](../bench/results).

## Do not use it for

- **Approving commands, payments or deletions.** A wrong "allow" cannot be undone. Use fixed rules and a person.
- **The only safety check** on a machine, a vehicle or a person.
- **Decisions about someone's credit, health, job or liberty** without human review.
- **Facts, long reasoning or writing.** These models pick from the options you give them.

## Where it is weak

| Weakness | What we measured |
|---|---|
| Order of the answers, tiny and small only | tiny changed its pick on 34.5% of 200 questions and small on 29.0% when only the order changed. [Details](#the-order-of-the-answers) |
| General yes/no judgement | Every model is near chance on the 74 yes/no tasks in JevBench. In our own quickstart, "Is the user upset?" gets 0.38 for a customer who was charged twice |
| Topics it never saw | 18-way routing on Amazon MASSIVE: 0.37 to 0.67 across the five models, against 0.86 for the public Strands Decider 2B |
| General tasks | `nano-general` gets 122 of 231 public JevBench tasks right, and the 2B gets 180. Local scoring, not leaderboard scores |
| Word order and negation | nano and micro average word vectors, so "refund" and "do not refund" look alike |
| Language | English only. Text in other languages is accepted, but not supported |
| Length | nano and micro read the first 512 tokens of the text. The package warns beyond that. Longer text is still split into words first, so a very long text costs time though most of it is not read: 3.6 s for 5 MB in one test |
| A leading number | A number at the start of the message can change the pick. An independent test sent "N I was charged twice for order N" to `nano-general` with four teams and 1,280 values of N: billing 682 times, bug 495, sales 86, travel 17. Keep counters and ids out of the text, or put them at the end |

## The order of the answers

`tiny-general` and `small-general` are **experimental** for this reason: their answer can change when the same
answers are listed in another order. MEASURED on 23 December 2026 with package 0.3.0, on 200 pick-one questions
with three or more answers (from MASSIVE intent, MASSIVE topic and RobotBench), each asked in four orders:
as written, reversed and two shuffles. The models and their files are the same in this version.

| Model | Questions where the pick changed | 95% interval |
|---|--:|--:|
| `nano-general` v1.1 | 0 of 200 | 0.0% to 1.9% |
| `micro-general` v1.1 | 0 of 200 | 0.0% to 1.9% |
| `tiny-general` v1.0 | 69 of 200 (34.5%) | 28.3% to 41.3% |
| `small-general` v1.0 | 58 of 200 (29.0%) | 23.2% to 35.6% |

One run for each model. nano and micro score each answer on its own, so the order cannot reach the result. tiny
and small read all the answers as one text, and the position of an answer changes what they pick. The Python
package gives a `UserWarning` the first time it loads tiny or small. If you use one of them anyway, ask each
question in two orders and treat a changed pick as unsure. The per-question result file is not in this repository
yet.

## When a simple classifier is the better choice

If your question never changes and you have plenty of labelled examples, train a classifier. MEASURED on 23
December 2026 on the validation rows of Amazon MASSIVE 1.1 (en-US), 18-way routing, 2,028 messages
([results file](../bench/results/massive-domain-validation-vs-tfidf.json)):

| | Labelled messages it trained on | Right on all | Kept at a 0.90 cut-off |
|---|--:|--:|--:|
| `nano-general` as shipped | none of them | 1,044 of 2,028 | 234 |
| TF-IDF with logistic regression | 11,514 | 1,840 of 2,028 | 1,436 |

This compares a model that saw no labels with one that saw many. It says nothing about the cases in between.

## When a plain embedding lookup is the better choice

With no labelled examples at all, a simpler free method does better than `nano-general` on subjects it never
trained on. The method: embed the message and each answer's description with an open embedding model, and pick
the closest answer. MEASURED on 23 December 2026 with
[potion-base-8M](https://huggingface.co/minishlab/potion-base-8M), about 30 MB, no training and no labels, on the
same public MASSIVE requests as above ([results file](../bench/results/embedding-lookup-massive.json),
[second run](../bench/results/embedding-lookup-massive-run2.json)):

| | Topic routing, 600 | Intent, 544 |
|---|--:|--:|
| `nano-general` as shipped | 300 | 320 |
| Lookup, message against each description | 414 | 349 |
| Lookup, with the answer's name added | 428 | 351 |

The first wording was fixed before any score was read. Other ways of joining the text scored 191 to 406 of 600,
so the lookup depends on how the text is put together. One run each, accuracy only: no time was measured.
potion-base-8M is also the model that nano and micro start from.

## The experimental lookup

From 0.5.1 the package can do a lookup of that kind itself, in the embedding table that the nano and micro model
files already hold, with no download and no new dependency. `sparrow-decider eval` prints it beside the model,
and `choose(..., method="lookup")`, `sparrow-decider ask --method lookup`, `sparrow-decider sort --method
lookup` and `sparrow-decider sort --examples labelled.csv` use it. It is **experimental**: it gives a warning once, and its settings, its results and its name may
change in any release. Without `method` nothing changes: `choose()` gives the answers it gave in 0.5.0.

What it does: the message becomes the mean of the table rows of its word pieces, each answer becomes the same
for "name: description", and the nearest answer wins. With `examples={answer: [texts]}`, an answer's vector is
four times its description plus the sum of its examples. Nothing is trained.

MEASURED on 26 December 2026 with `nano-general` v1.1 on the 600 MASSIVE topic requests of `sparrow-decider
bench`, which are not in the training files of the model:

| | Right of 600, always answering | At 0.90 or more |
|---|--:|--:|
| `nano-general` as shipped | 300 | 70 of 72 right |
| Lookup in its own table, no labels | 365 | 115 of 118 right |
| Lookup in potion-base-8M through `model2vec`, the wording of this lookup | 406 | not measured |

With labelled examples and no training, scored on the rows not used as examples, mean of ten draws: 64.9% with
2 examples for each answer, 68.1% with 5, 71.2% with 10. The model as shipped is at 46.9% to 49.5% on those same
rows. We did not rerun tuning on them for this table.

A second run, on 26 December 2026, set the lookup with examples beside tuning on rows neither had seen: Amazon
MASSIVE en-US, examples drawn from its 11,514 training rows, every score on its 2,974 test rows, two tasks (60
intents with names only; 18 topics with one-line descriptions), 2 to 25 example rows for each answer, 5 draws
each. Mean share right, always answering:

| Example rows for each answer | 0 | 2 | 5 | 10 | 25 |
|---|--:|--:|--:|--:|--:|
| 60 intents: `nano-general` as shipped | 40.8% | | | | |
| 60 intents: lookup in the nano file | 49.9% | 56.3% | 60.3% | 63.5% | 66.9% |
| 60 intents: `nano-general` tuned on the same rows | | 56.2% | 60.4% | 65.0% | 70.4% |
| 60 intents: TF-IDF and logistic regression | | 31.3% | 46.2% | 55.8% | 67.0% |
| 18 topics: `nano-general` as shipped | 60.0% | | | | |
| 18 topics: lookup in the nano file | 66.7% | 68.8% | 70.6% | 72.3% | 73.8% |
| 18 topics: `nano-general` tuned on the same rows | | 68.2% | 70.4% | 73.9% | 76.3% |
| 18 topics: TF-IDF and logistic regression | | 34.5% | 49.8% | 60.5% | 71.3% |

- **Against tuning.** With 2 and 5 example rows per answer the lookup in the bundled file was level with tuning
  the bundled model (within 1 point), with no training step. From 10 rows per answer tuning was ahead by 1.5
  points, and by 2.5 to 3.5 at 25. The lookup does not beat tuning.
- **Against a word-count classifier.** The lookup was 8 to 34 points ahead up to 10 rows per answer. At 25 it
  was level on one task and 2.5 points ahead on the other.
- **The cut-off.** With the model's default cut-off (0.41 and 0.43 for these answer counts) the rows the lookup
  answered were right 75 to 83% of the time, under 90% in all 40 runs. So the lookup has its own cut-off, 0.90.
  Rows at or above 0.90 were right 92 to 98% of the time in each of the 40 runs, and on average that was 15 to
  24% of rows with 60 answers and 32 to 42% with 18 answers. An independent check on the 600 benchmark requests
  (5 examples per answer, 20 draws) gave 94 to 100% in 19 draws and 89.4% in one, with 27 to 33% of rows
  answered. The rest come back unsure. 3 to 7 rows in 100 at or above 0.90
  were wrong. The number is not a promise: 0.90 does not mean 90% on your rows. This was measured with examples;
  with no examples we have two smaller counts that point in opposite directions: 115 of 118 right on the 600
  benchmark requests above, and 10 of 21 right on our 80 made-up test rows with names only.
- **A cut-off set from your examples** (`sort --cutoff from-examples`): each example is scored with itself left
  out, and the cut-off is the lowest one at which those rows were right 95 in 100 times. With 10 example rows
  per answer, the share right on new rows was 94.0% and 95.0% on average on the two tasks, and as low as 91.6%
  in one run of ten; the share of rows answered was 24% and 48% on average and moved by 13 to 26 points from one
  draw of examples to another. Below 10 rows per answer it often found no cut-off, and one it did find gave
  87.7%, so the package uses it only from 10 examples for every answer and otherwise keeps 0.90. On precision it
  was not better than the fixed 0.90 on either task. In an independent check on the 600 benchmark requests (10
  examples per answer, 20 draws) the cut-off it set was under 0.90 every time (0.575 to 0.889) and the share
  right on new rows was 92.9% on average and under 90% in 5 draws (lowest 85.7%); the fixed 0.90 on the same
  draws gave 95.7% or more. `sort` prints a warning when the cut-off it sets is under 0.90. It is an opt-in
  helper, not the default.
- **Limits of this run.** One public set; the two tasks share the same rows. The same number of examples for
  every answer; uneven sets were not tested. The lookup's mixing weight was chosen after results on 600 rows of
  the topics task were seen, so that task is not fully clean for it. The scripts are not in this repository.

Read it with these limits:

- **One public set.** On the 80 made-up support rows of the package's own tests the order is the other way
  round: the lookup is right on 64 and the model on 74, with descriptions, and on 48 against 51 with names only.
- **It does not read the question,** and it does not read numbers in the text (`battery: 6%`). Two decisions
  with the same answers and different questions get the same pick.
- **It can be wrong with a high probability,** above all with two or three answers and with examples. Its
  probabilities are `softmax(cosine / temperature)`, with temperatures fitted on twelve small made-up sets. Its
  cut-off is 0.90 unless you pass one; check it against its own counts on your rows, which `eval` prints.
- **The table is not ours alone.** nano's table was made from potion-base-8M (MIT, MinishLab), the model that
  nano and micro start from. A lookup in the full 30 MB table was right more often here, 406 to 365.
- **With labels, try tuning too.** In the second run above tuning was level with this lookup at 2 and 5
  examples for each answer and ahead from 10. An earlier internal run on the 600 benchmark rows had tuning ahead
  at 2, 5 and 10. `sparrow-decider tune` prints the tuned model's count on your own held-apart rows, or on your
  own test file with `--test`.
- **Do not add a "none of these" answer.** A described `other` or `escalate` answer made results worse when a
  tester tried it on made-up requests, with the model and with the lookup. Use the cut-off: unsure is the
  nearest thing to a "none of these" that you get. It is not a reliable one, above all for a tuned model:
  [see below](#text-that-fits-no-answer-and-tuned-models).
- It works with the nano and micro files on this computer. It does not work through a server or with tiny and small.

## What "unsure" does

By default an answer counts only when the top option is 40% of the way from chance to certainty: 0.70 for two
options, 0.55 for four. This rule is a judgement, not a fitted value. MEASURED with `bench/unsure.py` on
`nano-general` v1.1:

| Cases | Right, always answering | Right, when sure | Still answers |
|---|--:|--:|--:|
| MASSIVE intent, 544 choices | 59% | 81% | 48% |
| MASSIVE topic, 600 choices of 18 | 50% | 72% | 52% |
| RobotBench, 35 choices | 60% | 77% | 63% |

So a sure answer is still wrong about one time in four or five on these tests. A higher cut-off helps. On the
544 intent questions at 0.70 or more, it answers 178 and is right on 154.

**The probability is a score to set a cut-off on.** One temperature per question type was fitted on held-out
data. We have not published how far the probabilities are from the true rate.

## Text that fits no answer, and tuned models

Unsure is the only "none of these" these models have, and it is not a reliable one. A message about something
that none of your answers covers can come back sure. **A tuned model is worse at this, not better.** Every row
it learned from had an answer, so tuning makes it MORE sure on text unlike those rows.

MEASURED by us with version 0.5.1 on one made-up set: a fictional office IT helpdesk, 5 answers with
descriptions, 60 labelled rows to tune on, 40 other in-topic rows, and 20 off-topic messages such as "what is
the lunch menu today". The model was tuned three times (seeds 0, 1 and 2).

| Method | Cut-off | Off-topic messages marked sure, of 20 | In-topic rows answered, of 40 | Of those, wrong |
|---|--:|--:|--:|--:|
| Model as shipped | 0.52 (its default for 5 answers) | 3 | 18 | 4 |
| | 0.70 | 1 | 12 | 3 |
| | 0.90 | 0 | 5 | 0 |
| Tuned model | 0.52 (default) | 18 to 20 | 38 to 39 | 2 to 3 |
| | 0.70 | 12 to 13 | 34 to 35 | 0 to 1 |
| | 0.90 | 4 to 8 | 28 to 33 | 0 |
| | 0.95 | 3 to 6 | 27 to 32 | 0 |
| | 0.99 | 0 to 2 | 18 to 26 | 0 |
| Lookup, no examples (experimental) | 0.90 (its own) | 0 | 19 | 0 |
| Lookup, the 60 rows as examples (experimental) | 0.90 (its own) | 0 | 25 | 0 |

One tuned model sent "my payslip shows the wrong tax code" to `accounts` at 0.97 and "the air conditioning is
too cold on our side" to `network` at 0.98. Two blind testers saw the same on made-up data of their own before
this was written down. One: 14 of 20 off-topic messages sure after tuning, 3 of them at 0.90 or more, against 4
of 20 for the model as shipped, and 1 of 20 for the lookup. The other: a model tuned on 42 rows was wrong at
0.98, 0.97 and 0.92 on requests that fitted no tool.

What to do about it. This is advice with the numbers above behind it, from one small made-up set; no default
has changed, and your rows will differ.

- **Count it on your own rows.** Put off-topic messages in a CSV file with a `text` column and pass
  `--off-topic FILE.csv` to `sparrow-decider tune` or `eval`. The report then says how many come back sure at
  each cut-off ([guide](guides/your-own-data.md#rows-that-fit-no-answer---off-topic)). The `tune` report prints
  the warning whether you pass it or not.
- **If off-topic text can reach a tuned model, raise its cut-off, and know what that buys.** In the table, 0.90
  took the tuned model from 18 to 20 off-topic messages marked sure down to 4 to 8, and 0.99 down to 0 to 2,
  while the in-topic rows it answered fell from 38 or 39 of 40 to 18 to 26. No cut-off brought it to zero in
  all three tunings.
- **Or put the experimental lookup in front,** with the same labelled rows as examples and its own 0.90
  cut-off: it marked none of the 20 as sure and answered 25 of the 40 in-topic rows, all right. In the two
  testers' trials it marked 1 of 20 and 0 of 10 as sure. That did not hold on every set: in an independent
  check on another made-up set the lookup marked 9 of 20 off-topic messages as sure, worse than the tuned model
  at a 0.90 cut-off there (1 to 3 of 20). So it is something to try, not a dependable fix. It answers fewer
  rows, and it is experimental ([above](#the-experimental-lookup)). Whichever you choose, count it on your own
  off-topic rows with `--off-topic`.
- **Do not let a sure answer start something costly.** That rule is not new: see the top of this page.

Not measured: tuning with off-topic rows in the training file. `tune` does not take such rows in 0.5.1.

## What the tests cannot tell you

- **RobotBench has 55 items.** One item is 1.8 points, and the same recipe varies by up to 4 items between
  seeds. The author of the robot training data also wrote the test. `nano-robot` gets 36 right and the 2B gets 40.
- **Speed came from one run on one server CPU,** and from one ESP32-S3 board.
- **Your data is different.** Collect a few hundred real cases, include hard ones, and measure before you rely
  on it. Set `min_probability` higher when a mistake costs more than a fallback.

**Next:** [Handle "unsure" in Python](quickstart/python.md#when-the-model-is-unsure)
