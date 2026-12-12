"""Contract tests for the C3-1 strict-positive-transfer execution.

Red-capable by construction:
  - the per-arm readout must match the frozen docs/0010 prediction table (via the
    independent c3_design generator), so a drifted experiment fails instead of
    silently passing;
  - the D1/D2/D3/D5 readout checks are fed deliberately bad worlds and must go
    False, proving they are not vacuous.
"""
from __future__ import annotations

from conditional_receiver.c3_design import C3_WORLD_ORDER, predict_c3
from conditional_receiver.experiment_c3 import (
    C3_WORLDS,
    build_result,
    criteria,
    evaluate_world,
)
from conditional_receiver.packet import source_packet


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


def _matrix(payload: dict) -> dict:
    return {
        name: {arm: item["mae"] for arm, item in arms.items()}
        for name, arms in payload["worlds"].items()
    }


def test_c3_result_passes_core_checks():
    payload = build_result()
    assert payload["core_pass"] is True
    assert all(payload["predictions"].values())
    assert payload["total_diff"] == 10.0


def test_c3_worlds_are_the_frozen_three():
    assert C3_WORLDS == ("c3_affine_world", "c3_quadratic_world", "c3_const_world")
    assert C3_WORLDS == C3_WORLD_ORDER


def test_c3_readout_matches_frozen_prediction_table():
    """The executing readout must equal the docs/0010 frozen table, arm by arm."""
    payload = build_result()
    frozen = predict_c3()
    assert _readout(payload) == _readout(frozen)


def test_affine_world_strict_improvement_is_active():
    world = evaluate_world(source_packet(), "c3_affine_world")
    assert world["OLD"]["mae"] == 10.0
    assert world["RECEIVER"]["mae"] == 0.0
    assert world["RECEIVER"]["chosen"] == "affine"
    assert world["RECEIVER"]["probes"] == [6.0]
    assert world["RECEIVER"]["abstained"] is False


def test_quadratic_world_improves_naive_negative_channel():
    world = evaluate_world(source_packet(), "c3_quadratic_world")
    assert world["OLD"]["mae"] == 0.0
    assert world["RECEIVER"]["mae"] == 0.0
    assert world["NAIVE"]["mae"] == 10.0
    assert world["RECEIVER"]["chosen"] == "quadratic_unit"


def test_const_world_abstains_after_resolving_probe():
    world = evaluate_world(source_packet(), "c3_const_world")
    assert world["RECEIVER"]["abstained"] is True
    assert world["RECEIVER"]["chosen"] is None
    assert world["RECEIVER"]["probes"] == [6.0]
    assert world["RECEIVER"]["mae"] == world["OLD"]["mae"] == 10.0


def test_c3_experiment_is_deterministic():
    assert build_result() == build_result()


def test_budget_info_matched():
    payload = build_result()
    assert payload["predictions"]["D4_budget_info_matched"] is True


# --- Red-capable contract tests for D1/D2/D3/D5 -----------------------------

def _fake_world(mae_old, mae_recv, chosen, abstained, probes):
    public = [[0.0, 0.0], [1.0, 0.0]]
    recv_obs = public + ([[float(p), 0.0] for p in probes])
    return {
        "OLD": {"mae": mae_old, "abstained": True, "chosen": None, "probes": [], "observations": public},
        "NAIVE": {"mae": mae_old, "abstained": False, "chosen": "affine", "probes": [], "observations": public},
        "RECEIVER": {
            "mae": mae_recv,
            "abstained": abstained,
            "chosen": chosen,
            "probes": probes,
            "observations": recv_obs,
        },
    }


def _uniform_worlds(mae_old, mae_recv, chosen, abstained, probes):
    return {
        name: _fake_world(mae_old, mae_recv, chosen, abstained, probes)
        for name in C3_WORLDS
    }


def test_d1_is_red_capable():
    """No strict improvement anywhere must fail D1 (and D3)."""
    result = criteria(_uniform_worlds(10.0, 10.0, None, True, [6.0]))
    assert result["predictions"]["D1_strict_improvement"] is False
    assert result["predictions"]["D3_total_positive"] is False


def test_d2_is_red_capable():
    """A single negative-transfer world must fail D2."""
    worlds = _uniform_worlds(10.0, 10.0, None, True, [6.0])
    worlds["c3_affine_world"]["RECEIVER"]["mae"] = 15.0  # worse than old
    result = criteria(worlds)
    assert result["predictions"]["D2_all_non_negative"] is False


def test_d5_is_red_capable():
    """Strict improvement that only comes from abstention must fail D5."""
    worlds = _uniform_worlds(10.0, 10.0, None, True, [6.0])
    worlds["c3_affine_world"]["RECEIVER"]["mae"] = 0.0  # improvement, but abstained
    result = criteria(worlds)
    assert result["predictions"]["D5_active_improvement"] is False


def test_d4_is_red_capable():
    """A receiver that spends two probes must fail the budget check."""
    worlds = _uniform_worlds(10.0, 10.0, "affine", False, [6.0, 5.0])
    result = criteria(worlds)
    assert result["predictions"]["D4_budget_info_matched"] is False