"""Generated C headers must use valid float literals ("0f" does not compile)."""
import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
pico_compile = pytest.importorskip("pico_compile")


def test_c_floats_are_valid_and_exact():
    a = np.array([0.0, -0.0, 1.0, -3.0, 0.1, 1e-9, 1e20, 123456.7], np.float32)
    parts = pico_compile.c_floats(a).split(",")
    assert all(re.fullmatch(r"-?\d+(\.\d+)?(e[+-]\d+)?f", p) and ("." in p or "e" in p) for p in parts), parts
    assert np.allclose([float(p[:-1]) for p in parts], a, rtol=1e-6)
