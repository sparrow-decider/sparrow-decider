"""A word-count classifier in plain numpy: the baseline that `sparrow-decider eval` and `sparrow-decider tune`
set beside the model, so that the comparison needs nothing more to install.

The recipe is the usual one for text: count words and word pairs (or groups of 2 to 5 letters), weight them by
how rare they are (TF-IDF), and fit a logistic regression. It gives close, not identical, scores to scikit-learn's
TfidfVectorizer and LogisticRegression(C=100). This module is private: its names may change in any release.

    model = WordCounts().fit(["where is my parcel", "refund me"], [0, 1], teams=2)
    model.predict_proba(["my parcel is late"])        # one row per message, one column per team
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Sequence

import numpy as np

_WORD = re.compile(r"\b\w\w+\b")
STEPS, STRENGTH = 300, 100.0       # gradient steps; the C of scikit-learn's LogisticRegression (larger = looser fit penalty)


def word_features(text: str) -> list[str]:
    """Words of two or more letters, and each pair of neighbours."""
    words = _WORD.findall(text.lower())
    return words + [f"{a} {b}" for a, b in zip(words, words[1:])]


def letter_features(text: str) -> list[str]:
    """Groups of 2 to 5 letters inside each word, with a space at each end of the word."""
    out = []
    for word in text.lower().split():
        word = f" {word} "
        for n in range(2, 6):
            if n >= len(word):                  # a short word counts once, whole
                out.append(word)
                break
            out.extend(word[i:i + n] for i in range(len(word) - n + 1))
    return out


class WordCounts:
    """TF-IDF and multinomial logistic regression. `letters=True` counts letter groups instead of words."""

    def __init__(self, letters: bool = False, steps: int = STEPS, strength: float = STRENGTH):
        self.features = letter_features if letters else word_features
        self.steps, self.strength = steps, strength

    # ---- text to numbers: one sparse row per message -----------------------------------------------------
    def _rows(self, messages: Sequence[str]):
        """-> (message number, feature number, weight) for every feature of every message, rows of unit length."""
        row, col, val = [], [], []
        for i, text in enumerate(messages):
            counts = Counter(f for f in self.features(text) if f in self.vocab)
            if not counts:
                continue
            c = np.fromiter((self.vocab[f] for f in counts), np.int64, len(counts))
            v = (1.0 + np.log(np.fromiter(counts.values(), np.float64, len(counts)))) * self.idf[c]
            v /= np.linalg.norm(v)
            row.append(np.full(len(c), i, np.int64))
            col.append(c)
            val.append(v)
        if not row:
            return np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0)
        return np.concatenate(row), np.concatenate(col), np.concatenate(val)

    def _scores(self, row, col, val, n):
        z = np.empty((n, self.teams))
        for t in range(self.teams):
            z[:, t] = np.bincount(row, val * self.w[col, t], n) + self.b[t]
        return z

    # ---- fit and predict -------------------------------------------------------------------------------------
    def fit(self, messages: Sequence[str], labels: Sequence[int], teams: int | None = None) -> "WordCounts":
        """labels: a team number for each message, from 0. teams: how many teams there are (default: the highest label + 1)."""
        y = np.asarray(labels, np.int64)
        if len(y) != len(messages) or not len(y) or y.min() < 0:
            raise ValueError("fit needs one team number, 0 or more, for each message")
        self.teams = int(teams or y.max() + 1)
        n = len(messages)
        seen = Counter(f for text in messages for f in set(self.features(text)))
        self.vocab = {f: i for i, f in enumerate(sorted(seen))}
        self.idf = np.array([math.log((1 + n) / (1 + seen[f])) + 1.0 for f in self.vocab])
        row, col, val = self._rows(messages)
        size = len(self.vocab)
        self.w, self.b = np.zeros((size, self.teams)), np.zeros(self.teams)
        target = np.zeros((n, self.teams))
        target[np.arange(n), y] = 1.0
        penalty = 1.0 / (self.strength * n)
        step = 1.0 / (1.0 + penalty)       # rows have length 1 and the constant adds 1: the loss bends by at most 0.5 * 2
        w_ahead, b_ahead, w_old, b_old, momentum = self.w, self.b, self.w, self.b, 1.0
        for _ in range(self.steps):        # gradient descent with Nesterov momentum: each step starts from a look-ahead point
            self.w, self.b = w_ahead, b_ahead
            z = self._scores(row, col, val, n)
            z -= z.max(1, keepdims=True)
            p = np.exp(z)
            p /= p.sum(1, keepdims=True)
            g = (p - target) / n
            gw = np.stack([np.bincount(col, val * g[row, t], size) for t in range(self.teams)], 1) + penalty * w_ahead
            w_new, b_new = w_ahead - step * gw, b_ahead - step * g.sum(0)
            nxt = (1.0 + math.sqrt(1.0 + 4.0 * momentum * momentum)) / 2.0
            w_ahead = w_new + (momentum - 1.0) / nxt * (w_new - w_old)
            b_ahead = b_new + (momentum - 1.0) / nxt * (b_new - b_old)
            w_old, b_old, momentum = w_new, b_new, nxt
        self.w, self.b = w_old, b_old
        return self

    def predict_proba(self, messages: Sequence[str]) -> np.ndarray:
        z = self._scores(*self._rows(messages), len(messages))
        z -= z.max(1, keepdims=True)
        p = np.exp(z)
        return p / p.sum(1, keepdims=True)

    def predict(self, messages: Sequence[str]) -> np.ndarray:
        return self.predict_proba(messages).argmax(1)
