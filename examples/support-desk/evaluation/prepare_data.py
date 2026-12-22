"""Build the support routing data from ABCD v1.1 (ASAPP Research, MIT licence).

  python prepare_data.py --out ../../../work/support-desk/routing      # downloads 37 MB once

One row per conversation: the customer's opening words and the reason the caller was given. No agent
text is used. Rows are written locally and are not part of this repository.
"""
import argparse
import csv
import gzip
import hashlib
import json
import os
import random
import re
import urllib.request

COMMIT = "6b8700ce67c6b37b062dd7a60abc76d7ef832a97"
URL = f"https://raw.githubusercontent.com/asappresearch/abcd/{COMMIT}/data/abcd_v1.1.json.gz"
SHA256 = "2bdf53ac359543dcdc38d55bc6513e78df120363f8f44870716e909f4606de15"
TEAM = {"shipping_issue": "Shipping", "order_issue": "Orders", "product_defect": "Returns",
        "purchase_dispute": "Billing disputes", "subscription_inquiry": "Subscriptions", "account_access": "Sign-in",
        "manage_account": "Account details", "troubleshoot_site": "Website problems",
        "single_item_query": "Product questions", "storewide_query": "Store questions"}
MIN_WORDS = 8


def opening(turns):
    """The customer's words up to the first agent or system turn after at least MIN_WORDS of them."""
    said = []
    for who, text in turns:
        if who == "customer":
            said.append(text.strip())
        elif sum(len(s.split()) for s in said) >= MIN_WORDS:
            break
    text = " ".join(said)
    return text if len(text.split()) >= MIN_WORDS else None


def norm(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--source", help="an abcd_v1.1.json.gz you already have")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    src = a.source or os.path.join(a.out, "abcd_v1.1.json.gz")
    if not os.path.exists(src):
        urllib.request.urlretrieve(URL, src)
    with open(src, "rb") as f:
        raw = f.read()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise SystemExit(f"{src} is not the expected file. Delete it and run again.")
    data = json.loads(gzip.decompress(raw))
    seen, out = set(), {}
    for split in ("test", "dev", "train"):          # a text in test is never kept in dev or train
        rows, short, dup = [], 0, 0
        for c in data[split]:
            text = opening(c["original"])
            if text is None:
                short += 1
                continue
            if norm(text) in seen:
                dup += 1
                continue
            seen.add(norm(text))
            rows.append({"id": c["convo_id"], "message": text, "team": TEAM[c["scenario"]["flow"]],
                         "reason": c["scenario"]["subflow"]})
        path = os.path.join(a.out, split + ".jsonl")
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        with open(path, "rb") as f:
            out[split] = {"rows": len(rows), "too_short": short, "repeated": dup, "sha256": hashlib.sha256(f.read()).hexdigest()}
    for name, split, n in (("tune-me.csv", "train", 200), ("check-me.csv", "dev", 200)):      # to try the commands in the guide
        with open(os.path.join(a.out, split + ".jsonl"), encoding="utf-8") as f, open(os.path.join(a.out, name), "w", newline="", encoding="utf-8") as g:
            w = csv.writer(g)
            w.writerow(["message", "team"])
            w.writerows([r["message"], r["team"]] for r in random.Random(1).sample([json.loads(x) for x in f], n))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
