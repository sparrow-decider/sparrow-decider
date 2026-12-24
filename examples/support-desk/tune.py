"""Tune a sparrow nano or micro model on your own labelled messages. numpy only, runs on a CPU.

The code is in the package (`sparrow_decider.tuning`), where `sparrow-decider tune FILE.csv --out NAME` uses it
without this folder. The desk calls the same functions through this file.

The result is an ordinary .sparrow file. It is tuned for one question with one list of answers, so ask it
only that question; use the untuned model for everything else.
"""
from sparrow_decider.tuning import (BATCH, DROP_WORDS, EPOCHS, FOLDS, LR_HEAD, LR_WORDS, Trainer,  # noqa: F401
                                    best_temperature, folds, save, softmax, targets, tune)
