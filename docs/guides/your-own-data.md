# Your own data: measure, word the answers, tune

The published numbers were measured on our test sets. This page is about yours. Two commands in the package work
on a file of your own labelled rows. They install nothing more than the package, send nothing anywhere, and need
no code:

| Command | What it does |
|---|---|
| `sparrow-decider eval FILE.csv` | Scores a model on your rows: right answers, coverage at several cut-offs, confident mistakes, and a word-count classifier beside it |
| `sparrow-decider tune FILE.csv --out NAME` | Tunes the default model on part of your rows, reports before and after on the rest, and saves the result under a name |

## The file

A CSV file with a header row and two columns, `text` and `label`. Other columns are ignored.

```text
text,label
"I was charged twice for one order",billing
"Where is my parcel? It was due on Tuesday",shipping
```

- A row with no text or no label is left out, and the report says how many were.
- `message` is read as `text` and `team` as `label`, so a file exported by the
  [support desk example](support-desk.md) works as it is.
- Every label must be the name of one of the answers, spelled the same way.
- Use rows you did not look at while you wrote the answers. [Why](#writing-good-answers).

## Measure: `sparrow-decider eval`

```bash
sparrow-decider eval rows.csv                                   # the answers are the labels, as names only
sparrow-decider eval rows.csv -o "billing=charges, payments, refunds" -o "shipping=parcels, delivery, tracking"
sparrow-decider eval rows.csv --options answers.json --question "Which team should handle this message?"
sparrow-decider eval rows.csv --json                            # the same report for a script
```

`--options FILE` is a JSON object `{"name": "description"}`, or a text file with one `name=description` on each
line. `--question` is the question asked about each row; the default is "Which answer fits this message?".
`--model` takes another model, and `--url` a server. `--cutoff 0.8` adds a cut-off of your own to the table.

This is the layout of the report. The rows here are 80 made-up support messages written for the package's
tests, so the counts show the layout and say nothing about your data:

```text
sparrow-decider eval: tickets.csv, scored on this machine, just now. No network was used.

  package   sparrow-decider 0.5.0
  model     sparrow-nano-general-v1.1
  rows      80 with a text and a label
  question  "Which answer fits this message?"
  answers   4: billing, shipping, sign-in, returns
            These are names only, taken from the label column.
            The model matches words, so a short description of each answer usually helps:
            -o "name=description" or --options FILE.

Right answers
  always answering     51 of 80 right

  With a cut-off, the model answers only at or above that probability and leaves the rest to you:
  cut-off           answered      right   wrong
  0.50                45 of 80       37       8
  0.55 (default)      34 of 80       30       4
  0.70                11 of 80       11       0
  0.90                 0 of 80        0       0

  The default cut-off for 4 answers is 0.55. Below it, choose() returns value=None and
  .best still holds the top answer. Set your own with min_probability.

By answer
  billing       20 rows      14 right   picked 14 times
  shipping      20 rows      16 right   picked 19 times
  sign-in       20 rows      13 right   picked 28 times
  returns       20 rows       8 right   picked 19 times

Confident mistakes: 0 wrong at a probability of 0.70 or more

Beside a word-count classifier
  20 of the 80 rows were held apart. A word-count classifier (TF-IDF and logistic regression, numpy)
  learned from the other 60 rows and their labels. Sparrow used no labels.
  Sparrow                     13 of 20 right
  word-count classifier       20 of 20 right
  The word-count classifier is ahead on these rows.
  If it stays ahead with more rows, a word-count classifier is the better tool for this job.
```

How to read it:

- **Always answering** is the top answer for every row, whatever its probability. In Python that is `.best`.
- **The cut-off table** always shows two numbers together: how many rows the model answers at that cut-off, and
  how many of those are right. A high share right on a few rows is not a high share right on all of them. The
  rows it does not answer are the ones your program must send somewhere else.
- **The default cut-off** is the one `choose()` uses when you pass none: 0.70 for two answers, 0.60 for three,
  0.55 for four, towards 0.40 for many. Below it `value` is `None`.
- **Confident mistakes** are wrong answers at a probability of 0.70 or more, each with its row number in the
  file. A cut-off does not remove them. Read them: they show which answers the model mixes up.
- **Beside a word-count classifier.** From 40 labelled rows on, one row in four is held apart. A word-count
  classifier (TF-IDF and logistic regression, written in numpy inside the package) learns from the other rows
  and is scored on the held-apart ones, next to the model's count on the same rows. The report says which is
  ahead, and says so when the gap is small enough to be chance. If the word-count classifier stays ahead as you
  add rows, use one: [how](support-desk.md#if-a-word-count-classifier-wins). `--seed` changes which rows are
  held apart.
- **Near copies.** If the file holds the same message several times with small changes, a held-apart row is not
  new to a method that learned from its copy, and the word-count classifier and a tuned model both look better
  than they are. The made-up rows above are like that. Remove near copies first.

## Writing good answers

The nano and micro models match words. They do not reason about what an answer means. So the description of an
answer works best when it holds the words that people use when they write about it.

One first-time reader, role-played by an AI agent, tried version 0.3.0 on 32 messages and 7 queues written for
that trial. With the first wording the top answer was right on 14 of 32. After rewording it was right on 23 of 32.
Three of the seven, before and after:

| Answer | Before | After |
|---|---|---|
| `how_to` | question about how to use a feature or set something up | how do I, where do I find, is there a way to, can I, what is the limit |
| `feature_request` | asking for a new feature or an integration we do not have | it would be great if, please add, any plans to support, is it on the roadmap |
| `other` | anything else: thanks, spam, out of office, chit-chat | thanks, thank you, out of the office, sales pitch, spam, hello |

**That gain is overstated, and yours will be too if you work the same way.** The new wording was written while
looking at the same 32 messages that then scored it, so part of the 23 is the test repeating words it was given.
On messages nobody looked at, expect less. To get a number you can trust:

1. Split your labelled rows into two files before you start.
2. Reword the answers against the first file, with `sparrow-decider eval` after each change.
3. Run `eval` once on the second file. That count is the one to report.

What helped in that trial and in our own tests:

- **Describe every answer.** A bare name gives the model one word to match.
- **Use the words of the people who write the text,** not the words of the team that reads it: "charged twice,
  money back" and not "billing dispute".
- **Describe what belongs, not what does not.** The models mostly ignore negation, so "not about refunds" pulls
  refund messages towards that answer.
- **Keep descriptions about as long as each other,** a short list of words or phrases.
- **Give the left-over answer real words** ("thanks, out of office, spam") and not "anything else".
- **Look at "picked N times" under By answer.** An answer picked far more often than it is right is drawing in
  other answers' words: move those words to where they belong.

Rewording has limits. In the same trial "Thanks, that fixed it!" went to the bug queue at 0.78 both before and
after, and two confident mistakes remained. When wording stops helping and you have labels, tune.

## Tune: `sparrow-decider tune`

```bash
sparrow-decider tune rows.csv --out desk-v1
sparrow-decider tune rows.csv --out desk-v1 --options answers.json --question "Which team should handle this message?"
```

It needs at least 40 labelled rows; 200 or more is better. It runs in numpy on your CPU and needs nothing beyond
the package. `nano-general` (the default) and `micro-general` can be tuned; `nano-robot`, `tiny-general` and
`small-general` cannot.

What it does:

1. Holds one row in four apart. These rows are never used in tuning.
2. Tunes the model on the other rows.
3. Scores the held-apart rows three ways: the model before tuning, the tuned model as saved, and a word-count
   classifier that learned from the same rows as the tuning.
4. Saves the tuned model, and prints the cut-off table for it.

The layout, again on the 80 made-up test rows, with descriptions given:

```text
Right answers on the 20 held-apart rows, always answering
  before tuning               19 of 20
  after tuning                20 of 20
  word-count classifier       20 of 20    learned from the same 60 rows (TF-IDF and logistic regression, numpy)

  The tuned model and the word-count classifier are level on these rows: 20 right each.
```

When the word-count classifier has more right answers than the tuned model, the report says "The word-count
classifier is ahead of the tuned model on these rows". When tuning did not beat the starting model, it says
"Tuning did not help on these rows". In both cases the file is still saved, and the report is the reason not to
use it. In our support desk test a word-count classifier did as well as or better than the tuned model from 200
labelled messages on ([results](../../examples/support-desk/evaluation/RESULTS.md)), so expect to see that line.

Using the tuned model:

```bash
sparrow-decider eval other-rows.csv --model desk-v1      # the question and the answers are stored in the model
```

```python
from sparrow_decider import choose
r = choose(text, question, answers, model="desk-v1")     # the same question and the same answers as in tuning
```

- `--out NAME` saves `NAME.sparrow` in `~/.cache/sparrow-decider` (or the first folder in `$SPARROW_MODELS`), where
  `--model NAME`, `connect("NAME")` and `choose(..., model="NAME")` find it. `--out some/path.sparrow` saves it
  there, and you load it by that path. A file that is already there is kept unless you pass `--overwrite`.
- **A tuned model answers one question:** the question and the answers it was tuned on. For anything else use the
  model it started from.
- **Score it only on rows it did not learn from.** On the rows it learned from it looks far better than it is.
- The file is about the size of the model it started from, and it is yours.

## From Python

The commands are thin: the same functions are in the package.

```python
from sparrow_decider.evaluate import evaluate, read_rows
from sparrow_decider.tuning import tune_rows

texts, labels, left_out = read_rows("rows.csv")
answers = {"billing": "charges, payments, refunds", "shipping": "parcels, delivery, tracking"}
report = evaluate(texts, labels, answers, question="Which team should handle this message?")
print(report["always_answering"], report["cutoffs"], report["word_count"])

report = tune_rows(texts, labels, "desk-v1", answers, question="Which team should handle this message?")
print(report["before"]["right"], report["after"]["right"], report["word_count"]["right"], report["ahead"])
```

Both return the dictionary that `--json` prints. These two modules are new in 0.5.0 and may still change in a
0.x release ([versions](../versioning.md)).

**Next:** [Limits](../limits.md) | [Support desk guide](support-desk.md) | [Python guide](../quickstart/python.md)
