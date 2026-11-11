"""docs/850 contract tests for the death-step fields."""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from death_step_contract import died_before, validate  # noqa: E402


def test_complete_record_passes():
    assert validate({"alive": 1, "steps": 20, "death_step": None, "spawn": 3.0}) == []


def test_missing_fields_fail():
    problems = validate({"alive": 0, "spawn": 3.0})
    assert "missing steps" in problems and "missing death_step" in problems


def test_dead_without_death_step_fails():
    assert "dead without a death_step" in validate({"alive": 0, "steps": 7, "death_step": None})


def test_alive_with_death_step_fails():
    assert "alive with a death_step" in validate({"alive": 1, "steps": 20, "death_step": 12})


def test_out_of_range_fails():
    assert "death_step out of range" in validate({"alive": 0, "steps": 7, "death_step": 9})


def test_died_before_cutoff():
    assert died_before({"death_step": 5}, 20) is True
    assert died_before({"death_step": 20}, 20) is False
    assert died_before({"death_step": None}, 20) is False
