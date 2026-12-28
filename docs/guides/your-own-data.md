# Your own data: measure, word the answers, tune

The published numbers were measured on our test sets. This page is about yours. Three commands in the package
work on a file of your own rows. They install nothing more than the package, send nothing anywhere, and need no
code:

| Command | What it does |
|---|---|
| `sparrow-decider eval FILE.csv` | Scores a model on your rows: right answers, coverage at several cut-offs, confident mistakes, and a word-count classifier beside it |
| `sparrow-decider tune FILE.csv --out NAME` | Tunes the default model on part of your rows, reports before and after on the rest, and saves the result under a name |
| `sparrow-decider sort FILE.csv --options answers.txt --out sorted.csv` | Takes rows with no label and writes the same file with an answer, its probability and an "unsure" mark beside each row |

`eval` and `tune` need labelled rows. `sort` needs none: it is the command for the rows that arrive tomorrow.
All three, and `ask`, take the same flags for the question and the answers: `--question` (`--choice` is the same
flag), `-o "name=description"` and `--options FILE`.

## The shortest path, if you have a spreadsheet

Save the sheet as a CSV file with a column called `text`, and write your answers in `answers.txt`, one
`name=description` on each line. Then, in this order:

| Step | Command | Labelled rows needed | What to expect |
|---|---|---|---|
| 1. Sort with no labels | `sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv` | none | A first look, in a minute. The share marked unsure varies widely with the task, and rows marked sure can be wrong: run step 3 on a few labelled rows before you trust it |
| 2. Sort with a few examples (experimental) | `sparrow-decider sort inbox.csv --examples labelled.csv --options answers.txt --out sorted-examples.csv` | 2 or more for each answer | No training step. On two public tasks it was level with tuning at 2 to 5 rows per answer, and behind from 10 |
| 3. Score what you have | `sparrow-decider eval labelled.csv --options answers.txt` | any number; the full report from 40 | Counts on your own rows for the model, the lookup and, from 40 rows, a word-count classifier |
| 4. Tune | `sparrow-decider tune labelled.csv --options answers.txt --out desk-v1` | 40 or more; better from 10 for each answer | A model file of your own. Then `sort inbox.csv --model desk-v1 --out sorted-tuned.csv`. A tuned model is MORE sure on off-topic text: [test it with `--off-topic`](#rows-that-fit-no-answer---off-topic) |

Every figure behind this table is on this page or in [limits](../limits.md#the-experimental-lookup), with the
cases where the method lost. Two things to know before step 1:

- **Do not add an answer that means "none of these".** A described `other`, `escalate` or `none of these` answer
  looks like the way to catch rows that fit nothing. A blind tester tried it on made-up requests and it made
  results worse: the catch-all took rows away from the right answers and still missed rows that fitted nothing,
  while a cut-off with no such answer left those rows to a person. No words describe "everything else", and
  these methods match words. Leave the catch-all out and use the cut-off: a row below it comes back with
  `unsure = yes`, and that is the nearest thing to a "none of these" that you get. It is not a reliable one, and
  least of all after tuning: on a made-up set of ours the model as shipped marked 3 of 20 off-topic messages as
  sure, and a tuned model 18 to 20 of 20. [Rows that fit no answer](#rows-that-fit-no-answer---off-topic) shows
  how to count this on your own rows. `eval` and `sort` print a note when an answer reads like a
  catch-all. If you have a real left-over bucket with words of its own ("thanks, out of office, spam"), that is
  an ordinary answer: describe it with those words and check it with `eval`.
- **A probability is a score, not a share of right answers.** Step 3 shows how many answered rows were wrong at
  each cut-off on your rows. Nothing else tells you that.

## The file

A CSV file with a header row and two columns, `text` and `label`. Other columns are ignored. If your columns have
other names, say which with `--text-column NAME` and `--label-column NAME`; upper and lower case are the same.

```text
text,label
"I was charged twice for one order",billing
"Where is my parcel? It was due on Tuesday",shipping
```

- A row with no text or no label is left out, and the report says how many were.
- `message` is read as `text` and `team` as `label`, so a file exported by the
  [support desk example](support-desk.md) works as it is.
- A file whose columns are called something else is refused with a message that lists the columns it has, for
  example `Its first row is: body, bucket`. Then run `sparrow-decider eval mail.csv --text-column body --label-column bucket`.
- Lines that start with `#` above the header row are skipped.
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

**Your own split.** If you already keep the rows to learn from and the rows to test on in two files, pass both:

```bash
sparrow-decider eval examples.csv --test test.csv --options answers.txt
```

The arms that use labels (the word-count classifier, the lookup with examples) learn from every row of
`examples.csv`, every arm is scored on every row of `test.csv`, and no row is held apart, whatever the number of
rows. The report says how many test rows have a text that is also in the other file, because those rows flatter
every arm that learned from it. `tune` takes the same two files, so a tuned model can be put beside the table on
the same test rows.

**Fewer than 40 labelled rows: a reduced report.** `eval` still runs. Left out are the word-count classifier,
the table of all arms and the advice on which arm was best: with one row in four held apart, 20 rows would
leave 5 to score on, too few to tell two methods apart. In their place each row is scored by the lookup with
the other rows as examples (leave-one-out), beside the model and the lookup with no labels, and the report
prints the `sort --examples` command for your file. Treat that count as an estimate: on public rows the
leave-one-out count ran below the count on new rows with 2 examples per answer, and above it from 10.

This is the layout of the report. The rows here are 80 made-up support messages written for the package's
tests, so the counts show the layout and say nothing about your data:

```text
sparrow-decider eval: tickets.csv, scored on this machine, just now. No network was used.

  package   sparrow-decider 0.5.1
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

Beside a lookup in the same model file (experimental)
  The lookup does not run the model. It picks the answer whose description is nearest to the text in the
  embedding table inside sparrow-nano-general-v1.1, and it does not read the question. Nothing is trained
  and nothing more is installed. Neither count below used a label.
  lookup                      48 of 80 right, always answering
  Sparrow                     51 of 80 right, always answering
  At 0.90, the cut-off the lookup uses, it answers 21 of 80: 10 right, 11 wrong.
  At 0.55, the model's default cut-off, it would answer 67 of 80: 42 right, 25 wrong.
  Its probabilities follow another rule than the model's, so it has its own cut-off; --json lists
  its counts at every cut-off under lookup.

All arms on the 20 held-apart rows
  The arms that use labels took them from the other 60 rows. Tuning is not in this table.
  arm                                                                      right      labels used   size
  word-count classifier                                                     20 of 20    60            11 kB
  lookup in the same model file, labelled rows as examples, no training     20 of 20    60            2.2 MB   experimental
  Sparrow                                                                   13 of 20    none          2.2 MB
  lookup in the same model file, no training                                12 of 20    none          2.2 MB   experimental

  Best on these rows, level at 20 of 20:
    word-count classifier
    lookup in the same model file, labelled rows as examples, no training
  Smallest arm within 2 points of the best: word-count classifier, 20 of 20, 11 kB.
  This is a prompt to look, not a guarantee. In the experiment behind this advice, picking the arm with
  the best held-apart score did not beat simply tuning the default model on 13 of 14 small sets.
  To see a tuned model on the same 20 rows: sparrow-decider tune FILE.csv --out NAME
  To use the lookup: choose(text, question, answers, method="lookup"), or sparrow-decider sort FILE.csv
  --method lookup. It is experimental: see docs/limits.md in the repository.
  With labelled rows as examples: sparrow-decider sort FILE.csv --examples LABELLED.csv --out sorted.csv
  Examples or tuning? The arms above learned from about 15 labelled rows for each answer. On two public
  tasks, with 2 to 5 rows per answer the lookup with examples was level with tuning the model (within 1
  point); from 10 rows per answer tuning was ahead, by 1.5 points at 10 and by 2.5 to 3.5 at 25.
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
- **Beside a lookup in the same model file (experimental, from 0.5.1).** The nano and micro model files hold an
  embedding table: one row of numbers for each word piece. The lookup turns the message and each answer
  ("name: description") into the mean of their rows and picks the nearest answer. It does not run the model and
  does not read the question. It needs no labels, no training and nothing more installed. On the rows above it is
  behind the model (48 to 51); on the 600 benchmark requests it is ahead (365 to 300). Its probabilities follow
  another rule, so it has its own cut-off, 0.90, and its cut-off table is separate (`--json`, under `lookup`).
  The report prints its counts at 0.90 and at the model's default cut-off. On the rows above, with names only and
  no examples, 0.90 does badly: 21 rows answered and 11 of them wrong. With examples, on two public tasks, rows
  at or above 0.90 were right 92 to 98% of the time in 40 runs (89.4% in one of 20 draws of an independent
  check). Your rows decide which of those you get.
  [What it is and where it fails](../limits.md#the-experimental-lookup).
- **All arms on the held-apart rows.** One table with every method on the same held-apart rows: the model, the
  word-count classifier, the lookup with no labels, and the lookup with the other rows as examples (an answer's
  vector becomes four times its description plus the sum of its examples; nothing is trained). Each row gives
  the labels it used and its size. Below the table the report names the best arm and the smallest arm within 2
  points of it. **This is a prompt to look, not a guarantee.** In the experiment behind this advice (14 small
  sets, 12 of them made up by us), picking the arm with the best held-apart score did not beat simply tuning
  the default model on 13 of the 14: it was 2 points or more ahead on 1 and 2 points or more behind on 8. With
  few held-apart rows the best arm changes from one `--seed` to the next. Tuning is not in the table, because it
  takes longer; `sparrow-decider tune` holds the same rows apart and prints the tuned model's count on them.
- **Examples or tuning?** The last lines say how many labelled rows for each answer the arms learned from, and
  what we measured on two tasks from one public set (Amazon MASSIVE, 60 and 18 answers; 5 draws of examples
  each): with 2 and 5 rows per answer the lookup with examples was level with tuning the default model (within
  1 point). From 10 rows per answer tuning was ahead, by 1.5 points at 10 and by 2.5 to 3.5 at 25. So: a
  handful of rows per answer, use them as examples; from about 10 per answer, tune.
- **A row for someone else's embeddings, only if you installed them.** If the `model2vec` package is installed and
  its `minishlab/potion-base-8M` table (about 30 MB) is already on this computer, the table gets two more rows:
  a lookup in that table, with and without examples. Those embeddings are MinishLab's, not ours, and neither the
  package nor the table is part of sparrow-decider or installed by it. `eval` fetches nothing: without the table
  on disk it prints the one command that fetches it and leaves the rows out. `$SPARROW_MODEL2VEC` names a folder
  that holds the table, if it is somewhere else.
- **Near copies.** If the file holds the same message several times with small changes, a held-apart row is not
  new to a method that learned from its copy, and the word-count classifier and a tuned model both look better
  than they are. The made-up rows above are like that. Remove near copies first.

## Rows that fit no answer: `--off-topic`

Real inboxes hold messages that belong to none of your answers. `eval` cannot score them as labelled rows: a
label must be one of the answers, and a label such as `handover` or `none` is refused. Its cut-off tables are
therefore about in-topic rows only, and they look better than what you will get when off-topic text arrives.

Put such rows in a file of their own, with a header row and a `text` column (no label), and pass it to `eval`
or to `tune`:

```bash
sparrow-decider eval labelled.csv --options answers.txt --off-topic off-topic.csv
sparrow-decider tune labelled.csv --options answers.txt --off-topic off-topic.csv --out desk-v1
```

The report gains one table: how many of those rows come back sure at each cut-off. Every one of them is a
mistake, whatever the answer. This is `tune` on our made-up set (a fictional office IT helpdesk, 5 answers, 60
rows to tune on, 20 off-topic messages):

```text
Off-topic rows: 20 from offtopic.csv, which should all come back unsure
  How many come back sure (wrong, whatever the answer) at each cut-off:
  cut-off                 before tuning          after tuning
  0.50                          4 of 20              18 of 20
  0.52 (default)                3 of 20              18 of 20
  0.70                          1 of 20              12 of 20
  0.90                          0 of 20               4 of 20
  0.95                          0 of 20               3 of 20
  0.99                          0 of 20               0 of 20
  Sure at the default cut-off, after tuning, the surest first:
  0.98   picked network   "the air conditioning is too cold on our side"
  0.97   picked accounts   "my payslip shows the wrong tax code"
```

`eval` prints the same table for the model it scores, with the experimental lookup beside it, with and without
your labelled rows as examples. In Python: `evaluate(..., off_topic=[texts])` and `tune_rows(..., off_topic=[texts])`;
the counts are under `off_topic` in the report. Without the option, both reports hold what they held before,
and `tune` adds the warning below.

**Tuning makes this worse.** A tuned model becomes more sure on text unlike its training rows. Every row it
learned from had an answer, so it learns that every text has one. With three tunings of that set, 18 to 20 of
the 20 off-topic messages came back sure, against 3 for the model as shipped, and 4 to 8 were still sure at
0.90. The `tune` report prints this warning every time. What helped there, and at what price, is in
[limits](../limits.md#text-that-fits-no-answer-and-tuned-models): a higher cut-off for the tuned model, or the
experimental lookup with examples at its own 0.90 cut-off. These are advice with their numbers from small
made-up sets, and the sets disagree: the lookup marked 0 of 20 off-topic messages as sure on one and 9 of 20 on
another. Count it on your own rows with `--off-topic` before you rely on either. No default has changed.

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
- **Give a left-over answer real words** ("thanks, out of office, spam") and not "anything else". An answer
  that only means "none of these" has no words to match: leave it out, use the cut-off, and count what the
  cut-off lets through with [`--off-topic`](#rows-that-fit-no-answer---off-topic)
  ([why](#the-shortest-path-if-you-have-a-spreadsheet)).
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

**How long it takes.** It makes six passes over the rows and prints a line on stderr after each, with the seconds
so far; `--quiet` turns the lines off, and `--json` on stdout is not touched by them. 535 rows with 11 answers took
13 to 17 seconds in a container on a laptop; expect seconds for a hundred rows and minutes for thousands. The
command limits the maths library to one thread, which is the quickest setting for these small matrices. Version
0.5.0 did not, and the same run took over three minutes there. [Maths threads](../models.md#maths-threads) has
the measurements, and says what to set when you call `tune_rows()` from Python.

**Your own split.** `sparrow-decider tune examples.csv --test test.csv --out desk-v1` holds nothing apart: it
tunes on every row of `examples.csv` (still 40 or more) and reports on the rows of `test.csv`. Use it when you
keep a test file of your own, or when you do not want a quarter of your labelled rows left out of the model.

What it does, without `--test`:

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
  model it started from. Asked another question, other answers, a yes/no or a score, it still answers, and the
  answer can be confident and wrong; from 0.5.1 it gives a `UserWarning` the first time that happens.
- Tuning a model that is already tuned is allowed, and the report says "It was tuned before". If the rows are the
  ones it learned from the first time, the held-apart counts flatter it.
- **Score it only on rows it did not learn from.** On the rows it learned from it looks far better than it is.
- **It is more sure on off-topic text than the model it started from.** Its unsure mark is not a reliable "none
  of these": [count it on your own rows with `--off-topic`](#rows-that-fit-no-answer---off-topic).
- The file is about the size of the model it started from, and it is yours.
- **The saved model learned from three rows in four.** The held-apart rows are not in it, which is what makes
  the report's "after tuning" count fair. With `--test FILE` it learns from every row of the first file.
- **A new answer means tuning again.** A tuned model knows the answers it was tuned on. To add a seventh team,
  label rows for it and run `tune` again; until then, use the model you started from, which takes any answers.

## Sort new rows: `sparrow-decider sort`

```bash
sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv
sparrow-decider sort inbox.csv -o "billing=charges, payments, refunds" -o "shipping=parcels, delivery, tracking" --out sorted.csv
sparrow-decider sort inbox.csv --model desk-v1 --out sorted.csv          # a tuned model carries its question and answers
sparrow-decider sort inbox.csv --model desk-v1 --out sorted.csv --cutoff 0.8 --overwrite
```

The file needs a header row and a column called `text` (or `message`); `--text-column NAME` names another. It
needs no label column. `answers.txt` holds one `name=description` on each line. The output is the same file, rows
in the same order and every column kept, with three columns added:

| Column | What it holds |
|---|---|
| `answer` | the top answer for the row, sure or not |
| `probability` | the probability of that answer, 0 to 1 |
| `unsure` | `yes` when the probability is below the cut-off, `no` otherwise. A row with no text gets `yes` and no answer |

```text
text,answer,probability,unsure
I was charged twice for the same order,billing,0.8515,no
I need a refund for the double charge,billing,0.9788,no
My delivery went to the wrong address,shipping,0.9727,no
```

It then prints a short summary: how many rows it answered, how many it left for a person, and the same two
counts for each answer. In a spreadsheet, filter on `unsure` to get the rows for a person, and sort on `answer`
to get the buckets.

- **The cut-off** is the default for the number of answers unless you pass `--cutoff`. Choose it from the
  cut-off table that `eval` prints for labelled rows of the same kind.
- **An answered row can still be wrong.** A cut-off reduces confident mistakes and does not remove them.
- An `--out` file that is already there is kept unless you pass `--overwrite`, and `--out` cannot be the file
  being read. `--out -` writes the sorted file to the terminal and the summary to stderr.
- If the file already has a column called `answer`, `probability` or `unsure`, the new columns are called
  `sparrow_answer`, `sparrow_probability` and `sparrow_unsure`, and the summary says so.
- **A row with more cells than the header row** keeps its extra cells, under columns with no name, so the new
  columns line up in every row; the summary counts such rows and names the first. It often means a comma inside
  a text that was not put in quotes.
- The sorted file keeps the line endings and the byte-order mark of the file it read. Past 5,000 rows a
  progress line goes to stderr.

### With a few labelled rows as examples (experimental)

```bash
sparrow-decider sort inbox.csv --examples labelled.csv --out sorted.csv                          # the answers are the labels
sparrow-decider sort inbox.csv --examples labelled.csv --options answers.txt --out sorted.csv    # better: described answers
sparrow-decider sort inbox.csv --examples labelled.csv --options answers.txt --cutoff from-examples --out sorted.csv
```

These are three ways to write the same file. `sort` does not replace a file that is already there: add
`--overwrite` to the second and third, or give another `--out`.

`labelled.csv` has the columns `text` and `label`. Its rows become examples of each answer. Nothing is trained
and no model file is written: add a row to the file and the next run uses it. This is the
[experimental lookup](../limits.md#the-experimental-lookup) (`--method lookup`, which `--examples` selects): it
does not run the model, and the question is not read.

- **Its cut-off is 0.90,** not the default for the number of answers, because its probabilities follow another
  rule. Measured on two tasks from one public set with 2 to 25 example rows per answer: rows at or above 0.90
  were right 92 to 98% of the time in each of 40 runs, and on average those were 15 to 24% of rows with 60
  answers and 32 to 42% with 18. In an independent check on the 600 benchmark requests (5 examples per answer,
  20 draws) it was 94 to 100% in 19 draws and 89.4% in one, with 27 to 33% of rows answered. The rest came back
  unsure. 3 to 7 rows in 100 at or above 0.90 were wrong, and 0.90 does not
  mean 90% on your rows.
- **A lower cut-off answers more rows and gets more of them wrong.** With the model's default cut-off (0.41 and
  0.43 in those runs) the rows the lookup answered were right only 75 to 83% of the time. `sort` prints a
  warning when you pass a cut-off under 0.90.
- **`--cutoff from-examples`** sets the cut-off from the examples themselves: each example is scored with
  itself left out, and the cut-off is the lowest one at which those rows were right 95 in 100 times. The summary
  prints the cut-off, how it was set, and how many example rows were at or above it. It is used only when every
  answer has 10 or more examples and at least 10 example rows are at or above the cut-off; otherwise `sort`
  says why and uses 0.90. In our runs the share right on new rows was 0 to 2 points under the target on average
  and as low as 91.6% in one run of ten, and the share of rows answered moved by 13 to 26 points from one draw
  of examples to another. It is an estimate, not a promise of 95. The cut-off it sets is often under 0.90, and
  `sort` then prints the same warning as for a low cut-off typed by hand: in an independent check on the 600
  benchmark requests (10 examples per answer, 20 draws) it was under 0.90 every time and the share right on new
  rows was under 90% in 5 draws (lowest 85.7%), where the fixed 0.90 gave 95.7% or more.
- **When to tune instead.** With 2 to 5 rows per answer this lookup was level with tuning on those two tasks;
  from 10 rows per answer tuning was ahead. The summary says which side of that line your file is on.
- The measurements are two tasks from one public set, with the same number of examples for every answer.
  Uneven example sets were not tested. Run `eval` on your own rows.

## From Python

The commands are thin: the same functions are in the package.

```python
from sparrow_decider.evaluate import evaluate, read_rows
from sparrow_decider.sorting import sort_file
from sparrow_decider.tuning import tune_rows

texts, labels, left_out = read_rows("rows.csv")
answers = {"billing": "charges, payments, refunds", "shipping": "parcels, delivery, tracking"}
report = evaluate(texts, labels, answers, question="Which team should handle this message?")
print(report["always_answering"], report["cutoffs"], report["word_count"])

report = tune_rows(texts, labels, "desk-v1", answers, question="Which team should handle this message?")
print(report["before"]["right"], report["after"]["right"], report["word_count"]["right"], report["ahead"])

summary = sort_file("inbox.csv", "sorted.csv", model="desk-v1")      # rows with no label
print(summary["answered"], summary["left_for_a_person"])
```

Both return the dictionary that `--json` prints. These two modules are new in 0.5.0 and may still change in a
0.x release ([versions](../versioning.md)).

**Next:** [Limits](../limits.md) | [Support desk guide](support-desk.md) | [Python guide](../quickstart/python.md)
