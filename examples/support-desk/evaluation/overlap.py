"""Does any evaluation message appear in a training corpus? Exact messages and shared runs of 8 words.

  python overlap.py ROUTING_DIR CORPUS_DIR
"""
import glob
import json
import os
import re
import sys

N = 8


def words(text):
    return re.findall(r"[a-z0-9']+", text.lower())


def grams(w):
    return {" ".join(w[i:i + N]) for i in range(len(w) - N + 1)}


def main(routing, corpus):
    exact, owner = {}, {}
    for split in ("train", "dev", "test"):
        with open(os.path.join(routing, split + ".jsonl"), encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                w = words(r["message"])
                exact[" ".join(w)] = split
                for g in grams(w):
                    owner.setdefault(g, set()).add((split, r["id"]))
    out = {"files": 0, "corpus_rows": 0, "exact": 0, "rows_sharing_8_words": {"train": set(), "dev": set(), "test": set()}, "phrases": {}}
    for path in sorted(glob.glob(os.path.join(corpus, "*.jsonl"))):
        out["files"] += 1
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if "state" not in r:
                    continue
                out["corpus_rows"] += 1
                s = r["state"] if isinstance(r["state"], str) else json.dumps(r["state"])
                w = words(s)
                out["exact"] += " ".join(w) in exact
                for i in range(len(w) - N + 1):
                    g = " ".join(w[i:i + N])
                    if g in owner:
                        out["phrases"][g] = r.get("task")
                        for split, i_ in owner[g]:
                            out["rows_sharing_8_words"][split].add(i_)
    out["rows_sharing_8_words"] = {k: len(v) for k, v in out["rows_sharing_8_words"].items()}
    out["distinct_phrases"] = len(out["phrases"])
    out["phrases"] = dict(list(out["phrases"].items())[:20])
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
