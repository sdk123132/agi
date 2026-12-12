from conditional_receiver.c5_design import GENERATIONS, criteria_c5, predict_c5
from conditional_receiver.experiment_c5 import build_result
from conditional_receiver.experiment_c5_replication import replicate


def test_c5_frozen_generation_readout():
    design = predict_c5()
    offset = design["worlds"]["c5_offset_world"]
    assert offset["G0"]["mae"] == 10.0
    assert offset["G1"]["mae"] == 0.0
    assert offset["G2"]["mae"] == 0.0
    assert offset["G3"]["mae"] == 0.0
    assert design["worlds"]["c5_affine_world"]["G3"]["mae"] == 0.0
    assert design["worlds"]["c5_quadratic_world"]["G3"]["mae"] == 0.0


def test_c5_saturates_after_g1():
    payload = build_result()
    assert payload["core_pass"] is True
    assert payload["verdict"] == "C5_SATURATED_AFTER_G1"
    assert payload["prediction_match"] is True
    assert payload["further_gain"] is False
    assert payload["regression"] is False
    assert payload["predictions"] == {
        "D1_budget_info_matched": True,
        "D2_g1_improves_over_g0": True,
        "D3_g2_not_worse_than_g1": True,
        "D4_g3_not_worse_than_g2": True,
        "D5_saturated_after_g1": True,
    }


def test_c5_replication_matches_base_payload():
    assert replicate() == build_result()


def test_c5_generation_packets_use_same_budget():
    design = predict_c5()
    budgets = {design["packets"][g]["probe_budget"] for g in GENERATIONS}
    assert budgets == {1}