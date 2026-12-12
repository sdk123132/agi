"""Contract tests for C7 (rational_quad_v1)."""
import pytest

from conditional_receiver.c7_design import (
    C7_WORLD_ORDER,
    NEW_CANDIDATE,
    fit_rational_quad,
    make_design_world,
)
from conditional_receiver.experiment_c7 import build_result
from conditional_receiver.experiment_c7_replication import replicate

EXPECTED = {
    "c7_quad_ratio_a": (8.025, 0.0),
    "c7_quad_ratio_b": (6.05, 0.0),
    "c7_quad_ratio_c": (8.025, 0.0),
}


def test_c7_new_candidate_name():
    assert NEW_CANDIDATE == "rational_quad_v1"


def test_c7_frozen_readout():
    payload = build_result()
    for name, (old, new) in EXPECTED.items():
        assert payload["worlds"][name]["RECEIVER_old"]["mae"] == pytest.approx(old, abs=1e-12)
        assert payload["worlds"][name]["RECEIVER_new"]["mae"] == pytest.approx(new, abs=1e-12)


def test_c7_verdict_and_d7():
    payload = build_result()
    assert payload["verdict"] == "C7_REPRESENTATION_PASS_SCOPED"
    assert payload["gain_pass"] is True
    assert payload["total_gain"] == pytest.approx(22.1, abs=1e-12)
    assert payload["predictions"]["D7_representation_not_rename"] is True


def test_c7_all_predictions_true():
    payload = build_result()
    assert all(payload["predictions"].values())


def test_c7_probe_budget():
    payload = build_result()
    for name in C7_WORLD_ORDER:
        assert len(payload["worlds"][name]["RECEIVER_new"]["probes"]) <= 1
        assert len(payload["worlds"][name]["RECEIVER_old"]["probes"]) <= 1


def test_c7_replication_identical():
    assert replicate() == build_result()


def test_c7_new_fits_its_worlds_exactly():
    for name in C7_WORLD_ORDER:
        world = make_design_world(name)
        fit = fit_rational_quad(world.public_points)
        assert fit is not None
        assert all(abs(fit.predict(x) - y) < 1e-9 for x, y in world.public_points)


def test_c7_naive_outperforms_old_receiver():
    payload = build_result()
    for name in C7_WORLD_ORDER:
        assert payload["worlds"][name]["NAIVE_new"]["mae"] < payload["worlds"][name]["RECEIVER_old"]["mae"]