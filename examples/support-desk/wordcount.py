"""A word-count classifier in plain numpy: the baseline the desk compares itself with.

It is here so that `python desk.py compare labelled.csv` works with nothing more to install. The code is in the
package (`sparrow_decider._wordcount`), where `sparrow-decider eval` and `sparrow-decider tune` use it too. The
recipe is the usual one for text: count words and word pairs (or groups of 2 to 5 letters), weight them by how
rare they are (TF-IDF), and fit a logistic regression. When scikit-learn is installed the desk uses that instead,
because the published results in evaluation/RESULTS.md were made with it; the two give close, not identical, scores.

    from wordcount import WordCounts
    model = WordCounts().fit(["where is my parcel", "refund me"], [0, 1], teams=2)
    model.predict_proba(["my parcel is late"])        # one row per message, one column per team
"""
from sparrow_decider._wordcount import STEPS, STRENGTH, WordCounts, letter_features, word_features  # noqa: F401
