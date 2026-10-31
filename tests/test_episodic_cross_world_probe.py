from pathlib import Path


CHECKPOINT = Path(__file__).parents[1] / "results" / "phase2_checkpoint_v1" / "phase2_start.json"


def test_transfer_engagement_requires_old_damage_and_new_recall():
    from scripts.episodic_cross_world_probe import transfer_engagement_gate

    assert transfer_engagement_gate({"training_lives_with_damage": 1, "A0_total_damage_events": 1, "A1_total_vetoes": 1}) is True
    assert transfer_engagement_gate({"training_lives_with_damage": 0, "A0_total_damage_events": 1, "A1_total_vetoes": 1}) is False
    assert transfer_engagement_gate({"training_lives_with_damage": 1, "A0_total_damage_events": 0, "A1_total_vetoes": 1}) is False
    assert transfer_engagement_gate({"training_lives_with_damage": 1, "A0_total_damage_events": 1, "A1_total_vetoes": 0}) is False


def test_training_is_identical_and_only_the_target_arm_uses_recall(tmp_path):
    from scripts.episodic_cross_world_probe import run_life

    a0 = run_life(CHECKPOINT, "A0", 640000, 641000, 6, tmp_path)
    a1 = run_life(CHECKPOINT, "A1", 640000, 641000, 6, tmp_path)
    assert a0["training_steps"] == a1["training_steps"]
    assert a0["training_damage_events"] == a1["training_damage_events"]
    assert a0["training_resources_consumed"] == a1["training_resources_consumed"]
    assert a0["training_action_sequence"] == a1["training_action_sequence"]
    assert a0["training_vetoes"] == a1["training_vetoes"] == 0
    assert a0["vetoes"] == 0
    assert a1["recall_scope"] == "life"
    assert a1["counterevidence"] is True
    assert a1["min_damage_support"] == 2
    assert a0["training_world_seed"] != a0["seed"]


def test_target_metrics_do_not_include_training_steps(tmp_path):
    from scripts.episodic_cross_world_probe import run_life

    result = run_life(CHECKPOINT, "A0", 640000, 641000, 6, tmp_path)
    assert result["steps"] <= 6
    assert result["training_steps"] <= 6
    assert result["damage_events"] <= result["steps"]
