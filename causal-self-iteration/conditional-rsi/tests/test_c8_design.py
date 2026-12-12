"""Contract tests for C8: three representations derived from C7-2 failure shapes.

Frozen reference: docs/0037.  Three branches E1/E2/E3, three unseen worlds
each, six columns, then C8-2 cross matrix and unified out-of-family audit.
"""
import pytest

from conditional_receiver.c8_design import (
    BRANCHES,
    EXPECTED_GAIN,
    fit_variant,
    make_world,
    new_consistent,
)
from conditional_receiver.experiment_c8 import build_result
from conditional_receiver.experiment_c8_replication import replicate
from conditional_receiver.experiment_c8_out_of_family import audit

# (RECEIVER_old MAE, RECEIVER_new MAE) per world, frozen analytical prediction.
EXPECTED = {
    "E1": {
        "c8_e1_decay_world": (3.6751702986348715, 0.0),
        "c8_e1_growth_world": (4.86646631176396, 0.0),
        "c8_e1_fast_world": (2.561754661454186, 0.0),
    },
    "E2": {
        "c8_e2_sqrt2_world": (10.387633325442886, 0.0),
        "c8_e2_sqrt1_world": (9.481981995485693, 0.0),
        "c8_e2_sqrt3_world": (10.389816826163107, 0.0),
    },
    "E3": {
        "c8_e3_pole2_world": (9.726785714285715, 0.0),
        "c8_e3_pole3_world": (9.064285714285715, 0.0),
        "c8_e3_pole4_world": (9.692956349206348, 0.0),
    },
}


def test_c8_candidate_names():
    payload = build_result()
    assert payload["branches"]["E1"]["new_candidate"] == "exp_basis_v1"
    assert payload["branches"]["E2"]["new_candidate"] == "sqrt_basis_v1"
    assert payload["branches"]["E3"]["new_candidate"] == "pole_shift_v1"


def test_c8_frozen_readout():
    payload = build_result()
    for branch, worlds in EXPECTED.items():
        for name, (old, new) in worlds.items():
            block = payload["branches"][branch]["worlds"][name]
            assert block["RECEIVER_old"]["mae"] == pytest.approx(old, abs=1e-9)
            assert block["RECEIVER_new"]["mae"] == pytest.approx(new, abs=1e-9)


def test_c8_branch_verdicts_and_gains():
    payload = build_result()
    for branch in BRANCHES:
        block = payload["branches"][branch]
        assert block["verdict"] == "C8_BRANCH_PASS_SCOPED"
        assert block["branch_pass"] is True
        assert block["total_gain"] == pytest.approx(EXPECTED_GAIN[branch], abs=1e-9)


def test_c8_all_predictions_true():
    payload = build_result()
    for branch in BRANCHES:
        assert all(payload["branches"][branch]["predictions"].values())


def test_c8_probe_budget():
    payload = build_result()
    for branch in BRANCHES:
        for name in payload["branches"][branch]["world_order"]:
            block = payload["branches"][branch]["worlds"][name]
            for column in payload["branches"][branch]["columns"]:
                assert len(block[column]["probes"]) <= 1
            assert len(block["RECEIVER_new"]["probes"]) <= len(block["RECEIVER_old"]["probes"])


def test_c8_replication_identical():
    assert replicate() == build_result()


def test_c8_new_fits_its_worlds_exactly():
    payload = build_result()
    for branch in BRANCHES:
        for name in payload["branches"][branch]["world_order"]:
            world = make_world(branch, name)
            feasible = new_consistent(branch, world.public_points)
            assert len(feasible) >= 1
            # all feasible variants are exact on the public points
            for fit in feasible:
                assert all(abs(fit.predict(x) - y) < 1e-9 for x, y in world.public_points)


def test_c8_old_new_identities():
    # OLD_new == OLD_old and NAIVE_new == NAIVE_old by construction.
    payload = build_result()
    for branch in BRANCHES:
        for name in payload["branches"][branch]["world_order"]:
            block = payload["branches"][branch]["worlds"][name]
            assert block["OLD_new"]["mae"] == pytest.approx(block["OLD_old"]["mae"], abs=1e-12)
            assert block["NAIVE_new"]["mae"] == pytest.approx(block["NAIVE_old"]["mae"], abs=1e-12)


def test_c8_out_of_family_bounded_and_deterministic():
    first = audit()
    second = audit()
    assert first == second
    assert first["verdict"] == "C8_GENERALIZATION_BOUNDED"


def test_c8_cross_matrix_no_regression():
    report = audit()
    for branch, rows in report["cross_matrix"].items():
        for target_world, item in rows.items():
            # RECEIVER-new must not be worse than RECEIVER-old beyond TOL
            assert item["gain"] >= -1e-9
