# Test plan: team routing for a support desk

Written 2026-12-23, before any model was run on this data. Results go to RESULTS.md. If a line below is missed, RESULTS.md says so.

## Question

Can a small model, run on an ordinary computer and tuned on a desk's own labelled messages, send customer messages to the
right team, and does it know when to leave a message to a person?

Only team routing is tested. Urgency has no labels in this data, so it is not tested and stays off by default. The "a person
should look" step is the cut-off on the routing probability. It is not a separate yes/no question to the model.

## Data

- [ABCD v1.1](https://github.com/asappresearch/abcd) by ASAPP Research, MIT licence, which allows commercial use. Fixed commit
  and checksum in `prepare_data.py`. English.
- Real typing by people, in role-play: one person played the customer of a made-up online store from a written prompt, another
  the agent. They are not messages from paying customers. Claims must say so.
- One row per conversation: the customer's opening words, stopped at the first agent turn after 8 customer words. Median 17 words.
- The label is the reason the "customer" was given, one of ABCD's ten, renamed as ten teams. None merged or removed.
  An opening may not reveal the reason, so 100% is not possible.
- ABCD's own split: train 7,863, dev 992, test 1,002 after removing repeated texts. A text in test is never in dev or train.
- Overlap with our training corpora (`overlap.py`, 697,708 rows): no message appears. 16 test messages share a run of 8 words with
  a training row, all everyday phrases such as "can you tell me the status of my".

## Methods

| | Method |
|---|---|
| A | most common team in the labelled messages |
| B | TF-IDF word counts and logistic regression (scikit-learn), on the same labelled messages |
| C | sparrow-nano-general-v1.1 and sparrow-micro-general-v1.1 as shipped, with the questions in `desk.json` |
| D | the same two models tuned by `desk.py tune` on 50, 200 and 1,000 labelled messages, on a CPU |

- Three seeds. A seed draws 1,000 messages from train at random; its first 50 and first 200 are the smaller sets.
- Settings for B and D may be chosen on dev. Dev labels are never used to train or to set a cut-off. The test set is opened once,
  after the settings are committed.

## Cut-off

- The desk accepts at most 1 wrong in 10 among the messages handled without a person (JUDGEMENT).
- The cut-off uses only the labelled messages of that run: 5-fold cross-validation, then the lowest cut-off that meets the rule in
  `desk.py`. The as-shipped models use the 200-message set. With too few messages to meet the rule there is no cut-off
  and everything goes to a person.
- "Handled alone" is the share of test messages at or above the cut-off. "Wrong among those" is the error on them.

## Pass bar

| | Line | Needed |
|---|---|---|
| S1 | tuned nano, 1,000 labels, accuracy, mean of 3 seeds | at least 0.70 |
| S2 | tuned minus as shipped, same model, for each size we recommend | 95% interval above 0 |
| S3 | tuned nano minus B at the same size | 95% interval not wholly below 0. If it is, we tell readers to use B at that size |
| S4 | tuned nano, 1,000 labels: handled alone | at least 30% of test messages |
| S5 | tuned nano, 1,000 labels: wrong among those | at most 12%, mean of 3 seeds |
| S6 | control: tuned on shuffled labels, 1,000 | accuracy at most 0.15 |

Intervals are paired bootstraps over test messages (10,000 draws) of the difference averaged over the three seeds.
"Available" may be used for team routing on this kind of message only if S1, S2, S4, S5 and S6 pass. S3 decides the advice, not the label.

## Settings chosen on dev (2026-12-23, before the test set was opened)

- Tuning: 30 passes, batches of 32, Adam, step 0.06 for word vectors and 0.0003 for the rest, 40% of words dropped at random in training.
  About 20 combinations were tried on nano with dev. The same settings are used for micro.
- Word counts: words 1-2 with C = 100, and in-word pieces of 2-5 letters with C = 100. 12 combinations were tried. Both are
  reported, and S3 counts against us if either one wins.
- Cut-off: at least 20 messages above it, and the share of wrong ones plus one standard error (Wilson) at most 10%. A version without
  the margin let too many wrong ones through with 50 labels. The baselines get the same rule and the same temperature step.
- Before tuning, `desk.json` uses 0.9 (JUDGEMENT, from dev: nano handled 12% alone, 15% of them wrong).

## Addendum: comparison with Claude Haiku 5.5 (2026-12-23, before the test set was opened)

No test answer had been computed for any method when this was committed. The test messages had been used only to remove repeats and
to check overlap. **No Haiku call has been made.** (This section was shortened
when the repository was published. No rule was changed.) It runs only if S1, S2, S4, S5 and S6 pass.
The free methods open the test first. The rules, both prompts and the way to choose between them are fixed here, so
nothing about Haiku can be changed after seeing those results.

- **Sparrow:** tuned nano, 1,000 labels, three seeds, with the cut-off from the plan above. Haiku's answers play no part in it.
- **Haiku:** Haiku 5.5, thinking off, low effort, output limited to the ten team names. Question, names and descriptions as in `desk.json`.
- **Prompts:** `haiku_prompts.py`. p1 is plain. p2 adds 20 examples, two per team, from the seed 0 sample of labelled messages. Both run on
  the same 100 dev messages (`random.Random(5).sample` of the dev ids). The more accurate is kept; a tie goes to p1. It is then frozen and
  runs once over the test messages. An unusable reply or failed call gets one retry, then counts as wrong and is reported.
- **Main comparison:** only the messages Sparrow kept: Sparrow's accuracy minus Haiku's on those same messages.

| | Rule |
|---|---|
| R1 | Sparrow keeps at least 30% of test messages, mean of three seeds |
| R2 | On the kept messages, the lower end of the paired 95% interval of the difference is above -4 points. Test messages are resampled and the three seeds averaged |
| R3 | Both word-count classifiers, with the same labels and cut-off rule, are shown beside it. If one keeps at least as many with no more errors, we tell readers to use it for this case |

- If R1 or R2 fails, we write: "This test does not support using Sparrow to reduce LLM calls."
- No speed figures. The accuracy of the pair appears only in the table.

## Addendum: the ready-made model on topics ABCD does not cover (2026-12-23)

**The fault.** `online-store.sparrow` sent "I was charged twice for my order" to Subscriptions at 0.95, above its 0.8 cut-off. ABCD has no message about a double
charge, and the description of Billing disputes did not mention one. A model tuned on a closed list of reasons can be sure and wrong about anything outside it.

**The ABCD test set has already been opened.** A rerun on it is a regression check, not a fresh test. The three-seed results stay as they are: they
describe the plain method with `desk-tested.json`, a copy of the settings used then.

**Topics ABCD misses or hardly has.** With a team: double charge, wrong amount or invoice, invoice or receipt needed, payment taken but no order, money back without a
return, gift card trouble (Billing disputes); damaged, faulty or wrong item, exchange (Returns); part of a parcel missing, lost parcel (Shipping); cancel or pause a
subscription (Subscriptions); close the account, stop emails (Account details); app or site error (Website problems); locked account (Sign-in). With no team: thanks and
praise, spam and sales pitches, asking for a human, complaints with no detail, jobs, press, partnership and wholesale, wrong number or off topic, legal threats, unclear or
empty text.

**What changes**

1. Team descriptions in `desk.json` name these topics.
2. `extra-messages.csv`: messages written by us for these topics, marked as author-written, under Apache-2.0 like the rest of the repository.
3. Messages that fit no team are used to teach doubt: the training target is an equal share for every team, so no team gets a high probability. A person can also
   answer "No team" in the desk, and tuning uses that in the same way.
4. The model is tuned on the same 1,000 ABCD messages as before (seed 0) plus `extra-messages.csv`.
5. The cut-off comes from a rule: on held-out answers (5 folds), the lowest cut-off at which wrong ones, plus one standard error, are at most 5% of those handled alone,
   worked out separately on the ABCD part and on the author-written part. The higher of the two is used, rounded up to 0.01. A no-team message handled alone
   counts as wrong.

Settings may be chosen on ABCD dev and on a second set written by us (`extra-dev.csv`), never on the sets below.

**How it is tested.** A separate AI agent gets only the team list and the topic names. It writes and labels at least 150 messages, at least 40 of which fit no team. Whoever builds the
model does not open that file until the model, its cut-off and this bar are committed. It is scored once, for the old and the new model. It is not real customer mail
either, and one writer has a style, so a pass shows that this fault is fixed and not how the model does on your mail.

| | Line | Needed |
|---|---|---|
| T1 | new set: wrong among those handled alone, no-team messages included | at most 10% |
| T2 | new set: no-team messages sent to a team | at most 10% |
| T3 | new set: billing topics (double charge, wrong amount, payment but no order, money back, invoice) sent to a wrong team | at most 5% |
| T4 | new set: every topic with 5 messages or more | at most 20% sent to a wrong team |
| T5 | new set: messages with a team that are handled alone | at least 30% |
| T6 | ABCD test, regression check | at least 85.8% right (at most 1.5 points below 87.3%), and at most 10% wrong of those handled alone |
| T7 | the four reported sentences | none sent to a wrong team |

"Sent" means at or above the cut-off. If any line is missed, the ready-made model is removed: the desk starts with the general model and leaves the unsure ones to a person, and
the text says so. The new set is not used twice. Another attempt needs another set.

### What was built, written down before the new set was opened (2026-12-23)

- **Messages:** `extra-messages.csv` has 535 author-written messages, 212 of them with no team. `extra-dev.csv` has 66 more, used only to choose settings. The first round had 260
  messages. On its own held-out folds no usable cut-off came out, so a second round of 275 was added.
- **Settings:** 12 combinations were tried on held-out folds, ABCD dev and `extra-dev.csv`, among them an explicit "No team" answer and the larger micro model. Neither was better.
  Kept: nano, 30 epochs, a word learning rate of 0.03, author-written messages counted twice.
- **Cut-off by the rule:** 0.72 on the ABCD part, 0.90 on the author-written part, so 0.90.
- **On dev:** ABCD 88.2% right, 62.4% handled alone, 1.8% of those wrong. `extra-dev.csv`: 21 of 66 sent, 1 of them to a wrong team.
- **The new set:** 220 messages, 85 with no team, by a separate AI agent. SHA-256 `4d23dd74b636992d6f7676f650efdbd71d1f2f18d1045b6c2306ce1cc64d4a92`. The builder has seen only the counts.
  The writer notes that some labels are a judgement call, mostly between Billing disputes and Subscriptions, Orders or Store questions. Labels are not changed after scoring.
- **Scoring:** `score_ready.py`, run once.
