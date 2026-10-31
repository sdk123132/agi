import json

import pytest

from viability_agi.environment import Action
from viability_agi.event_log import JsonlEventLog


def test_damage_events_are_counted_per_hundred_steps(tmp_path):
    from scripts.episodic_action_probe import damage_events_per_hundred

    path = tmp_path / "episode.jsonl"
    log = JsonlEventLog(path)
    log.append("reset", 0, {"observation": {"integrity": 60.0}})
    for step, integrity in enumerate((48.0, 48.0, 36.0, 36.0), start=1):
        log.append("step", step, {"action": Action.rest().to_dict(), "observation": {"integrity": integrity}})
    assert damage_events_per_hundred(log.read()) == 50.0


def test_paired_bootstrap_ci_is_deterministic_and_ordered():
    from scripts.episodic_action_probe import paired_bootstrap_ci

    first = paired_bootstrap_ci([1.0, 0.0, 2.0, -1.0], resamples=1000)
    second = paired_bootstrap_ci([1.0, 0.0, 2.0, -1.0], resamples=1000)
    assert first == second
    assert first[0] <= first[1]


def test_probe_refuses_a_non_empty_output_directory(tmp_path, monkeypatch):
    from scripts import episodic_action_probe

    out = tmp_path / "occupied"
    out.mkdir()
    (out / "leftover").write_text("x", encoding="utf-8")
    monkeypatch.setattr(episodic_action_probe.sys, "argv", ["probe", "--out", str(out)])
    with pytest.raises(SystemExit, match="non-empty directory"):
        episodic_action_probe.main()


def test_required_worlds_uses_pilot_variance_without_mental_arithmetic():
    from scripts.episodic_action_probe import required_worlds

    assert required_worlds(0.2, 0.1, maximum=240) == 32
    assert required_worlds(0.0, 0.1, maximum=240) == 240
