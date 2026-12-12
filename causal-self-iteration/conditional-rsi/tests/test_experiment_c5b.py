"""Contract tests for C5b B1 (piecewise_switch_v1)."""
from conditional_receiver.c5b_design import (
    C5B_WORLD_ORDER,
    NEW_CANDIDATE,
    PUBLIC_X,
    THRESHOLDS,
    assemble_payload,
    collect_world,
    fit_piecewise,
    make_design_world,
    piecewise_variants,
)
from conditional_receiver.experiment_c5b import build_result
from conditional_receiver.experiment_c5b_replication import replicate

EXPECTED = {
    "c5b_b1_stepdown_world": {
        "OLD_old": 7.0, "NAIVE_old": 3.0, "RECEIVER_old": 3.0,
        "OLD_new": 7.0, "NAIVE_new": 3.0, "RECEIVER_new": 3.0,
    },
    "c5b_b1_stepup_world": {
        "OLD_old": 9.25, "NAIVE_old": 0.75, "RECEIVER_old": 9.25,
        "OLD_new": 9.25, "NAIVE_new": 0.75, "RECEIVER_new": 9.25,
    },
    "c5b_b1_plateau_world": {
        "OLD_old": 10.5, "NAIVE_old": 0.5, "RECEIVER_old": 10.5,
        "OLD_new": 10.5, "NAIVE_new": 0.5, "RECEIVER_new": 10.5,
    },
}


def test_b1_six_column_readout_matches_frozen_table():
    payload = build_result()
    for name in C5B_WORLD_ORDER:
        for column, expected in EXPECTED[name].items():
            assert payload["worlds"][name][column]["mae"] == expected, (name, column)


def test_b1_expected_no_gain_with_ambiguous_variant_set():
    payload = build_result()
    assert payload["verdict"] == "C5B_NO_GAIN"
    assert payload["sub_reason"] == "AMBIGUOUS_VARIANT_SET"
    assert payload["prediction_match"] is True
    assert payload["apparatus_ok"] is True
    assert payload["total_gain"] == 0.0


def test_b1_predictions_all_true():
    payload = build_result()
    assert all(payload["predictions"].values())
    assert payload["predictions"]["D7_representation_not_rename"] is True


def test_b1_receiver_new_never_beats_receiver_old():
    payload = build_result()
    for name in C5B_WORLD_ORDER:
        old = payload["worlds"][name]["RECEIVER_old"]["mae"]
        new = payload["worlds"][name]["RECEIVER_new"]["mae"]
        assert new == old


def test_b1_piecewise_is_not_a_rename():
    payload = build_result()
    # The new candidate must produce a variant whose X_AUDIT predictions differ
    # from every old fit; otherwise the branch would be REPRESENTATION_LABEL_ONLY.
    assert payload["predictions"]["D7_representation_not_rename"] is True
    assert NEW_CANDIDATE == "piecewise_switch_v1"


def test_b1_piecewise_infeasible_on_public_points_only():
    for name in C5B_WORLD_ORDER:
        world = make_design_world(name)
        assert piecewise_variants(world.public_points) == ()


def test_b1_budget_is_one_probe_per_arm():
    payload = build_result()
    for name in C5B_WORLD_ORDER:
        for column in EXPECTED[name]:
            assert len(payload["worlds"][name][column]["probes"]) <= 1
        assert len(payload["worlds"][name]["RECEIVER_new"]["probes"]) <= len(
            payload["worlds"][name]["RECEIVER_old"]["probes"]
        )


def test_b1_deterministic_collector():
    a = {name: collect_world(name) for name in C5B_WORLD_ORDER}
    b = {name: collect_world(name) for name in C5B_WORLD_ORDER}
    assert assemble_payload(a) == assemble_payload(b)


def test_b1_replication_matches_primary_payload():
    assert replicate() == build_result()


def test_b1_thresholds_are_the_frozen_grid():
    assert THRESHOLDS == (2.0, 3.0, 4.0, 5.0, 6.0)
    assert PUBLIC_X == (0.0, 1.0)


def test_b1_all_four_variants_are_feasible_after_probe():
    for name in C5B_WORLD_ORDER:
        world = make_design_world(name)
        observations = world.public_points + ((6.0, world.query(6.0)),)
        variants = piecewise_variants(observations)
        assert {v.threshold for v in variants} == {2.0, 3.0, 4.0, 5.0}
        assert all(v.residual == 0.0 for v in variants)
        # t=6 has no right-side observation and must stay inadmissible.
        assert fit_piecewise(observations, 6.0) is None