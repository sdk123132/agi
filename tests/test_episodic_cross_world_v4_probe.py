from pathlib import Path


CHECKPOINT = Path(__file__).parents[1] / "results" / "phase2_checkpoint_v1" / "phase2_start.json"


def test_transfer_gate_requires_training_world_references_not_only_target_recall():
    from scripts.episodic_cross_world_v4_probe import transfer_engagement_gate_v4

    base = {"training_lives_with_damage": 1, "A0_total_damage_events": 1, "A1_total_vetoes": 1}
    assert transfer_engagement_gate_v4({**base, "A1_total_transfer_vetoes": 1}) is True
    assert transfer_engagement_gate_v4({**base, "A1_total_transfer_vetoes": 0}) is False


def test_v4_life_uses_projector_and_continuous_clock(tmp_path):
    from scripts.episodic_cross_world_v4_probe import run_life_v4

    result = run_life_v4(CHECKPOINT, "A1", 660000, 661000, 6, tmp_path)

    assert result["projector_version"] == "episodic-projector-v4"
    assert result["life_step_offset"] == result["training_steps"]
    assert result["transfer_vetoes"] <= result["vetoes"]
    assert result["target_only_vetoes"] == result["vetoes"] - result["transfer_vetoes"]
    assert result["memory_chain_verified"]
    assert result["replayed"]
