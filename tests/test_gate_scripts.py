import sys

import pytest

from scripts import replay_event_log, run_all_gates
from viability_agi.event_log import JsonlEventLog


def test_gate_runner_decodes_utf8_subprocess_output_on_windows():
    ok, output = run_all_gates.run(
        "utf8",
        [
            sys.executable,
            "-c",
            "import sys;sys.stdout.buffer.write('—'.encode('utf-8'))",
        ],
    )

    assert ok
    assert output == "—"


def test_step_a_audit_refuses_any_non_empty_output_directory(tmp_path, monkeypatch):
    """docs/17 §13.4-4: a leftover file is enough to refuse, not just the two we write."""
    from scripts import phase2_step_a_audit

    for leftover in ("summary.json", "unrelated_note.txt", "nested"):
        out = tmp_path / leftover.replace(".", "_")
        out.mkdir()
        if leftover == "nested":
            (out / "child").mkdir()
        else:
            (out / leftover).write_text("x", encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["phase2_step_a_audit.py", "--out", str(out)])

        with pytest.raises(SystemExit, match="non-empty directory"):
            phase2_step_a_audit.main()


def test_replay_cli_rejects_audit_only_input(tmp_path, monkeypatch):
    path = tmp_path / "candidate_model_updates.jsonl"
    JsonlEventLog(path).append("model_update", 0, {"update": 1})
    monkeypatch.setattr(sys, "argv", ["replay_event_log.py", str(path)])

    assert replay_event_log.main() == 1


def test_extra_replay_discovers_nested_episode_logs(tmp_path, monkeypatch):
    nested = tmp_path / "frozen" / "logs" / "clean"
    nested.mkdir(parents=True)
    episode = nested / "candidate-seed0.jsonl"
    episode.touch()
    calls = []

    def fake_run(label, args, tail=2):
        calls.append((label, args))
        return True, ""

    monkeypatch.setattr(run_all_gates, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(run_all_gates, "run", fake_run)
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_all_gates.py", "--skip-replay", "--replay-extra", "frozen"],
    )

    assert run_all_gates.main() == 0
    extra_calls = [
        (label, args) for label, args in calls if label.startswith("replay frozen")
    ]
    assert len(extra_calls) == 1
    label, args = extra_calls[0]
    assert label == "replay frozen (1 logs)"
    assert args[-1] == str(tmp_path / "frozen")


def test_extra_replay_rejects_a_directory_without_logs(tmp_path, monkeypatch):
    (tmp_path / "empty").mkdir()
    monkeypatch.setattr(run_all_gates, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(run_all_gates, "run", lambda *args, **kwargs: (True, ""))
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_all_gates.py", "--skip-replay", "--replay-extra", "empty"],
    )

    assert run_all_gates.main() == 1
