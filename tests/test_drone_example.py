"""examples/drone: the C header, the numpy weights and the written rules agree, and missing readings are refused."""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRONE = os.path.join(ROOT, "examples", "drone")
sys.path.insert(0, DRONE)
import check  # noqa: E402
import rules  # noqa: E402

needs_cc = pytest.mark.skipif(shutil.which("cc") is None, reason="needs a C compiler")


@pytest.fixture(scope="module")
def run_c(tmp_path_factory):
    exe = str(tmp_path_factory.mktemp("drone") / "drone")
    subprocess.run(["cc", "-std=c99", "-O2", "-Wall", "-Werror", os.path.join(DRONE, "host_main.c"), "-lm", "-o", exe], check=True)

    def run(states):
        text = "\n".join(" ".join(str(s[k]) for k in rules.FIELDS) for s in states)
        return [r.split() for r in subprocess.run([exe], input=text, capture_output=True, text=True, check=True).stdout.splitlines()]
    return run


@needs_cc
def test_c_matches_python(run_c):
    states = rules.HAND_CASES + rules.random_states(3000)
    out, pico = run_c(states), check.Pico()
    assert len(out) == len(states)
    for s, row in zip(states, out):
        p = pico(s)
        assert row[0] == max(p, key=p.get), s
        assert max(abs(float(a) - b) for a, b in zip(row[1:], p.values())) < 1e-3, s


@needs_cc
@pytest.mark.parametrize("bad", [{"battery_v": "nan"}, {"link_age_s": "inf"}, {"mode": "unknown"}])
def test_c_refuses_missing_readings(run_c, bad):
    assert run_c([rules.HAND_CASES[0] | bad]) == [["nodata"]]


@pytest.mark.parametrize("bad", [{"battery_v": None}, {"tilt_deg": float("nan")}, {"mode": "unknown"}])
def test_python_refuses_missing_readings(bad):
    with pytest.raises(ValueError, match="missing or unusable readings"):
        check.Pico()(rules.HAND_CASES[0] | bad)


def test_published_agreement():
    """The figures in examples/drone/README.md and docs/models.md."""
    pico, nano = check.Pico(), check.nano()
    assert check.agreement(pico, rules.HAND_CASES) == 27
    assert check.agreement(pico, rules.random_states(1000)) == 997
    assert check.agreement(nano, rules.HAND_CASES) == 4
    assert check.agreement(nano, rules.random_states(1000)) == 372
    r = json.load(open(os.path.join(DRONE, "generated", "report.json")))
    assert (r["agree_with_rules"], r["held_out"], r["less_severe_than_rules"], r["more_severe_than_rules"]) == (11958, 12000, 9, 33)


@needs_cc
def test_whole_numbers_are_valid_c(tmp_path):
    """The emitter prints 0.0 as `0f`. compile_drone.py must repair it, or the header does not compile."""
    import numpy as np
    import compile_drone as cd
    layers = [(np.zeros((o, i), np.float32), np.array([0, -2, 1.5, 1e-9] * 8, np.float32)[:o]) for i, o in ((10, 32), (32, 32), (32, 4))]
    h = tmp_path / "zero.h"
    cd.pico_compile.emit_c(cd.SPEC, {"action": (cd.SPEC["questions"]["action"], layers, 1.0)}, str(h))
    h.write_text(cd.valid_floats(h.read_text()))
    assert not re.search(r"[,{]-?\d+f[,}]", h.read_text())
    (tmp_path / "t.c").write_text('#include "zero.h"\nint main(void) { drone_state s = {0}; return drone_action_argmax(&s) != 2; }\n')
    subprocess.run(["cc", "-std=c99", str(tmp_path / "t.c"), "-lm", "-o", str(tmp_path / "t")], check=True)
    assert subprocess.run([str(tmp_path / "t")]).returncode == 0
