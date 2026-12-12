from conditional_receiver.experiment_c2 import (
    C2_WORLDS,
    build_result,
    criteria,
    evaluate_world,
)
from conditional_receiver.packet import source_packet


def test_c2_result_passes_experiment_checks():
    payload = build_result()
    assert payload["core_pass"] is True
    assert all(payload["predictions"].values())
    assert payload["active_worlds"] == 2


def test_affine_neg_receiver_beats_old_with_legal_probe():
    world = evaluate_world(source_packet(), "affine_neg_world")
    assert world["RECEIVER"]["chosen"] == "affine"
    assert world["RECEIVER"]["probes"] == [6.0]
    assert world["RECEIVER"]["mae"] == 0.0
    assert world["OLD"]["mae"] == 10.0


def test_quadratic_shift_receiver_beats_naive_negative_channel():
    world = evaluate_world(source_packet(), "quadratic_shift_world")
    assert world["RECEIVER"]["chosen"] == "quadratic_unit"
    assert world["RECEIVER"]["mae"] == 0.0
    # Naive inheritance is the negative-transfer channel on this world.
    assert world["NAIVE"]["mae"] == 10.0


def test_offset_world_abstains_after_resolving_probe():
    world = evaluate_world(source_packet(), "offset_world")
    assert world["RECEIVER"]["abstained"] is True
    assert world["RECEIVER"]["chosen"] is None
    assert world["RECEIVER"]["probes"] == [6.0]
    assert world["RECEIVER"]["mae"] == world["OLD"]["mae"]


def test_c2_worlds_are_the_frozen_three():
    assert C2_WORLDS == ("affine_neg_world", "quadratic_shift_world", "offset_world")


# --- Red-capable contract tests for B1/B2/B3 --------------------------------
# These fail against a vacuous criteria implementation that always returns True.

def _fake_world(mae_old, mae_recv, chosen, abstained, probes):
    public = [[0.0, 0.0], [1.0, 0.0]]
    recv_obs = public + ([[2.0, 0.0]] if probes else [])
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


def test_b1_flags_receiver_worse_than_old():
    worlds = {
        "affine_neg_world": _fake_world(0.0, 5.0, "affine", False, [6.0]),
        "quadratic_shift_world": _fake_world(0.0, 0.0, "quadratic_unit", False, [6.0]),
        "offset_world": _fake_world(10.0, 10.0, None, True, [6.0]),
    }
    result = criteria(worlds)
    assert result["predictions"]["B1_receiver_not_worse"] is False


def test_b2_flags_abstain_only_masquerade():
    worlds = {
        "affine_neg_world": _fake_world(10.0, 10.0, None, True, [6.0]),
        "quadratic_shift_world": _fake_world(10.0, 10.0, None, True, [6.0]),
        "offset_world": _fake_world(10.0, 10.0, None, True, [6.0]),
    }
    result = criteria(worlds)
    assert result["predictions"]["B2_active_selection"] is False


def test_b3_flags_receiver_over_budget():
    worlds = {
        "affine_neg_world": _fake_world(10.0, 10.0, None, True, [6.0, 5.0]),
        "quadratic_shift_world": _fake_world(10.0, 10.0, None, True, [6.0]),
        "offset_world": _fake_world(10.0, 10.0, None, True, [6.0]),
    }
    result = criteria(worlds)
    assert result["predictions"]["B3_budget_info_matched"] is False