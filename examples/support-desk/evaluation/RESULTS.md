# Results: team routing for a support desk

Run 2026-12-23. The rules were fixed first in [PLAN.md](PLAN.md); the test set was opened once, after the settings were fixed. All numbers: [results.json](results.json).
Team descriptions as in [desk-tested.json](desk-tested.json). The ready-made model has [its own test](#the-ready-made-model).

**In short.** On 1,002 role-played messages to a made-up online store, nano tuned on 1,000 labelled messages chose the right one of ten teams
87.7% of the time, against 54.3% as shipped. With its cut-off it handled 94.8% of messages without a person, and 9.4% of those went to the wrong team.
**With 200 or more labels, a plain word-count classifier was as good or better.**

Mean of three draws of labelled messages (MEASURED, n = 1,002). "Handled alone" and "wrong of those" use a cut-off set from the labelled messages only.

| Method | Labels | Right team | Handled alone | Wrong of those |
|---|---|---|---|---|
| Most common team | any | 10.0% | | |
| nano as shipped | 200, for the cut-off only | 54.3% | 0% (no safe cut-off) | |
| micro as shipped | 200, for the cut-off only | 57.7% | 19.5% | 10.6% |
| **nano tuned** | 50 | 65.2% | 16.5% (1 of 3 runs found a cut-off) | 14.7% |
| | 200 | 77.2% | 73.8% | 12.7% |
| | 1,000 | **87.7%** | **94.8%** | **9.4%** |
| micro tuned | 50 | 66.1% | 19.1% (1 of 3) | 18.6% |
| | 200 | 78.6% | 67.8% | 9.0% |
| | 1,000 | 88.6% | 95.2% | 8.7% |
| Word counts + logistic regression | 50 | 50.9% | 0% | |
| | 200 | 77.6% | 66.5% | 8.8% |
| | 1,000 | **90.2%** | **98.2%** | **8.8%** |
| Letter groups + logistic regression | 50 | 57.3% | 0% | |
| | 200 | 80.5% | 75.6% | 10.1% |
| | 1,000 | 89.9% | 98.0% | 9.0% |
| Control: nano tuned on shuffled labels | 1,000 | 11.6% | 0% | |

## Pass bar

| Line | Needed | Result | |
|---|---|---|---|
| S1 | tuned nano, 1,000 labels: at least 70% right | 87.7% | pass |
| S2 | tuned better than as shipped | +10.9 (8.5 to 13.4), +23.0 (20.2 to 25.8), +33.4 (30.4 to 36.5) points at 50, 200, 1,000 | pass |
| S3 | not worse than word counts at the same size | 50 labels: +7.9 (5.7 to 10.1) against the better one. 200: -3.3 (-5.0 to -1.7). 1,000: -2.5 (-3.8 to -1.2) | **fail at 200 and 1,000** |
| S4 | at least 30% handled alone | 94.8% | pass |
| S5 | at most 12% wrong of those | 9.4% | pass |
| S6 | shuffled labels: at most 15% | 11.6% | pass |

Ranges are 95% intervals over test messages.

## What to do with this

- **One fixed list of teams and 200 or more labelled messages:** a word-count classifier is the better model. `python desk.py compare your-labels.csv` runs both on your messages.
- **About 50 labels:** tuned Sparrow picked the right team more often. It is not ready to work alone: two of three runs found no safe cut-off,
  and the third sent 14.7% of what it handled to the wrong team.
- **200 labels:** the cut-off aimed at 10% wrong and got 12.7% on the test. Expect to miss your target by a few points, and keep the spot checks.
- **No labels:** as shipped, the models guess too often to work alone on these teams. Use the ready-made model, or label first.

## The ready-made model

`online-store.sparrow` is not one of the runs above. The first version was the seed 0 run with a cut-off of 0.8. It sent "I was charged twice for my order" to
Subscriptions at 0.95: ABCD has no message about a double charge, and the team description did not name one. The present version corrects the descriptions and
learned from the same 1,000 ABCD messages plus 535 that we wrote, 212 of which fit no team and teach it to be unsure. Its cut-off, 0.90, follows a rule fixed beforehand.

A separate AI agent wrote and labelled 220 messages on the missing topics. It was given only the team list and the topic names. The model, cut-off and bar were committed in our working history, which is not public, before that file was opened.
MEASURED, once. All numbers: [ready-results.json](ready-results.json), messages: [new-topics-test.csv](new-topics-test.csv).

| | First version, cut-off 0.8 | Present version, cut-off 0.9 | Needed |
|---|---|---|---|
| T1 sent to a team, and wrong | 35 of 52 (67.3%) | **4 of 50 (8.0%)** | at most 10% |
| T2 messages for no team, sent anyway | 23 of 85 | 2 of 85 (2.4%) | at most 10% |
| T3 billing messages sent to a wrong team | 3 of 50 | 0 of 50 | at most 5% |
| T4 worst topic, sent to a wrong team | 4 of 10 | 1 of 10 | at most 20% |
| T5 messages with a team that are sent | 29 of 135 | 48 of 135 (35.6%) | at least 30% |
| T6 ABCD test, right team | 875 of 1,002 (87.3%) | 861 of 1,002 (85.9%) | at least 85.8% |
| T6 ABCD test, wrong among those sent | 3.9% | 2.7% (58.7% sent) | at most 10% |
| T7 four reported sentences sent to a wrong team | 3 | 0 | 0 |

All lines pass, T6 only just: 860 was the minimum. The ABCD test had been opened before, so T6 is a regression check and not a fresh test.

- With 50 messages sent, 8.0% has a 95% range of about 3% to 19%.
- Without the cut-off it picked the right team for 101 of the 135 messages that have one. The cut-off does much of the work, so about two in three of them wait for a person.
- One writer has one style, and these are not real customers. This shows that the fault is fixed, not how the model does on your mail.
- Word counts trained on the same 1,000 ABCD messages got 906 of 1,002 on the ABCD test. We did not run them on the 220.

Messages sent to a wrong team, by topic (10 messages each):

| Topic | First | Present | | Topic | First | Present |
|---|---|---|---|---|---|---|
| double charge | 0 | 0 | | site or app error | 2 | 0 |
| wrong amount | 1 | 0 | | locked account | 0 | 0 |
| invoice or receipt | 1 | 0 | | thanks or praise | 3 | 0 |
| paid but no order | 0 | 0 | | spam or sales pitch | 3 | 1 |
| money back no return | 1 | 0 | | wants a human | 0 | 0 |
| gift card trouble | 0 | 1 | | complaint without detail | 3 | 0 |
| damaged or faulty | 1 | 1 | | jobs | 3 | 1 |
| wrong item or exchange | 2 | 0 | | press or partnership or wholesale | 3 | 0 |
| part missing or lost | 0 | 0 | | off topic or wrong number | 2 | 0 |
| cancel or pause subscription | 2 | 0 | | legal threat without detail | 2 | 0 |
| close account or stop emails | 2 | 0 | | unclear or nearly empty | 4 | 0 |

## Limits

- The messages were typed by people playing a customer from a written prompt. They are more alike than real mail, so expect lower scores on yours.
- One made-up store, ten reasons, English, openings of about 17 words. No long emails, attachments or threads.
- Test and training messages come from the same project and may share writers.
- The plan, tuning and test were done by us. Nobody outside has repeated them.
- Urgency was not tested. It is a preview and off by default.
- The ready-made model's extra messages and their test were written by an AI assistant and an AI agent.
- No hosted model was run on these messages. That comparison is planned and has not been run.

## Run it again

```bash
pip install scikit-learn
cd examples/support-desk/evaluation
python prepare_data.py --out routing
python evaluate.py run --data routing --split test --method nano --seed 0    # also micro, words, pieces, shuffled; seeds 0, 1, 2
python evaluate.py score --data routing --split test
```

`micro` needs its [model file](https://huggingface.co/sparrow-decider): add `--model path/to/sparrow-micro-general-v1.1.sparrow`.

Data: Chen et al., "Action-Based Conversations Dataset", NAACL 2021, [MIT licence](ABCD-LICENSE.txt), Copyright (c) 2021 ASAPP Research.

The ready-made model: `python build_ready.py --data routing --write`, then `score_ready.py` (its first lines show how). The first version was never released, so only its scores are here.
