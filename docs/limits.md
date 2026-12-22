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
| General yes/no judgement | Every model is near chance on the 74 yes/no tasks in JevBench. In our own quickstart, "Is the user upset?" gets 0.38 for a customer who was charged twice |
| Topics it never saw | 18-way routing on Amazon MASSIVE: 0.37 to 0.67 across the five models, against 0.86 for the public Strands Decider 2B |
| General tasks | `nano-general` gets 122 of 231 public JevBench tasks right, and the 2B gets 180. Local scoring, not leaderboard scores |
| Word order and negation | nano and micro average word vectors, so "refund" and "do not refund" look alike |
| Language | English only. Text in other languages is accepted, but not supported |
| Length | nano and micro read the first 512 tokens of the text. The package warns beyond that |

## When a simple classifier is the better choice

If your question never changes and you have plenty of labelled examples, train a classifier. MEASURED on 23
December 2026 on the validation rows of Amazon MASSIVE 1.1 (en-US), 18-way routing, 2,028 messages
([results file](../bench/results/massive-domain-validation-vs-tfidf.json)):

| | Labelled messages it trained on | Right on all | Kept at a 0.90 cut-off |
|---|--:|--:|--:|
| `nano-general` as shipped | none of them | 1,044 of 2,028 | 234 |
| TF-IDF with logistic regression | 11,514 | 1,840 of 2,028 | 1,436 |

This compares a model that saw no labels with one that saw many. It says nothing about the cases in between.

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

## What the tests cannot tell you

- **RobotBench has 55 items.** One item is 1.8 points, and the same recipe varies by up to 4 items between
  seeds. The author of the robot training data also wrote the test. `nano-robot` gets 36 right and the 2B gets 40.
- **Speed came from one run on one server CPU,** and from one ESP32-S3 board.
- **Your data is different.** Collect a few hundred real cases, include hard ones, and measure before you rely
  on it. Set `min_probability` higher when a mistake costs more than a fallback.

**Next:** [Handle "unsure" in Python](quickstart/python.md#when-the-model-is-unsure)
