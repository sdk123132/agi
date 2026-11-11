"""docs/854: one life loop, not two.

The wrapper in causal_scm_v2_run must return exactly what the implementation in
causal_scm_ablate_run returns - same keys, same values - because docs/850 already showed what
happens when the two copies drift apart.
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import run_life_in  # noqa: E402
from scripts.causal_scm_v2_run import FAMILY, run_life  # noqa: E402


def test_wrapper_matches_implementation():
    """Same seed, both paths, identical records."""
    for seed in (0, 7, 42):
        assert run_life(seed, {}) == run_life_in(FAMILY, seed, {})


def test_wrapper_keeps_the_new_fields():
    rec = run_life(0, {})
    assert "steps" in rec and "death_step" in rec
    assert (rec["death_step"] is None) == bool(rec["alive"])
