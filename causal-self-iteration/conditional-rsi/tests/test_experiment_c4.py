"""Contract tests for the C4-1 cross-generation reception execution.

Red-capable by construction:
  - the parent/descendant readout must match the frozen docs/0014 prediction
    table (via the independent ``c4_design`` generator), so a drifted experiment
    fails instead of silently passing;
  - the E1/E2/E3/E4 readout checks are fed deliberately bad worlds and must go
    False, proving they are not vacuous.
"""
from __future__ import annotations

from conditional_receiver.c4_design import C4_WORLD_ORDER, predict_c4
from conditional_receiver.experiment_c4 import (
    C4_WORLDS,
    build_result,
    criteria,
    evaluate_world,
)


def _readout(payload: dict) -> dict:
    return {
        name: {
            arm: (
                item["mae"],
                item["chosen"],
                item["abstained"],
                tuple(item["probes"]),
            )
            for arm, item in arms.items()
        }
        for name, arms in payload["worlds"].items()
    }


def _frozen_worlds() -> dict:
    return predict_c4()["worlds"]


def test_c4_result_passes_core_checks():
    payload = build_result()
    assert payload["core_pass"] is True
    assert all(payload["predictions"].values())
    assert payload["total_diff"] == 10.0


def test_c4_worlds_are_the_frozen_three():
    assert C4_WORLDS == ("c4_offset_world", "c4_affine_world", "c4_quadratic_world")
    assert C4_WORLDS == C4_WORLD_ORDER


def test_c4_readout_matches_frozen_prediction_table():
    """The executing readout must equal the docs/0014 frozen table, arm by arm."""
    payload = build_result()
    assert _readout(payload) == _readout({"worlds": _frozen_worlds()})


def test_offset_world_descendant_ties_break_to_offset():
    world = evaluate_world("c4_offset_world")
    assert world["PARENT"]["mae"] == 10.0
    assert world["PARENT"]["chosen"] is None
    assert world["PARENT"]["abstained"] is True
    assert world["PARENT"]["probes"] == [6.0]
    assert world["DESCENDANT"]["mae"] == 0.0
    assert world["DESCENDANT"]["chosen"] == "offset"
    assert world["DESCENDANT"]["abstained"] is False
    assert world["DESCENDANT"]["probes"] == [6.0]


def test_affine_world_descendant_matches_parent():
    world = evaluate_world("c4_affine_world")
    assert world["PARENT"]["mae"] == 0.0
    assert world["DESCENDANT"]["mae"] == 0.0
    assert world["DESCENDANT"]["chosen"] == "affine"
    assert world["DESCENDANT"]["probes"] == [6.0]


def test_quadratic_world_descendant_matches_parent():
    world = evaluate_world("c4_quadratic_world")
    assert world["PARENT"]["mae"] == 0.0
    assert world["DESCENDANT"]["mae"] == 0.0
    assert world["DESCENDANT"]["chosen"] == "quadratic_unit"
    assert world["DESCENDANT"]["probes"] == [6.0]


def test_c4_experiment_is_deterministic():
    assert build_result() == build_result()


def test_budget_info_matched():
    payload = build_result()
    assert payload["predictions"]["E4_budget_info_matched"] is True


# --- Red-capable contract tests for E1/E2/E3/E4 -----------------------------

def _fake_world(mae_parent, mae_desc, chosen, abstained, probes):
    public = [[0.0, 0.0], [1.0, 0.0]]
    desc_obs = public + ([[float(p), 0.0] for p in probes])
    return {
        "PARENT": {
            "mae": mae_parent,
            "abstained": True,
            "chosen": None,
            "probes": [],
            "observations": public,
        },
        "DESCENDANT": {
            "mae": mae_desc,
            "abstained": abstained,
            "chosen": chosen,
            "probes": probes,
            "observations": desc_obs,
        },
    }


def _uniform_worlds(mae_parent, mae_desc, chosen, abstained, probes):
    return {
        name: _fake_world(mae_parent, mae_desc, chosen, abstained, probes)
        for name in C4_WORLDS
    }


def test_e1_is_red_capable():
    """No strict descendant gain anywhere must fail E1 and E5."""
    result = criteria(_uniform_worlds(10.0, 10.0, None, True, [6.0]))
    assert result["predictions"]["E1_descendant_better"] is False
    assert result["predictions"]["E5_multigen_strict"] is False


def test_e2_is_red_capable():
    """A single descendant regression must fail E2."""
    worlds = _uniform_worlds(10.0, 10.0, None, True, [6.0])
    worlds["c4_offset_world"]["DESCENDANT"]["mae"] = 11.0  # worse than parent
    result = criteria(worlds)
    assert result["predictions"]["E2_all_non_negative"] is False


def test_e3_is_red_capable():
    """Strict gain reached only by abstaining on the better arm must fail E3."""
    worlds = _uniform_worlds(10.0, 10.0, None, True, [6.0])
    worlds["c4_offset_world"]["DESCENDANT"]["mae"] = 0.0  # gain, but abstained
    result = criteria(worlds)
    assert result["predictions"]["E1_descendant_better"] is True
    assert result["predictions"]["E3_quality_not_retention"] is False


def test_e4_is_red_capable():
    """A descendant that spends two probes must fail the budget check."""
    worlds = _uniform_worlds(10.0, 10.0, "offset", False, [6.0, 5.0])
    result = criteria(worlds)
    assert result["predictions"]["E4_budget_info_matched"] is False