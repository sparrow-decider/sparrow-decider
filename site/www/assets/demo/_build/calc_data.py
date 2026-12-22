"""Write calc-data.json from a folder of sourced prices and approved facts.

    python3 _build/calc_data.py SOURCE_DIR

Only public inputs are copied: list prices with their source pages, BLS pay figures and approved facts.
"""
import json
import re
import sys
from pathlib import Path

SRC = Path(sys.argv[1]).expanduser()
OUT = Path(__file__).resolve().parents[1]
prices = json.loads((SRC / "business/data/llm_prices.json").read_text())
cfg = json.loads((SRC / "business/data/calculator.json").read_text())
facts = {f["id"]: f for f in json.loads((SRC / "launch/facts.json").read_text())["facts"]}


def fact(i, *numbers):
    """The approved wording, after checking that it still holds the numbers used here."""
    f = facts[i]
    if f["status"] != "APPROVED":
        sys.exit(f"{i} is {f['status']}")
    have = re.findall(r"\d+(?:\.\d+)?", f["wording"].replace(",", "") + " " + str(f["conditions"]).replace(",", ""))
    for n in numbers:
        if str(n) not in have:
            sys.exit(f"{i} no longer says {n}: {f['wording']}")
    return {"id": i, "wording": f["wording"], "conditions": f["conditions"], "label": f["label"]}


KEEP = ("id", "vendor", "name", "input_per_1m", "output_per_1m", "source_url", "price_change", "shutdown_date",
        "long_prompt_threshold_tokens", "long_prompt_input_per_1m", "long_prompt_output_per_1m")
slim = lambda m: {k: m[k] for k in KEEP if k in m}  # noqa: E731
D = {k: v["value"] for k, v in cfg["defaults"].items()}
rate = cfg["staff"]["hourly_rate"]

data = {
    "checked": prices["checked"], "currency": prices["currency"],
    "models": [slim(m) for m in prices["models"] if m["show_by_default"]],
    "decision_apis": [slim(m) for m in prices["decision_apis"]],
    "defaults": {"model": "claude-haiku-5.5", "requests_per_month": 100_000, **{k: D[k] for k in (
        "state_tokens", "question_tokens", "questions_per_request", "output_tokens_per_question")}},
    "max_state_tokens": 512,
    "latency_ms": {"nova-micro": 593, "claude-haiku-4.5": 826},
    "developer_hour": {"usd": rate["value"], "source": rate["source"], "urls": rate["urls"]},
    "small_bill_hours": {"value": 40, "label": "JUDGEMENT", "about": "A yearly bill smaller than one working week of a developer is not worth a project."},
}
text = json.dumps(data, indent=1) + "\n"
text.encode("ascii")
(OUT / "calc-data.json").write_text(text)
print("calc-data", len(text), "bytes")
