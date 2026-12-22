"""Does sparrow.js give the same answers as the Python package?

    pip install sparrow-decider
    python _build/parity.py [--bench DIR]     # both models; needs node; DIR is bench/ of the public repo

Compares token ids and probabilities over: the MASSIVE and RobotBench test questions, hand-written edge
cases, and random text from many scripts (fixed seed). Exits 1 on a different top answer, a token
difference, or a probability that is off by more than 0.0001.
"""
import argparse
import json
import random
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

import numpy as np
import sparrow_decider
from sparrow_decider import Decider

HERE = Path(__file__).resolve().parent
TOOLS = [["flights", "search and book flights"], ["refunds", "refund a payment"],
         ["weather", "forecasts for a city"], ["calendar", "create or move meetings"]]
YES_NO = [["false", "the statement does not hold for this state"], ["true", "the statement holds for this state"]]
LEVELS = [["0", "can wait"], ["1", "this week"], ["2", "today"], ["3", "right now"]]
EDGE = [
    "", " ", "\n\t\r", "a", "?", "...", "[UNK] [PAD] ##ing", "\u0000\u0007\u200b\ufeff", "\ufffd bad \ufffd",
    "I was charged twice for order 1182, I want my money back", "Will it rain in Chennai tomorrow?",
    "I need to get to Delhi on Monday morning", "Thanks, that is all for today", "CAFE\u0301 caf\u00e9 CAF\u00c9",
    "na\u00efve r\u00e9sum\u00e9 co\u00f6perate \u00c5ngstr\u00f6m", "\u0130stanbul I\u0307 \u0131", "\u039f\u0394\u039f\u03a3 \u039f\u0394\u03a5\u03a3\u03a3\u0395\u03a5\u03a3 \u03a3",
    "Stra\u00dfe STRASSE \u1e9e", "\ufb01ne \ufb02ow \u2460 \u00bd \u2167", "\u6211\u8981\u9000\u6b3e", "\u8fd4\u91d1\u3057\u3066\u304f\u3060\u3055\u3044 \u30ac \u30ab\u3099",
    "\ud658\ubd88 \ubd80\ud0c1\ud569\ub2c8\ub2e4", "\u0b8e\u0ba9\u0bcd \u0baa\u0ba3\u0ba4\u0bcd\u0ba4\u0bc8 \u0ba4\u0bbf\u0bb0\u0bc1\u0baa\u0bcd\u0baa\u0bbf\u0ba4\u0bcd \u0ba4\u0bbe\u0bb0\u0bc1\u0b99\u0bcd\u0b95\u0bb3\u0bcd", "\u092e\u0941\u091d\u0947 \u092a\u0948\u0938\u0947 \u0935\u093e\u092a\u0938 \u091a\u093e\u0939\u093f\u090f",
    "\u0623\u0631\u064a\u062f \u0627\u0633\u062a\u0631\u062f\u0627\u062f \u0627\u0644\u0645\u0627\u0644", "\u05d0\u05e0\u05d9 \u05e8\u05d5\u05e6\u05d4 \u05d4\u05d7\u05d6\u05e8", "\u0412\u0435\u0440\u043d\u0438\u0442\u0435 \u0434\u0435\u043d\u044c\u0433\u0438, \u0401\u043b\u043a\u0430 \u0419\u043e\u0434",
    "refund \U0001f4b8\U0001f621 now \U0001f469\u200d\U0001f4bb\ufe0f", "\U00020000\U0002f800 \u3400 \uf900", "a\u2028b\u2029c\u0085d\u000be\u001ff",
    "a\u00a0b\u3000c\u1680d\u2009e", "\u201cquoted\u201d \u2018it\u2019s\u2019 \u2014 \u2026 \u00bfqu\u00e9? \u00a1no! \u300c\u8fd4\u300d", "$1,182.50 (EUR 3.000,00) #42 50% -7 +3 1e-9 0x1F",
    "2026-12-22T23:59:59Z", "192.168.0.1:8080/v1/systemone?x=1&y=2", "https://example.com/a_b-c~d", "battery: 6%\nfront_obstacle_m: 7.0\npath: clear",
    "9" * 100, "9" * 101, "x" * 100, "x" * 101, "\u00e9" * 100, "e\u0301" * 101, "\U0001d54f" * 60, "supercalifragilisticexpialidocious antidisestablishmentarianism",
    "refund " * 511, "refund " * 512, "refund " * 513, "unbelievability " * 400, "\u8fd4" * 700, "." * 600, "<script>alert(1)</script> & &amp;", "\\n \\u0041 'q' \"dq\" `bt` {x} $HOME",
]
RANGES = [(0x20, 0x7e), (0x20, 0x7e), (0x20, 0x7e), (0xa0, 0x24f), (0x300, 0x36f), (0x370, 0x3ff), (0x400, 0x4ff), (0x590, 0x6ff), (0x900, 0xdff),
          (0xe00, 0xeff), (0x1e00, 0x1fff), (0x2000, 0x206f), (0x20a0, 0x214f), (0x2190, 0x22ff), (0x3000, 0x30ff), (0x4e00, 0x9fff), (0xac00, 0xd7a3), (0xf900, 0xfb06), (0xff00, 0xffef),
          (0x1d400, 0x1d7ff), (0x1f300, 0x1f6ff), (0, 0x1f)]


def cases(bench):
    out = []
    add = lambda src, s, k, q, o: out.append({"src": src, "state": s, "kind": k, "q": q, "opts": o})  # noqa: E731
    for t in EDGE:
        add("edge", t, "choice", "Which tool fits this request?", TOOLS)
        add("edge", t, "noul", "Is the user upset?", YES_NO)
        add("edge", t, "score", "How soon does this need an answer?", LEVELS)
    for t in EDGE[1:]:
        if t.strip():
            add("edge-question", "I want my money back", "choice", t, [[t[:60] + " A", t], ["other", ""]])
    r = random.Random(1182)
    words = "refund order flight 1182 3.5% battery cancel Tokyo urgent \u00fcber na\u00efve \u20ac20 please don't e-mail 07:45 \u6771\u4eac".split()
    for i in range(300):
        if i % 2:
            text = " ".join(r.choice(words) for _ in range(r.randint(1, 40)))
        else:
            text = "".join(chr(r.randint(*r.choice(RANGES))) for _ in range(r.randint(1, 120)))
        k = ("choice", "noul", "score")[i % 3]
        add("random", text, k, "Which tool fits this request?" if i % 5 else text[:50] + "?", {"choice": TOOLS, "noul": YES_NO, "score": LEVELS}[k])
    names = "battery front_obstacle_m zone_a.dirt temp-c wheel speed goal".split()
    moves = [["go", "keep driving toward the goal"], ["stop", "halt immediately"], ["dock", "go back to the charging dock"], ["zone_a", "clean zone_a"]]
    for i in range(300):
        parts = [f"{r.choice(['', 'zone_a: ', 'arm '])}{r.choice(names)}{r.choice([':', ': ', ' = ', '='])}{r.choice([0, 6, -3, 0.2, 0.05, 7.0, 34, 1000, 99.5])}{r.choice(['', '%', ' %', ' m'])}" for _ in range(r.randint(1, 20))]
        add("readings", r.choice(["\n", ", ", "\r\n"]).join(parts), "choice", "What should the robot do next?", moves[:r.randint(2, 4)])
    for f in ("massive/massive_domain.jsonl", "massive/massive_intent.jsonl", "robot/robotbench_v0.jsonl"):
        p = Path(bench).expanduser() / f
        for line in p.read_text().splitlines() if p.exists() else ():
            row = json.loads(line)
            for q in [row["question"]] if "question" in row else row.get("questions", {}).values():
                k, c = q["type"], q.get("criteria")
                if not isinstance(row["state"], str):
                    continue
                if k == "noul":
                    opts = [["false", (c or {}).get("false", YES_NO[0][1])], ["true", (c or {}).get("true", YES_NO[1][1])]]
                else:
                    opts = [[a, b] for a, b in c.items()] if k == "choice" else [[str(i), b] for i, b in enumerate(c)]
                add(p.stem, row["state"], k, q["instructions"], opts)
    return out


def check(d, cs):
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "cases.json"
        f.write_text(json.dumps(cs))
        js = json.loads(subprocess.run(["node", str(HERE / "parity_node.mjs"), str(f), d.name], check=True, capture_output=True, text=True).stdout)
    groups, worst, bad = {}, 0.0, 0
    for c, j in zip(cs, js["rows"], strict=True):
        p = d.static.probs(c["state"], c["q"], c["kind"], [tuple(o) for o in c["opts"]])
        ids = d.static.tok.encode(c["state"], 512)
        diff = float(np.abs(p - np.array(j["p"])).max())
        same = int(p.argmax()) == int(np.argmax(j["p"]))
        g = groups.setdefault(c["src"], {"n": 0, "same_answer": 0, "same_tokens": 0, "max_diff": 0.0})
        g["n"] += 1
        g["same_answer"] += same
        g["same_tokens"] += ids == j["ids"]
        g["max_diff"] = max(g["max_diff"], diff)
        worst = max(worst, diff)
        if not same or ids != j["ids"] or not diff <= 1e-4:
            bad += 1
            print("DIFFERENT", d.name, c["src"], ascii(c["state"][:80]), diff, file=sys.stderr)
    return {"model": d.name, "python_package": sparrow_decider.__version__, "node": js["node"],
            "unicode": {"python": unicodedata.unidata_version, "node": js["unicode"]},
            "n": len(cs), "different": bad, "max_probability_difference": worst, "groups": groups}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", default=str(Path(__file__).resolve().parents[5] / "bench"))
    a = ap.parse_args()
    cs, out, bad = cases(a.bench), [], 0
    for name in ("sparrow-nano-general-v1.1", "sparrow-nano-robot-v1.2"):
        out.append(check(Decider.load(name), cs))
        bad += out[-1]["different"]
    (HERE / "parity.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
