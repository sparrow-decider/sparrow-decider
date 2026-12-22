# sparrow-nano-languages: test plan (written before any training run)

**Status: trained and tested on 2026-12-23, not released.** It met P1, P2, P5, P6 and P8, and missed P3, P4 and P7. The full
results will be published with the model, if it is released. The plan below is as it was before training.

Working name. One Edge model that sorts short messages in English, Tamil and Spanish by choosing
from a list of options, in the existing static format.

**This model trains on Amazon MASSIVE.** The existing general models (nano-general, micro-general and
the rest) never did, and their benchmark rows are not touched. Results here must never be put in
the same table as "never trained on MASSIVE" rows without saying so.

Known before writing this plan: row counts and label counts of the public sets (including the MASSIVE
ta-IN test label counts and the category counts of IndicSentiment). No model or baseline had been
scored on any test set.

## Data

Listed with URL and licence in DATA.md. Training: MASSIVE 1.1 train (en-US, ta-IN, es-ES), CLINC150
train, BANKING77 train, sentence pairs from Google SMOL and Tatoeba, and Tamil words with Latin-letter
spellings from Aksharantar. Sets with a non-commercial, share-alike or unknown licence are not used for training.

- **Seen intents:** 42 of the 60 MASSIVE intents.
- **Validation held-out intents (6):** play_radio, qa_stock, iot_cleaning, calendar_remove, alarm_query,
  recommendation_events. Used to choose the recipe; never trained on.
- **Test held-out intents (12):** transport_taxi, play_podcasts, qa_currency, iot_coffee, recommendation_movies,
  social_post, lists_remove, datetime_convert, iot_hue_lightdim, takeaway_order, email_addcontact, general_joke.
  Their messages and their option texts are in no training or validation row, in any language.
  CLINC150 and BANKING77 intents that mean the same as a held-out intent are dropped (list in labels.py).
- MASSIVE dev partition: validation. MASSIVE test partition: opened once, by final_eval.py.
- Tamil and Spanish option texts and questions were written by a language model for this project.
  No native speaker has checked them.
- Latin-letter Tamil is made from MASSIVE Tamil by swapping each word for an attested spelling in
  Aksharantar, or a simple rule when the word is not listed. It is DERIVED text, not messages people typed.

## Tests (options shuffled, seed fixed, one question per message unless noted)

| Id | Messages | Options |
|---|---|---|
| T1 | MASSIVE test, seen intents | gold + 7 other seen intents, text in the message language |
| T2 | MASSIVE test, held-out intents | gold + 7 other held-out intents, message language |
| T2x | same messages as T2 | gold + 7 seen intents (checks pull towards trained options) |
| T3 | T1 and T2 messages | question and options in a different language, all 6 language pairs |
| T4 | Latin-letter Tamil version of T1 and T2 | options in English, and in Tamil |
| T5 | None-of-these: T1 and T2 messages, 7 options + "none of these" | right answer present in half, absent in half |
| T6 | MASSIVE test, seen intents | all 18 domains |
| T7 | Other sources, none trained on | MInDS-14 en-US, es-ES (14 bank intents); SIB-200 test en, ta, es (7 topics); IndicSentiment ta and its English originals (product category) |
| T8 | Probability quality on T1, T2, T5, T7 | ECE (15 equal-width bins), Brier, accuracy when p >= 0.8 and the share of messages kept |

Reported per language. Intervals: paired bootstrap over messages, 2000 resamples, 95%.

## Baselines

1. sparrow-nano-general-v1.1 and sparrow-micro-general-v1.1, as released (English models).
2. Majority class (most common training intent among those offered; for unseen options, the most common test answer, which favours the baseline).
3. TF-IDF character n-grams (2-5, word-bounded) + logistic regression on the same MASSIVE train messages, all three
   languages together; its class scores are limited to the offered options. It cannot answer T2, T2x, T3-unseen or T7.
4. Unpruned potion-multilingual-128M: cosine between message and option, nearest wins.

## Recipe choices, on validation only

Embedding width, vocabulary size, share of each training source, epochs, token dropout. Score = mean
over the three languages of (T1 + T2 + T5) built from the MASSIVE dev partition with the 6 validation held-out intents
(T2 there uses the 6 options). Then three seeds of the final recipe. The seed to ship is the one with the best
validation score, not the best test score. Temperature is fitted on validation rows, half seen and half held-out intents.

## Pass bar (test, mean of three seeds)

| # | Bar |
|---|---|
| P1 | T1: at least 0.85 in English and Spanish, 0.80 in Tamil |
| P2 | T1: no more than 3 points behind TF-IDF + logistic regression in any language |
| P3 | T2: above the unpruned nearest-option baseline in every language, shipped seed's 95% interval above zero |
| P4 | T2: above nano-general and micro-general in every language |
| P5 | T5: balanced accuracy at least 0.75 in every language (absent: "none" chosen; present: right option chosen) |
| P6 | ECE at most 0.05 on T1 and at most 0.10 on T2 in every language |
| P7 | T7: not below the unpruned nearest-option baseline by more than 2 points on any set |
| P8 | File under 10 MB; numpy export vs PyTorch and C vs numpy: same answer on at least 99.5% of cases |

A missed bar is reported as missed. The bar is not changed after the test is opened.
