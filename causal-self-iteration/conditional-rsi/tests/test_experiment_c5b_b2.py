"""Contract tests for C5b B2 rational branch."""
from conditional_receiver.c5b_b2_design import (
    C5B_B2_WORLD_ORDER,
    NEW_CANDIDATE,
    fit_rational,
    make_design_world,
)
from conditional_receiver.experiment_c5b_b2 import build_result
from conditional_receiver.experiment_c5b_b2_replication import replicate

EXPECTED = {
    "c5b_b2_hyperbola_world": (11.975, 0.0),
    "c5b_b2_decay_world": (9.0125, 0.0),
    "c5b_b2_shift_world": (12.9625, 0.0),
}


def test_b2_new_candidate_name():
    assert NEW_CANDIDATE == "rational_linear_v1"


def test_b2_frozen_readout():
    payload = build_result()
    for name, (old, new) in EXPECTED.items():
        assert payload["worlds"][name]["RECEIVER_old"]["mae"] == old
        assert payload["worlds"][name]["RECEIVER_new"]["mae"] == new


def test_b2_verdict_and_d7():
    payload = build_result()
    assert payload["verdict"] == "C5B_BRANCH_PASS_SCOPED"
    assert payload["gain_pass"] is True
    assert payload["total_gain"] == 33.95
    assert payload["predictions"]["D7_representation_not_rename"] is True


def test_b2_all_predictions_true():
    payload = build_result()
    assert all(payload["predictions"].values())


def test_b2_probe_budget():
    payload = build_result()
    for name in C5B_B2_WORLD_ORDER:
        assert len(payload["worlds"][name]["RECEIVER_new"]["probes"]) <= 1
        assert len(payload["worlds"][name]["RECEIVER_old"]["probes"]) <= 1


def test_b2_replication_identical():
    assert replicate() == build_result()


def test_b2_rational_fits_its_worlds_exactly():
    for name in C5B_B2_WORLD_ORDER:
        world = make_design_world(name)
        fit = fit_rational(world.public_points)
        assert fit is not None
        assert all(abs(fit.predict(x) - y) < 1e-9 for x, y in world.public_points)