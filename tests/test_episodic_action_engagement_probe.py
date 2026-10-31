from pathlib import Path
import subprocess
import sys

from viability_agi.environment import Action
from viability_agi.event_log import JsonlEventLog


CHECKPOINT = Path(__file__).parents[1] / "results" / "phase2_checkpoint_v1" / "phase2_start.json"


def test_probe_controller_disables_only_the_geometric_hazard_verdict():
    from scripts.episodic_action_engagement_probe import WithoutGeometricHazardVeto

    agent = WithoutGeometricHazardVeto.__new__(WithoutGeometricHazardVeto)
    assert agent._lands_in_danger(None, 0) is False


def test_probe_checkpoint_loads_into_the_ablation_controller():
    from scripts.episodic_action_engagement_probe import WithoutGeometricHazardVeto, load_probe_agent

    agent = load_probe_agent(CHECKPOINT)
    assert isinstance(agent, WithoutGeometricHazardVeto)
    assert agent.episodic_action_memory is None
    assert agent._learning_enabled is False


def test_engagement_gate_requires_damage_and_recall_vetoes():
    from scripts.episodic_action_engagement_probe import engagement_gate

    assert engagement_gate({"A0_total_damage_events": 1, "A1_total_vetoes": 1}) is True
    assert engagement_gate({"A0_total_damage_events": 0, "A1_total_vetoes": 1}) is False
    assert engagement_gate({"A0_total_damage_events": 1, "A1_total_vetoes": 0}) is False


def test_damage_event_count_preserves_the_unscaled_participation_numerator(tmp_path):
    from scripts.episodic_action_engagement_probe import damage_event_count

    log = JsonlEventLog(tmp_path / "episode.jsonl")
    log.append("reset", 0, {"observation": {"integrity": 60.0}})
    for step, integrity in enumerate((48.0, 48.0, 36.0, 36.0), start=1):
        log.append("step", step, {"action": Action.rest().to_dict(), "observation": {"integrity": integrity}})
    assert damage_event_count(log.read()) == 2


def test_probe_cli_imports_from_a_direct_script_invocation():
    script = Path(__file__).parents[1] / "scripts" / "episodic_action_engagement_probe.py"
    result = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "damage-engagement" in result.stdout
