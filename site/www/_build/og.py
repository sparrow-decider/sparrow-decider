#!/usr/bin/env python3
"""Draw every share picture of this site. Needs playwright.

    python3.10 og.py LAUNCH_DIR [--final]     # LAUNCH_DIR holds the brand and cards folders
    python3.10 og.py LAUNCH_DIR --final --only og-server    # one picture

--final leaves out the DRAFT stamp. The wording of og, og-limits and og-use-cases comes from the launch cards.
"""
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from lib import CONF, FACTS, WWW

sys.dont_write_bytecode = True
LAUNCH = Path(sys.argv[1]).expanduser().resolve()
sys.path.insert(0, str(LAUNCH / "cards"))
import make_cards as mc  # noqa: E402

assert "refunds with probability 0.98" in FACTS["edge.demo.refund"]["wording"]
CARDS = {
    "og-docs": {"kind": "code", "theme": "dark", "tag": "Open source", "title": "One install, then a few lines.",
                "code": ["$ pip install sparrow-decider", "", "from sparrow_decider import choose", "",
                         'tools = {"flights": "search and book flights", "refunds": "refund a payment",',
                         '         "weather": "forecasts for a city", "calendar": "create or move meetings"}',
                         'message = "I was charged twice for order 1182, I want my money back"',
                         'r = choose(message, "Which tool fits this request?", tools)',
                         'print(r.or_else("ask a person"), round(r.probability, 2))', "", "refunds 0.98"],
                "caption": f"Version {CONF['released_version']}"},
    "og-server": {"kind": "split", "theme": "dark", "tag": "The server, in development", "title": "A faster server for open decision models",
                  "left": ["Measured", ["Against one other server", "On one kind of GPU", "With the cases it loses"]],
                  "right": ["Missing", ["You cannot install it yet", "No licence and no price", "No container image"]]},
}
CPU = FACTS["edge.cpu.nano_general"]
assert "0.67 ms" in CPU["wording"]
ms_ = {n: FACTS[f"edge.cpu.{n}_general"]["value"] for n in ("nano", "micro", "tiny", "small")}
launch = {c["id"]: c for c in mc.CARDS}
CARDS |= {
    "og": {**launch["answer"], "title": "Small models for the small decisions in your software"},
    "og-limits": launch["limits"],
    "og-use-cases": {**launch["beside-llm"], "left": ["Sparrow", ["Which team gets this ticket?", "Which tool fits this request?", "Which category is this form?"]]},
    "og-models": {"kind": "sizes", "theme": "light", "tag": "The models", "title": "Pick the smallest that does your job",
                  "cells": [(n, n, f"{size}. {ms_[n]} ms") for n, size in (("nano", "2.2 MB"), ("micro", "7.6 MB"), ("tiny", "17.9 MB"), ("small", "47 MB"))],
                  "caption": "Median, one question, 11-word message, one core of an Intel Xeon 8488C, one run"},
    "og-benchmarks": {"kind": "number", "theme": "dark", "tag": "On a server CPU", "value": f"{CPU['value']} ms", "title": "Median time for one question with four answers",
                      "condition": "sparrow-nano-general, one core of an Intel Xeon 8488C, an 11-word message, one run. 95th percentile 0.67 ms.",
                      "limit": "It gets 122 of 231 public JevBench tasks right. The public 2B model gets 180. Local proxy scoring.",
                      "caption": "The 2B model is the open source Strands Decider 2B v1"},
}
with sync_playwright() as p, tempfile.TemporaryDirectory() as t:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 1200, "height": 630})
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    for name, card in CARDS.items():
        if only and name != only:
            continue
        html = mc.ms.frame(card, 1200, 630, mc.inner(card, 1200, 630), "--final" not in sys.argv).replace("</head>", "").replace("<body>", mc.EXTRA + "<style>.card .fam.six{grid-template-columns:repeat(4,1fr)}</style><body>", 1)
        f = Path(t) / f"{name}.html"
        f.write_text(mc.absolute(html))
        page.goto(f.as_uri())
        page.evaluate("document.fonts.ready.then(() => 1)")
        bad = page.evaluate(mc.CHECK)
        if bad:
            print("CHECK", name, bad)
        page.screenshot(path=str(WWW / "assets/img" / f"{name}.png"))
    b.close()
