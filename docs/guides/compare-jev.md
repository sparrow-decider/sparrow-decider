# Already using Jev?

Then keep it for the work it does well. Jev is TypeSafe's hosted decision model. It takes the same kinds of question as Sparrow Decider: pick one, yes or no,
rate on a scale. This page helps you decide whether Sparrow is worth adding for one job, such as sorting a support inbox.

We have **not** tested the two against each other, so we make no claim about which is more accurate or faster.

Facts about Jev are from TypeSafe's public pages, read on 2026-12-23. They may have changed since.

## Choose Jev when

- **You want one general model that is ready for many questions.** Ours are small and narrow. As shipped, our default model picked the right one of ten
  support teams 54.3% of the time in [our test](../../examples/support-desk/evaluation/RESULTS.md).
- **You ask yes-or-no questions.** Ours are near chance on our general yes-or-no test. Jev has [a question type for them](https://docs.typesafe.ai/primitives/noul.md)
  and a [guide to tuning the wording](https://docs.typesafe.ai/cookbooks/question_tuning.md) on your labels.
- **You send long input.** Jev takes [32,000 tokens for each question by default](https://docs.typesafe.ai/pricing). Ours read the first 512 of the message.
- **You need images.** Jev [accepts PNG and JPEG](https://docs.typesafe.ai/images.md). TypeSafe says on that page that images are not yet up to its standards for
  production. The Sparrow models in this package read text only.
- **You need compliance paperwork.** TypeSafe offers [a SOC 2 Type II report on request, and zero data retention for enterprise customers](https://typesafe.ai/enterprise).
  We have no such report.
- **You want a vendor to run it and commit to a version.** Jev 1.16 has [a guaranteed life of 24 months](https://docs.typesafe.ai/pricing) from December 16, 2026.
- **Price is your concern.** Jev is already cheap: [0.042 USD per million input tokens, output free](https://typesafe.ai/pricing). Jev 1.16 is half that until December 31, 2026. Saving money
  is rarely a reason to switch.

TypeSafe also has its own [support inbox guide for n8n](https://docs.typesafe.ai/cookbooks/n8n_support_triage.md). It routes to five teams and holds unsure
messages for a person. TypeSafe reports 44 of 50 test messages routed, 43 of them correctly. If you use n8n, start there. Those are different
messages and teams from ours, so do not compare the numbers.

## Add Sparrow when

- **The message should not leave your program.** The model runs inside it. No account, key or network.
- **You want the model itself tuned on your cases.** Tuning on 1,000 labelled messages took our default model from 54.3% to 87.7% right in that test, on an ordinary
  computer.
- **You want to keep the model.** It is a file of about 2 MB. Nobody can change or retire it but you.
- **You want a desk you can open today.** The [support desk](support-desk.md) has a review queue, corrections, tuning and export, and is free under Apache-2.0.
  Its ready-made model is cautious. On 220 new messages written by an AI agent it sent 50 to a team, 4 of them wrongly (an earlier version: 35 of 52).
  About two in three messages that have a team wait for a person, so plan for that work until you tune it on your own messages.

One caution. For a fixed list of teams with 200 or more labelled messages, a plain word-count classifier did as well as our tuned model or better: 90.2%
against 87.7% with the same 1,000 labels. The desk can run that comparison on your messages and tells you which one won.

## Side by side

| | Jev | Sparrow Decider |
|---|---|---|
| Where it runs | [Hosted API only](https://typesafe.ai/enterprise). TypeSafe says it cannot run in your own cloud or offices | Inside your program, or on your server |
| To start | [An API key](https://docs.typesafe.ai/introduction/quickstart.md) from TypeSafe's console | `pip install`, no account |
| Fits your cases by | [Your wording, rules and examples in each request](https://docs.typesafe.ai/pricing). "Jev is not fine-tuned or LoRA-adapted with customer data" | The same, and by tuning the model on your labels |
| Your data | [Sent to TypeSafe. Not used to train its models](https://typesafe.ai/enterprise) | Stays where your program runs |
| Input | [Text and images](https://docs.typesafe.ai/pricing) | Text |
| Length | [32k tokens a question, 64k a request; 262k with an opt-in header](https://docs.typesafe.ai/pricing) | 512 tokens of the message |
| Known weak spots | [Listed by TypeSafe](https://docs.typesafe.ai/model-jaggedness.md): counting, arithmetic, dates, unrelated text in the input | Yes-or-no questions, reasoning, anything that needs knowledge of the world |
| Price | [0.042 USD per million input tokens](https://typesafe.ai/pricing) | Free. You run it |
| Support and compliance | [SOC 2 Type II report on request](https://typesafe.ai/enterprise) | Community project. No compliance report |

## Try both on your own messages

1. Label 200 real messages with the right team.
2. Run `python desk.py compare your-labels.csv` in [the support desk](support-desk.md) for Sparrow and the word-count classifiers.
3. Send the same messages to Jev with the same team names and descriptions.
4. Compare the wrong ones among those each would handle alone, not only the total.

You can also use both: let Sparrow handle the messages it is sure of, and send the rest to Jev or to a person. We have not tested that combination.

---

Jev and TypeSafe are names of TypeSafe AI. We are not affiliated with or endorsed by them. If something here is out of date,
[open an issue](https://github.com/sparrow-decider/sparrow-decider/issues) and we will correct it.
