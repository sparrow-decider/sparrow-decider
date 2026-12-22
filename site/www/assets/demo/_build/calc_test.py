"""Check calc.js against a reference calculator in Python and a worked example.

    python3 _build/calc_test.py SOURCE_DIR      # needs node
"""
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]).expanduser() / "business/data"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SRC))
import calculator as ref  # noqa: E402

data = json.loads((HERE.parent / "calc-data.json").read_text())
base = dict(model="claude-haiku-5.5", requests=10_000_000, stateTokens=450, questionTokens=50, questions=1, outTokens=10,
            separate=False, share=.12, today="2026-12-22", cpuMonth=0, setupHours=0, llmMs=None, sparrowMs=None)
named = [base, {**base, "share": 0}, {**base, "model": None, "price": {"input_per_1m": 2, "output_per_1m": 10}}, {**base, "model": "gemini-3.8-flash"},
         {**base, "model": "gemini-3.8-flash", "today": "2026-11-20"}, {**base, "stateTokens": 600}, {**base, "requests": 1000},
         {**base, "cpuMonth": 100}, {**base, "model": "claude-haiku-4.5", "requests": 1e8, "share": 1},
         {**base, "questions": 4, "separate": True, "llmMs": 800, "sparrowMs": .5}, {**base, "own": True},
         {**base, "model": None, "price": {"input_per_1m": 0, "output_per_1m": 0}}]
r = random.Random(7)
rows = named + [{**base, "model": r.choice(data["models"])["id"], "requests": r.choice([1, 999, 10**5, 10**7, 10**9]), "stateTokens": r.choice([0, 30, 264, 450, 900, 5000, 150_000]),
                 "questionTokens": r.randint(1, 90), "questions": r.randint(1, 6), "outTokens": r.randint(0, 200), "separate": r.random() < .5,
                 "share": r.random(), "today": r.choice(["2026-11-30", "2026-12-22", "2027-01-01", "2027-05-31"]), "cpuMonth": r.randint(0, 300), "setupHours": r.randint(0, 80)} for _ in range(400)]
with tempfile.TemporaryDirectory() as t:
    f = Path(t) / "x.json"
    f.write_text(json.dumps({"rows": rows, "dates": ["2026-12-22", "2027-01-02"]}))
    got = json.loads(subprocess.run(["node", str(HERE / "calc_node.mjs"), str(f)], check=True, capture_output=True, text=True).stdout)

near = lambda a, b: abs(a - b) <= .011 + 1e-9 * abs(b)  # noqa: E731  (the reference rounds to cents)
start = {"2026-11-20": "2026-12-01", "2026-11-30": "2026-12-01", "2026-12-22": "2027-01-01", "2027-01-01": "2027-02-01", "2027-05-31": "2027-06-01"}
for x, g in zip(rows, got["rows"], strict=True):
    raw = dict(requests_per_month=x["requests"], state_tokens=x["stateTokens"], question_tokens=x["questionTokens"], questions_per_request=x["questions"],
               output_tokens_per_question=x["outTokens"], calls="separate" if x["separate"] else "together", start_date=start[x["today"]],
               **({"custom_price": x["price"]} if x.get("price") else {"model": x["model"]}))
    w = ref.calculate(raw)
    o = w["options"]
    assert near(g["bill"], o["current"]["year_1"]), (x, g["bill"], o["current"])
    assert near(g["hosted"]["year"], o["cheapest_hosted_decision_api"]["year_1"]), x
    if x["separate"] and x["questions"] > 1:
        assert near(g["together"], o["current"]["year_1_if_questions_together"]), x
    assert near(g["after"], g["bill"] * (1 - x["share"]) + 12 * x["cpuMonth"] + x["setupHours"] * 93.39), x

d, zero, custom, gem, gem_nov, long, tiny, cpu, big, four, own_rule, free = got["rows"][:12]
assert [round(d[k]) for k in ("bill", "taken", "after")] == [6600, 792, 5808] and round(d["hosted"]["year"]) == 240 and d["code"] == "hosted"
assert zero["code"] == "no_saving" and zero["stay"]
assert round(custom["bill"]) == 132_000
assert round(gem["bill"]) == 12 * 8250 and round(gem_nov["bill"]) == 4125 + 11 * 8250     # price doubles on 2027-01-01
assert long["code"] == "too_long" and tiny["code"] == "small_bill" and cpu["code"] == "no_saving" and big["code"] == "sparrow"
assert abs(four["latency"]["average"] - (2 + .88 * 3200)) < 1e-9 and four["together"] < four["bill"]
assert "gpt-5.4-nano" in got["offered"][0] and "gpt-5.4-nano" not in got["offered"][1]     # shuts down 2027-04-01
assert own_rule["code"] == "own" and free["code"] == "free"
own = ref.CFG["licence"]["base_per_year"]
unpublished = (str(own), f"{own:,}")
for f in ("calc-data.json", "calculator.js", "calc.js"):
    text = (HERE.parent / f).read_text()
    assert text.isascii() and all(s not in text for s in unpublished), f
print(f"calculator: {len(rows)} cases agree with calculator.py; the worked example gives 6,600 / 792 / 5,808 / 240 USD")
