"""Compare the compiled model, and the general robot model, with the written rules.

    python examples/drone/check.py
"""
import json
import math
from pathlib import Path

import numpy as np
import rules
from rules import ACTIONS, FIELDS, MODES, RANGES

HERE = Path(__file__).resolve().parent
QUESTION = json.loads((HERE / "drone_safety.json").read_text())["questions"]["action"]


class Pico:
    """The weights in generated/, run with numpy. Same answers as the C header."""

    def __init__(self, path=HERE / "generated" / "drone_heads.npz"):
        z = np.load(path)
        self.layers = [(z[f"action_{i}_w"], z[f"action_{i}_b"]) for i in range(3)]

    def __call__(self, s: dict) -> dict[str, float]:
        missing = [k for k in RANGES if not isinstance(s.get(k), (int, float)) or not math.isfinite(s[k])]
        missing += [] if s.get("mode") in MODES else ["mode"]
        if missing:
            raise ValueError(f"missing or unusable readings: {', '.join(missing)}. Do not act on this state.")
        h = np.array([(min(hi, max(lo, s[k])) - lo) / (hi - lo) for k, (lo, hi) in RANGES.items()]
                     + [float(s["mode"] == m) for m in MODES], np.float32)
        for i, (w, b) in enumerate(self.layers):
            h = w @ h + b
            if i < 2:
                h = np.maximum(h, 0)
        p = np.exp(h - h.max())
        return dict(zip(ACTIONS, (p / p.sum()).tolist()))


def nano():
    """sparrow-nano-robot, which was never trained on these thresholds."""
    from sparrow_decider import Decider
    d = Decider.load("nano-robot")
    return lambda s: d.ask("\n".join(f"{k}: {s[k]}" for k in FIELDS), {"q": QUESTION})["q"]["probabilities"]


def agreement(model, states) -> int:
    return sum(max(p, key=p.get) == rules.rule_action(s) for s in states for p in [model(s)])


def main():
    hand, rand = rules.HAND_CASES, rules.random_states(1000)
    print("agrees with rules.py       27 hand cases   1000 random states")
    for name, model in (("compiled pico model", Pico()), ("nano-robot, not trained", nano())):
        print(f"{name:<26} {agreement(model, hand):>7}         {agreement(model, rand):>7}")
    state = {"battery_v": 3.45, "tilt_deg": 5, "link_age_s": 0.1, "thrust": 0.5, "mode": "hover"}
    print("\n" + ", ".join(f"{k} {v}" for k, v in state.items()))
    print("rules:", rules.rule_action(state))
    print("pico: ", {k: round(v, 2) for k, v in Pico()(state).items()})


if __name__ == "__main__":
    main()
