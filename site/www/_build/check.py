#!/usr/bin/env python3
"""Check the built site: links, anchors, old addresses, wording rules and page weight.

    python3 site/www/_build/check.py              # local checks only
    python3 site/www/_build/check.py --external   # also ask each outside link for its status
"""
import re
import subprocess
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

from lib import FACTS, WWW

bad = []
IDS, LINKS, TEXT = {}, {}, {}


class R(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.links, self.text, self.skip, self.h1 = [], [], [], 0, 0

    def handle_starttag(self, t, a):
        a = dict(a)
        self.h1 += t == "h1"
        if "id" in a:
            self.ids.append(a["id"])
        for k in ("href", "src"):
            if a.get(k):
                self.links.append(a[k])
        if t == "img" and "alt" not in a:
            self.links.append("MISSING-ALT")
        self.skip += t in ("script", "style")
        if a.get("content"):
            self.text.append(a["content"])

    def handle_endtag(self, t):
        self.skip -= t in ("script", "style")

    def handle_data(self, d):
        if not self.skip:
            self.text.append(d)


def url_of(f):
    p = str(f.relative_to(WWW))
    return "/" + (p[:-10] if p.endswith("index.html") else p)


files = [f for f in WWW.rglob("*.html") if "_build" not in f.parts and "_shots" not in f.parts]
for f in files:
    r = R()
    r.feed(f.read_text())
    u = url_of(f)
    IDS[u], LINKS[u], TEXT[u] = r.ids, r.links, " ".join(" ".join(r.text).split())
    if len(r.ids) != len(set(r.ids)):
        bad.append((u, "same id twice", [i for i in r.ids if r.ids.count(i) > 1]))
    if 'http-equiv="refresh"' not in f.read_text() and r.h1 != 1:
        bad.append((u, "h1 count", r.h1))

outside = set()
for u, ls in LINKS.items():
    for l in ls:
        if l.startswith("https://sparrowdecider.com"):
            l = l[26:] or "/"
        if l.startswith(("http:", "https:")):
            outside.add(l.split("#")[0])
        elif l.startswith("mailto:"):
            if not l.startswith("mailto:vivek@sparrowdecider.com"):
                bad.append((u, "mail address", l))
        else:
            path, _, h = l.partition("#")
            path = path.split("?")[0] or u
            if path not in IDS and not (WWW / path.lstrip("/")).is_file():
                bad.append((u, "dead link", l))
            elif h and path in IDS and h not in IDS[path]:
                bad.append((u, "dead anchor", l))

# Addresses and section links that were public in version 0.2.0
MOVED = {"/architecture/": "/how-it-works/"}
for p in ("index.html", "models/index.html", "architecture/index.html", "benchmarks/index.html", "contact/index.html"):
    r = subprocess.run(["git", "show", f"origin/main:site/www/{p}"], cwd=WWW, capture_output=True, text=True)
    u = "/" + p[:-10]
    if u not in IDS:
        bad.append((u, "old address is gone", ""))
    want = set(re.findall(r'<section[^>]* id="([^"]+)"', r.stdout)) - {"top"}
    lost = want - set(IDS[MOVED.get(u, u)])
    if lost:
        bad.append((u, "old section links are gone", sorted(lost)))

# Wording. "calibrated", "fastest" and similar may appear only where the text says we do not claim them.
NEVER = ["revolutionary", "production-ready", "enterprise-grade", "blazing", "state of the art", "self-healing", "hallucinat", "ROI", "payback",
         "seamless", "Omni", "[edge.", "[kit.", "[loss.",
         "the kit", "The kit", "kit's", "Sparrow Edge", "Sparrow Cloud", "For your cloud"]
# On pages only: retired product words, and a comparison that waits for a disclosure. The price list of the calculator may name these services.
PAGE_NEVER = ["platform", "Bedrock", "Haiku", "Preview", "Edge"]
if "--never" in sys.argv:       # a file with more words, one per line
    NEVER += Path(sys.argv[sys.argv.index("--never") + 1]).expanduser().read_text().split("\n")[:-1]
CAREFUL = {"fastest": ("not claim", "do not call", "Is it the fastest"), "calibrated": ("do not", "Uncalibrated", "uncalibrated", "claim this"), "best": ("best guess", "best,", "[best", "`best`", "best done", ".best", "best_guess", " best ", '"best"')}
for u, t in TEXT.items():
    src = (WWW / u.lstrip("/") / "index.html" if u.endswith("/") else WWW / u.lstrip("/")).read_text()
    if not src.isascii():
        bad.append((u, "not ASCII", sorted({c for c in src if ord(c) > 127})))
    for w in NEVER + PAGE_NEVER:
        if re.search(rf"(?<![\w.]){re.escape(w)}", t):
            bad.append((u, "banned words", w))
    for w, ok in CAREFUL.items():
        for m in re.finditer(rf"\b{w}\b", t):
            around = t[max(0, m.start() - 70):m.end() + 40]
            if not any(o in around for o in ok):
                bad.append((u, f"check '{w}'", around))

# The same banned list for every other text file that is uploaded, not only the pages.
import json  # noqa: E402

for f in sorted(WWW.rglob("*")):
    if f.suffix not in (".json", ".txt", ".js", ".css", ".xml", ".svg", ".md") or {"_build", "_shots"} & set(f.parts):
        continue
    t = f.read_text()
    for w in NEVER:
        if re.search(rf"(?<![\w.]){re.escape(w)}", t):
            bad.append((f.relative_to(WWW), "banned words", w))
for i, f in json.loads((WWW / "assets/facts.json").read_text())["facts"].items():
    if i.startswith("ratio.python.") or not f.get("page"):
        bad.append(("assets/facts.json", "not for publication", i))
    first = f["wording"].split(". ")[0].rstrip(".")
    if first.split(" ", 2)[-1] not in TEXT[f["page"].split("#")[0]]:
        bad.append(("assets/facts.json", "not printed on its page", i))

for f in WWW.glob("assets/**/*.css"):
    if f.read_text().count("{") != f.read_text().count("}"):
        bad.append((f.relative_to(WWW), "unclosed CSS block", ""))

if "--external" in sys.argv:
    for l in sorted(outside):
        try:
            q = urllib.request.Request(l, headers={"User-Agent": "Mozilla/5.0 link-check"})
            code = urllib.request.urlopen(q, timeout=20).status
        except Exception as e:
            code = getattr(e, "code", e)
        if code != 200:
            bad.append((l, "outside link", code))
    print(len(outside), "outside links checked")

home = sum((WWW / p.split("?")[0].lstrip("/")).stat().st_size for p in set(LINKS["/"]) if p.startswith("/assets/") and "wordmark-on-light" not in p) + (WWW / "index.html").stat().st_size
home += sum((WWW / "assets" / p).stat().st_size for p in ("fonts/JetBrainsMono.woff2", "img/speckle.svg", "demo/demo.js", "demo/sparrow.js", "demo/ui.js"))
print(f"{len(files)} pages, {sum(len(x) for x in LINKS.values())} links, {len(FACTS)} facts. Home page before the demo model: {home / 1000:.0f} KB uncompressed")
if home > 400_000:
    bad.append(("/", "too heavy", home))
for f in WWW.rglob("*"):
    if f.name == "calc-kit.json":
        bad.append((f, "not for deployment", ""))
for b in bad:
    print("PROBLEM", *b)
sys.exit(bool(bad))
