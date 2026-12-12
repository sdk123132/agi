"""Contract tests for the C3-0 design freeze.

These tests are red-capable: they check that the proposed worlds are genuinely
unseen (different from every C0-C2 world), that the frozen prediction table is
the one we intend, and that the D1-D5 readout checks are not vacuous.
"""
from __future__ import annotations

from conditional_receiver.c3_design import (
    C3_WORLD_ORDER,
    criteria_c3,
    make_design_world,
    predict_c3,
)
from conditional_receiver.worlds import make_world

PRIOR_WORLDS = (
    "affine_world",
    "quadratic_world",
    "affine_neg_world",
    "quadratic_shift_world",
    "offset_world",
)
SAMPLE_X = (2.0, 3.0, 4.0, 5.0, 6.0)


def _curve(world) -> tuple[float, ...]:
    return tuple(round(world.query(x), 9) for x in SAMPLE_X)


def test_c3_worlds_are_unseen_against_all_prior_worlds():
    for name in C3_WORLD_ORDER:
        c3_curve = _curve(make_design_world(name))
        for prior in PRIOR_WORLDS:
            assert c3_curve != _curve(make_world(prior)), (name, prior)


def test_c3_frozen_prediction_table():
    worlds = predict_c3()["worlds"]

    a = worlds["c3_affine_world"]
    assert a["OLD"]["mae"] == 10.0
    assert a["RECEIVER"]["mae"] == 0.0
    assert a["RECEIVER"]["chosen"] == "affine"
    assert a["RECEIVER"]["probes"] == [6.0]
    assert a["RECEIVER"]["abstained"] is False

    q = worlds["c3_quadratic_world"]
    assert q["OLD"]["mae"] == 0.0
    assert q["RECEIVER"]["mae"] == 0.0
    assert q["RECEIVER"]["chosen"] == "quadratic_unit"
    assert q["RECEIVER"]["probes"] == [6.0]
    assert q["RECEIVER"]["abstained"] is False

    c = worlds["c3_const_world"]
    assert c["OLD"]["mae"] == 10.0
    assert c["RECEIVER"]["mae"] == 10.0
    assert c["RECEIVER"]["chosen"] is None
    assert c["RECEIVER"]["probes"] == [6.0]
    assert c["RECEIVER"]["abstained"] is True


def test_c3_readout_checks_hold_on_frozen_prediction():
    result = criteria_c3(predict_c3()["worlds"])
    assert result["D1_strict_improvement"] is True
    assert result["D2_all_non_negative"] is True
    assert result["D3_total_positive"] is True
    assert result["D4_budget_info_matched"] is True
    assert result["D5_active_improvement"] is True
    assert result["total_diff"] == 10.0


def test_c3_design_is_deterministic():
    assert predict_c3() == predict_c3()


def test_d1_is_red_capable():
    """Removing the single strict improvement must fail D1 (non-vacuous)."""
    worlds = predict_c3()["worlds"]
    worlds["c3_affine_world"]["RECEIVER"]["mae"] = worlds["c3_affine_world"]["OLD"]["mae"]
    result = criteria_c3(worlds)
    assert result["D1_strict_improvement"] is False
    assert result["D3_total_positive"] is False


def test_d5_is_red_capable():
    """A strict improvement that only comes from abstention must fail D5."""
    worlds = predict_c3()["worlds"]
    worlds["c3_affine_world"]["RECEIVER"]["chosen"] = None
    worlds["c3_affine_world"]["RECEIVER"]["abstained"] = True
    result = criteria_c3(worlds)
    assert result["D5_active_improvement"] is False