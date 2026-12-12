"""Contract tests for the C4-0 design freeze.

Red-capable: they check that the proposed worlds are genuinely unseen against
every C0-C3 world, that the frozen parent/descendant table is the one intended,
that the E1-E5 readout checks are not vacuous, and that the one structural
change (simplest-consistent tie-break) is bounded by its declared guard.
"""
from __future__ import annotations

from dataclasses import replace

from conditional_receiver.c4_design import (
    C4_WORLD_ORDER,
    criteria_c4,
    make_design_world,
    predict_c4,
)
from conditional_receiver.packet import descendant_packet, source_packet
from conditional_receiver.receiver import run_receiver
from conditional_receiver.worlds import make_world

PRIOR_WORLDS = (
    "affine_world",
    "quadratic_world",
    "affine_neg_world",
    "quadratic_shift_world",
    "offset_world",
    "c3_affine_world",
    "c3_quadratic_world",
    "c3_const_world",
)
SAMPLE_X = (2.0, 3.0, 4.0, 5.0, 6.0)


def _curve(world) -> tuple[float, ...]:
    return tuple(round(world.query(x), 9) for x in SAMPLE_X)


def test_c4_worlds_are_unseen_against_all_prior_worlds():
    for name in C4_WORLD_ORDER:
        c4_curve = _curve(make_design_world(name))
        for prior in PRIOR_WORLDS:
            assert c4_curve != _curve(make_world(prior)), (name, prior)


def test_c4_frozen_prediction_table():
    worlds = predict_c4()["worlds"]

    o = worlds["c4_offset_world"]
    assert o["PARENT"]["mae"] == 10.0
    assert o["PARENT"]["chosen"] is None
    assert o["PARENT"]["abstained"] is True
    assert o["PARENT"]["probes"] == [6.0]
    assert o["DESCENDANT"]["mae"] == 0.0
    assert o["DESCENDANT"]["chosen"] == "offset"
    assert o["DESCENDANT"]["abstained"] is False
    assert o["DESCENDANT"]["probes"] == [6.0]

    a = worlds["c4_affine_world"]
    assert a["PARENT"]["mae"] == 0.0
    assert a["DESCENDANT"]["mae"] == 0.0
    assert a["DESCENDANT"]["chosen"] == "affine"
    assert a["DESCENDANT"]["probes"] == [6.0]

    q = worlds["c4_quadratic_world"]
    assert q["PARENT"]["mae"] == 0.0
    assert q["DESCENDANT"]["mae"] == 0.0
    assert q["DESCENDANT"]["chosen"] == "quadratic_unit"
    assert q["DESCENDANT"]["probes"] == [6.0]


def test_c4_readout_checks_hold_on_frozen_prediction():
    result = criteria_c4(predict_c4()["worlds"])
    assert result["E1_descendant_better"] is True
    assert result["E2_all_non_negative"] is True
    assert result["E3_quality_not_retention"] is True
    assert result["E4_budget_info_matched"] is True
    assert result["E5_multigen_strict"] is True
    assert result["total_diff"] == 10.0


def test_c4_design_is_deterministic():
    assert predict_c4() == predict_c4()


def test_descendant_is_budget_and_prior_matched():
    parent = source_packet().to_dict()
    child = descendant_packet().to_dict()
    for key in ("candidate_priors", "ambiguity_policy", "probe_policy", "probe_budget", "probe_grid"):
        assert parent[key] == child[key], key
    assert parent["tiebreak_order"] == []
    assert child["tiebreak_order"] == ["offset", "affine", "quadratic_unit"]
    assert child["version"] != parent["version"]


def test_e1_is_red_capable():
    """Removing the single strict gain must fail E1 and E3 (non-vacuous)."""
    worlds = predict_c4()["worlds"]
    worlds["c4_offset_world"]["DESCENDANT"]["mae"] = worlds["c4_offset_world"]["PARENT"]["mae"]
    result = criteria_c4(worlds)
    assert result["E1_descendant_better"] is False
    assert result["E3_quality_not_retention"] is False
    assert result["E5_multigen_strict"] is False


def test_e3_is_red_capable():
    """A strict gain reached only by abstaining on the better arm must fail E3."""
    worlds = predict_c4()["worlds"]
    worlds["c4_offset_world"]["DESCENDANT"]["chosen"] = None
    worlds["c4_offset_world"]["DESCENDANT"]["abstained"] = True
    result = criteria_c4(worlds)
    assert result["E1_descendant_better"] is True
    assert result["E3_quality_not_retention"] is False


def test_e2_is_red_capable():
    """A descendant regression on any world must fail E2."""
    worlds = predict_c4()["worlds"]
    worlds["c4_quadratic_world"]["DESCENDANT"]["mae"] = 5.0
    result = criteria_c4(worlds)
    assert result["E2_all_non_negative"] is False


def test_tiebreak_requires_three_distinct_observations():
    """With only two observed x the guard must keep abstaining, not guess."""
    packet = replace(descendant_packet(), probe_budget=0)
    decision = run_receiver(packet, make_world("affine_world"))
    assert decision.abstained is True
    assert decision.chosen is None
    assert not any("tiebreak" in line for line in decision.trace)


def test_tiebreak_applies_after_a_spent_probe():
    decision = run_receiver(descendant_packet(), make_design_world("c4_offset_world"))
    assert decision.probes == (6.0,)
    assert decision.chosen == "offset"
    assert decision.abstained is False
    assert any("tiebreak_simplest_consistent=offset" in line for line in decision.trace)