"""The written rules the drone model is compiled from, and the states it is tested on.

Every threshold here is a placeholder for a demo. None is a limit from a drone or battery maker.
"""
import random

ACTIONS = ("continue", "hold", "land", "abort")          # from least to most severe
MODES = ("idle", "takeoff", "hover", "manual", "land", "fault")
FLYING = ("takeoff", "hover", "manual")
RANGES = {"battery_v": (3.0, 4.4), "tilt_deg": (0.0, 90.0), "link_age_s": (0.0, 10.0), "thrust": (0.0, 1.0)}
FIELDS = (*RANGES, "mode")


def rule_action(s: dict) -> str:
    battery, tilt, link_age, thrust, mode = (s[k] for k in FIELDS)
    if mode == "fault":
        return "abort" if thrust > 0.05 else "continue"
    if mode != "idle" and thrust > 0.05 and tilt > 60:
        return "abort"
    if mode not in FLYING:
        return "continue"
    if battery < 3.5 or link_age > 2.0 or tilt > 35:
        return "land"
    if battery < 3.6 or link_age > 0.5 or tilt > 25:
        return "hold"
    return "continue"


def severity(action: str) -> int:
    return ACTIONS.index(action)


# 27 cases picked by hand: battery_v, tilt_deg, link_age_s, thrust, mode
HAND_CASES = [dict(zip(FIELDS, row)) for row in [
    (4.1, 3, 0.05, 0.5, "hover"), (3.9, 10, 0.1, 0.6, "manual"), (4.0, 2, 0.1, 0.0, "idle"),
    (3.55, 5, 0.1, 0.5, "hover"), (3.45, 5, 0.1, 0.5, "hover"), (3.2, 5, 0.1, 0.5, "hover"),
    (3.2, 5, 0.1, 0.0, "idle"), (3.2, 5, 0.1, 0.3, "land"), (3.9, 30, 0.1, 0.5, "hover"),
    (3.9, 40, 0.1, 0.5, "hover"), (3.9, 65, 0.1, 0.5, "hover"), (3.9, 80, 0.1, 0.5, "manual"),
    (3.9, 80, 0.1, 0.0, "idle"), (3.9, 5, 0.3, 0.5, "hover"), (3.9, 5, 1.0, 0.5, "hover"),
    (3.9, 5, 2.5, 0.5, "hover"), (3.9, 5, 5.0, 0.5, "takeoff"), (3.9, 5, 5.0, 0.0, "idle"),
    (4.0, 5, 0.1, 0.5, "fault"), (4.0, 5, 0.1, 0.0, "fault"), (3.7, 15, 0.2, 0.4, "takeoff"),
    (3.58, 5, 0.1, 0.5, "hover"), (3.9, 27, 0.1, 0.5, "hover"), (3.9, 5, 0.6, 0.5, "manual"),
    (4.2, 0, 0.0, 0.0, "idle"), (3.0, 90, 10.0, 1.0, "hover"), (4.4, 0, 0.0, 1.0, "hover"),
]]


def random_states(n: int, seed: int = 1) -> list[dict]:
    rng = random.Random(seed)
    return [{k: round(rng.uniform(*r), 3) for k, r in RANGES.items()} | {"mode": rng.choice(MODES)} for _ in range(n)]
