"""Score the old and the new ready-made model against the lines T1 to T7 in PLAN.md. Meant to be run once.

  python score_ready.py --data ROUTING_DIR --new-set blind-messages.csv --sha256 HASH --old OLD.sparrow --out ready-results.json
"""
import argparse
import hashlib
import json
import os

import evaluate
from build_ready import by_topic, read
from evaluate import desk

HERE = os.path.dirname(os.path.abspath(__file__))
BILLING = ("double_charge", "wrong_amount", "invoice_or_receipt", "paid_but_no_order", "money_back_no_return")
REPORTED = ("I was charged twice for order 1182, I want my money back", "I was charged twice for my order", "I want my money back",
            "There is a double charge on my credit card")


def measure(router, new, test):
    topics, s = by_topic(router, new, router.cutoff)
    team, none = [r for r in new if r["team"] != desk.NO_TEAM], [r for r in new if r["team"] == desk.NO_TEAM]
    sent_team, sent_none = by_topic(router, team, router.cutoff)[0]["ALL"], by_topic(router, none, router.cutoff)[0]["ALL"]
    bill = [sum(topics[t][i] for t in BILLING) for i in range(3)]
    reported = [(m, d["team"], d["probability"], not d["person"]) for m in REPORTED for d in [router.decide(m)]]
    old_set = desk.summary(router.probs([r["message"] for r in test]), router.numbers([r["team"] for r in test]), router.cutoff)
    lines = {"T1": s["wrong_alone"] is not None and s["wrong_alone"] <= 0.10, "T2": sent_none[1] <= 0.10 * len(none), "T3": bill[2] <= 0.05 * bill[0],
             "T4": all(v[2] <= 0.20 * v[0] for k, v in topics.items() if v[0] >= 5 and k != "ALL"), "T5": sent_team[1] >= 0.30 * len(team),
             "T6": old_set["right"] >= 0.858 and old_set["wrong_alone"] <= 0.10, "T7": not any(x[3] and x[1] != "Billing disputes" for x in reported)}
    return {"model": router.model.name, "cutoff": router.cutoff, "new_set": s, "with_team": sent_team, "no_team": sent_none, "billing": bill,
            "topics_messages_sent_wrong": topics, "abcd_test": old_set, "reported": reported, "lines": lines, "pass": all(lines.values())}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--data", "--new-set", "--sha256", "--old", "--out"):
        ap.add_argument(name, required=True)
    a = ap.parse_args()
    with open(a.new_set, "rb") as f:
        if hashlib.sha256(f.read()).hexdigest() != a.sha256:
            raise SystemExit("the new set is not the file that was handed over")
    new, test = read(a.new_set), evaluate.load(a.data, "test")
    before = desk.Router(evaluate.SETTINGS, model=a.old)
    before.cutoff = 0.8
    after = desk.Router(desk.load_settings(os.path.join(os.path.dirname(HERE), "desk.json")))
    if not after.ready:
        raise SystemExit("desk.json does not use the ready-made model")
    out = {"new_set_sha256": a.sha256, "before": measure(before, new, test), "after": measure(after, new, test)}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    for k in ("before", "after"):
        r = out[k]
        print(k, {x: r[x] for x in ("cutoff", "new_set", "with_team", "no_team", "billing", "abcd_test", "lines", "pass")})
        print("  ", *r["reported"], sep="\n   ")
    for t in out["after"]["topics_messages_sent_wrong"]:
        print(f"{t:36}", out["before"]["topics_messages_sent_wrong"][t], out["after"]["topics_messages_sent_wrong"][t])


if __name__ == "__main__":
    main()
