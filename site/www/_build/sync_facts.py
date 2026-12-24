#!/usr/bin/env python3
"""Copy the approved facts from a list of measured results into site/facts.json.

    python3 site/www/_build/sync_facts.py FACTS.json

Only approved facts are copied, so a page that uses any other one stops the build. Comparisons with other servers are
left out until they are repeated on current versions. Site settings above "facts" are kept.
"""
import json
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[2]
src = json.loads(Path(sys.argv[1]).expanduser().read_text())
site = json.loads((SITE / "facts.json").read_text())
PUBLIC = re.compile(r"^~/[^/]+/(?=(?:bench|examples)/)")      # a source inside a clone of this repository
# What this repository says instead of the source list, because it can be checked here.
CHANGES = {
    "docs.squad.f1.small": {"wording": "On 200 SQuAD 2.0 questions, the small E2B model on our server scores F1 70.6 at 74 ms p50 per question. The larger 26B-A4B scores 86.4."},
    "loss.kit.longdoc": {"wording": "One long contract took 2.28 s on our server.", "value": 2.28},
    "loss.edge.tfidf.massive": {"files": ["bench/results/massive-domain-validation-vs-tfidf.json"]},
    "edge.pkg.size": {"wording": "A 3.4 MB download with two models inside. numpy is the only dependency.", "value": 3.4},
    "edge.pkg.vs_numpy": {"value": "3.4 vs 5.0 or more"},
    "edge.pkg.version": {"wording": "Version 0.5.0 is on PyPI: pip install sparrow-decider", "value": "0.5.0"},     # the release this site goes out with
}
# The three routing facts wait for a disclosure to the service they compare with, so no page may print them.
SKIP = {"docs.same.answers", "route.bedrock.tie", "route.auroc", "route.latency.hosted"}

facts = {}
for f in src["facts"]:
    if f["status"] != "APPROVED" or f["id"] in SKIP:
        continue
    facts[f["id"]] = {"wording": f["wording"], "value": f["value"], "unit": f["unit"], "label": f["label"], "n": f["n"], "date": f["date"],
                      "files": [PUBLIC.sub("", s) for s in f["source"] if PUBLIC.match(s)]}
for i, c in CHANGES.items():
    facts[i] |= c
for r in src["speed_ratios"]:
    if "HOLD" in str(r["limits"]) or r["id"].startswith("ratio.python."):
        continue
    facts[r["id"]] = {"wording": r["wording"], "label": "DERIVED", "date": None, "n": None, "files": []}
site["facts_updated"] = src["updated"]
site["facts"] = facts
(SITE / "facts.json").write_text(json.dumps(site, indent=1) + "\n")
print(len(facts), "approved facts copied")
