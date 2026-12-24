# Sort a support inbox

A small desk that reads each customer message, picks the team that should handle it, and shows how sure it is. Sure ones go to the team. Unsure
ones wait for a person. Your corrections are kept, and you can tune the model on them.

It runs on your own computer. There is no account or key, and once installed it needs no network.

**Tested:** on 1,002 role-played messages to an online store, the model picked the right one of ten teams for 54.3% as shipped, and for 87.7% after tuning on
1,000 labelled messages. A plain word-count classifier trained on the same labels reached 90.2%. So why use the desk? You can start with no labels, unsure
messages wait for a person, corrections are kept, and `compare` tells you which method wins on your own messages.
[Results and limits](../../examples/support-desk/evaluation/RESULTS.md).

## Start it

You need Python 3.10 or newer.

```bash
git clone https://github.com/sparrow-decider/sparrow-decider
cd sparrow-decider
pip install .
cd examples/support-desk
python desk.py --sample
```

The page opens with 26 made-up messages: 15 already have a team, and 11 wait for you. Pick a team for one, look at **Messages**, then
**Export CSV**. Stop with Ctrl+C. The sample desk keeps nothing.

The sample teams come with a ready-made model, tuned on 1,000 role-played messages and 535 that we wrote. It sends a message on only at 90% or above.

- On the 1,002 role-played test messages it picked the right team for 861 (85.9%). At its cut-off it sent 58.7% on, and 2.7% of those went to the wrong team.
- On 220 harder messages written by an AI agent, such as double charges, spam and thank-you notes, it sent 50 on, 4 of them wrongly. The rest waited for a person.

Neither set is real customer mail. Check it on your own messages.

## Use it with your messages

```bash
python desk.py
```

Paste messages with an empty line between them, or choose a CSV or JSON file with a `message` column. `id` and `subject` columns are used if they are
there. Everything is stored in the folder `desk-data`.

Without the web page, for a script or a nightly job:

```bash
python desk.py route samples.csv > sorted.csv
echo "Where is my parcel?" | python desk.py route - --json
```

`person` is true when the message should wait for a person.

Thanks, spam, job requests and the like belong to no team. Press **No team** for those. In a CSV of labelled messages, write `No team` in the `team` column.
Tuning uses them to teach the model to be unsure about such messages.

## Use your own teams

Edit `desk.json`. Say what each team handles, in the words customers use:

```json
"teams": {
  "Billing": "charges, invoices, refunds, payment cards",
  "Technical": "errors, outages, something does not work",
  "Other": "thanks, spam, anything else"
}
```

The ready-made model knows only the ten sample teams. With other teams the desk starts from an untuned model, which guesses wrong often, so
most messages wait for you at first. Answer them, then tune.

## Tune it on your answers

Open **Accuracy** and press **Tune now** once you have 50 answers. Aim for 200 or more. You see the result before the new model is used, and you can
go back. If you already have labelled messages, use a CSV with `message` and `team` columns.

Without the desk, `sparrow-decider tune labelled.csv --out NAME` does the tuning from the package alone and reports the
same comparison: see [Your own data](your-own-data.md#tune-sparrow-decider-tune).

To try this with public data first (a 37 MB download):

```bash
python evaluation/prepare_data.py --out routing
python desk.py tune routing/tune-me.csv --model nano-general --data trial
python desk.py check routing/check-me.csv --data trial
```

Our run printed:

```text
Tuned on 200 messages. Scores are for messages each trial model had not seen:
                        right team   handled alone  wrong of those
starting model                 58%              4%              0%
after tuning                   78%             63%              7%
always the top team            12%
cut-off: 0.77
```

Tuning takes minutes on an ordinary computer and needs no GPU. The result is one file of about 2 MB in your data folder. It is yours: copy it, version it, or
load it from your own program.

## How the cut-off works

- The desk sets the lowest probability at which at most 1 in 10 of the messages it handles alone should go to the wrong team. It uses only messages
  the trial models had not seen.
- If your labels cannot support such a cut-off, every message goes to a person.
- A message marked **No team** counts as wrong if the model would have sent it to a team.
- One in ten sure messages is shown to you as well, so mistakes made with confidence do not stay hidden.
- Expect to miss the target by a few points: with 200 labels, our test gave 12.7% wrong against a target of 10%.

## When to use something else

- **Your teams rarely change and you have 200 or more labelled messages.** A plain word-count classifier did as well or better in our test. Compare both on
  your own messages:

  ```bash
  python desk.py compare routing/tune-me.csv
  ```

  It says which one did better, or that there is no clear winner, and **Accuracy** shows the same after each tuning. Nothing more needs
  installing: the classifier is `wordcount.py` beside the desk, about 100 lines of numpy. If scikit-learn is installed the desk uses that
  instead, as our published results did, and the output says which one made the numbers. The two agree closely but not exactly. If the
  classifier wins, see [below](#if-a-word-count-classifier-wins).

- **You need more than a team**, such as a reply, a summary or facts pulled from the message. Use a language model.
- **Messages that must never be missed**, such as threats or legal notices. Keep a separate rule for them.
- **Several people working at once.** This desk has no sign-in and listens only on your computer.

**Urgency** can be switched on under **Accuracy**. It is a preview: we have not tested how often it is right, and it never changes where a message goes.

## If a word-count classifier wins

Use it. The desk cannot route with one yet, so train it in your own program from your answers. Press **Export CSV**, put `support-desk.csv` in
`examples/support-desk`, and run this there. The recipe uses scikit-learn (`pip install scikit-learn`). To stay with numpy alone, `WordCounts` in
`wordcount.py` has the same `fit` and `predict_proba`, and takes team numbers in place of names:

```python
import csv, warnings
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_predict
from sklearn.pipeline import make_pipeline
from desk import pick_cutoff

warnings.simplefilter("ignore", FutureWarning)
rows = [r for r in csv.DictReader(open("support-desk.csv", encoding="utf-8-sig")) if r["status"] == "answered"]
messages, teams = [r["message"] for r in rows], [r["team"] for r in rows]

# for "letter groups", use TfidfVectorizer(sublinear_tf=True, analyzer="char_wb", ngram_range=(2, 5))
model = make_pipeline(TfidfVectorizer(sublinear_tf=True, ngram_range=(1, 2)), LogisticRegression(C=100, max_iter=2000))
held_out = cross_val_predict(model, messages, teams, cv=5, method="predict_proba")
names = sorted(set(teams))
cutoff = pick_cutoff(held_out.max(1), [names[i] == t for i, t in zip(held_out.argmax(1), teams)])

model.fit(messages, teams)
p = model.predict_proba(["Where is my parcel?"])[0]
sure = cutoff is not None and p.max() >= cutoff
print(names[p.argmax()] if sure else "a person", round(p.max(), 2))
```

You can keep the desk for reviewing and labelling, and repeat this when you have more answers.

## Use the model in your own program

```python
import json
from sparrow_decider import Decider

desk = json.load(open("examples/support-desk/desk.json"))
model = Decider.load("examples/support-desk/online-store.sparrow")

answer = model.choose("I forgot my password and the reset email never arrives",
                      desk["question"], desk["teams"], min_probability=0.9)
print(answer.value or "a person", answer.probability)   # Sign-in 0.961
```

A tuned model answers only the question it was tuned on. Use the untuned model for other questions.

**Next:** [already using Jev?](compare-jev.md) or [ask other questions from Python](../quickstart/python.md).
