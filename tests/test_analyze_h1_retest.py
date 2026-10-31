"""Unit tests for the H1-retest analysis script (docs/32 §3).

All logic paths are exercised on constructed fixtures and tiny real episode
logs — no registered artifact is read, no torch is needed (the script only
consumes summaries/logs and imports the registered statistics helpers).
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import pytest

from scripts import analyze_h1_retest as analysis
from viability_agi.environment import Action, ActionType, ViabilityEnv
from viability_agi.episode import make_world, run_episode
from viability_agi.event_log import JsonlEventLog
from viability_agi.perturbations import perturbed_world

DOCS19 = analysis.DOCS19_A_PRIME_MEANS
SIX = analysis.SIX_FAMILIES
ALL = analysis.ALL_CONDITIONS


class RestController:
    """A minimal Controller: rests forever, survives the horizon."""

    name = "reflex"
    version = "stub-1"

    def reset(self) -> None:
        return None

    def act(self, observation) -> Action:
        return Action(ActionType.REST, 0.0, 0.0)


def frozen_summary(steps_by_condition: dict[str, list[float]]) -> dict:
    return {
        "protocol": {"preregistration": "mock"},
        "raw": {
            condition: {"reflex": {"steps": list(steps)}}
            for condition, steps in steps_by_condition.items()
        },
    }


def registered_style_steps(seed_offsets: dict[str, float] | None = None) -> dict[str, list[float]]:
    """80 steps per condition whose means sit exactly on the docs/19 column."""
    steps = {}
    for condition in ALL:
        value = DOCS19[condition] + (seed_offsets or {}).get(condition, 0.0)
        steps[condition] = [value] * analysis.N_PER_CONDITION
    return steps


def write_frozen_summary(path: Path, steps_by_condition: dict[str, list[float]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(frozen_summary(steps_by_condition), ensure_ascii=False), encoding="utf-8"
    )
    return path


def fake_log(path: Path, step_count: int) -> None:
    lines = [{"event_type": "reset", "step": 0}]
    lines.extend({"event_type": "step", "step": index + 1} for index in range(step_count))
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n", encoding="utf-8")


def real_log(path: Path, seed: int, horizon: int = 10, perturbation: str | None = None) -> int:
    """A genuine replayable episode log written by run_episode."""
    log = JsonlEventLog(path, agent_id=f"stub-{seed}")
    config = make_world(seed) if perturbation is None else perturbed_world(perturbation, seed)
    result = run_episode(
        ViabilityEnv(config),
        RestController(),
        horizon,
        log,
        perturbation=perturbation,
    )
    return int(result.steps)


def all_condition_spot_logs(logs_root: Path, horizon: int = 10) -> dict[str, tuple[int, int]]:
    """First/last-seed reflex logs for every condition, exactly where the
    spot check looks for them; returns the real per-seed step counts."""
    real_steps = {}
    for condition in analysis.ALL_CONDITIONS:
        directory = logs_root / condition
        directory.mkdir(parents=True, exist_ok=True)
        first_seed = analysis.SEED_BANDS[condition][0]
        last_seed = analysis.SEED_BANDS[condition][-1]
        first_steps = real_log(
            directory / f"reflex-seed{first_seed}.jsonl", seed=first_seed, horizon=horizon,
            perturbation=None if condition == "clean" else condition,
        )
        last_steps = real_log(
            directory / f"reflex-seed{last_seed}.jsonl", seed=last_seed, horizon=horizon,
            perturbation=None if condition == "clean" else condition,
        )
        real_steps[condition] = (first_steps, last_steps)
    return real_steps


# -- assertion 1: A' registration ---------------------------------------------


def test_a_prime_assertion_accepts_the_registered_column(tmp_path):
    a_prime = analysis.load_a_prime(write_frozen_summary(tmp_path / "summary.json", registered_style_steps()))
    report, failures = analysis.assert_a_prime_registration(a_prime)

    assert failures == []
    assert report["clean"]["mean_full_precision"] == pytest.approx(180.1)
    assert report["clean"]["length_ok"] and report["clean"]["mean_ok"]


def test_a_prime_assertion_pins_the_rounding_tolerance_boundary(tmp_path):
    """p_scarcity's frozen mean is exactly 0.05 away from its docs/19 display
    value — the tolerance must accept that boundary, not round it away."""
    steps = registered_style_steps({"p_scarcity": 0.05})
    a_prime = analysis.load_a_prime(write_frozen_summary(tmp_path / "summary.json", steps))

    report, failures = analysis.assert_a_prime_registration(a_prime)

    assert failures == []
    assert report["p_scarcity"]["deviation"] == pytest.approx(0.05)


def test_a_prime_assertion_rejects_shifted_means_and_short_lists(tmp_path):
    steps = registered_style_steps({"p_hazard": 0.4})
    steps["clean"] = steps["clean"][:-1]
    a_prime = analysis.load_a_prime(write_frozen_summary(tmp_path / "summary.json", steps))

    _, failures = analysis.assert_a_prime_registration(a_prime)

    assert any("p_hazard" in failure and "deviates" in failure for failure in failures)
    assert any("clean" in failure and "length" in failure for failure in failures)


# -- assertion 2: first/last-seed replay spot check ---------------------------


def test_spot_replay_pins_ascending_seed_order_with_real_logs(tmp_path):
    logs = tmp_path / "logs"
    real_steps = all_condition_spot_logs(logs, horizon=12)

    steps = registered_style_steps()
    for condition, (first_steps, last_steps) in real_steps.items():
        steps[condition][0] = float(first_steps)
        steps[condition][-1] = float(last_steps)

    report, failures = analysis.spot_replay_a_prime(steps, logs)

    assert failures == []
    assert report["clean"]["spots"]["0"]["rebuilt_steps"] == real_steps["clean"][0]
    assert report["clean"]["spots"]["79"]["rebuilt_steps"] == real_steps["clean"][1]


def test_spot_replay_detects_a_swapped_list_order(tmp_path):
    """If the frozen list were not seed-ascending, the rebuilt first-seed steps
    would not match list position 0 — the assertion must catch exactly that."""
    logs = tmp_path / "logs"
    real_steps = all_condition_spot_logs(logs, horizon=12)

    steps = registered_style_steps()
    steps["clean"][0] = float(real_steps["clean"][0] + 1)  # off-by-one at position 0

    _, failures = analysis.spot_replay_a_prime(steps, logs)

    assert any("seed 0" in failure and "position 0" in failure for failure in failures)


# -- assertion 3 + per-seed loading: C arm -------------------------------------


def c_arm_dir(directory: Path, steps_by_condition: dict[str, dict[int, int]], **protocol_overrides) -> Path:
    """An eval directory in neural_eval's layout: one log per (condition,
    seed) plus a summary whose aggregates are recomputed from those logs."""
    directory.mkdir(parents=True, exist_ok=True)
    tmp_path = directory
    summary = {
        "protocol": {
            "checkpoint": "results/neural_train_mlp_v5/life.json",
            "n_per_condition": protocol_overrides.get("n_per_condition", analysis.N_PER_CONDITION),
            "horizon": protocol_overrides.get("horizon", analysis.REGISTERED_HORIZON),
            "seed_offset": protocol_overrides.get("seed_offset", 0),
            "policy": protocol_overrides.get("policy", "constraint"),
            "core": "mlp",
        },
        "model_signature": protocol_overrides.get("model_signature", "sig"),
        "model_signature_end": protocol_overrides.get("model_signature_end", "sig"),
        "conditions": [],
    }
    for condition, per_seed in steps_by_condition.items():
        for seed, count in per_seed.items():
            fake_log(tmp_path / f"{condition}_{seed}.jsonl", count)
        seeds = sorted(per_seed)
        summary["conditions"].append(
            {
                "condition": condition,
                "episodes": len(seeds),
                "mean_steps": round(statistics.fmean([per_seed[seed] for seed in seeds]), 3),
            }
        )
    (tmp_path / "summary.json").write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def constant_arm(condition: str, value: float) -> dict[int, int]:
    n = analysis.N_PER_CONDITION
    return {seed: int(value) for seed in (list(range(n)) if condition == "clean" else list(analysis.SEED_BANDS[condition]))}


def test_load_arm_steps_reads_per_seed_lives_and_crosschecks_means(tmp_path):
    steps = {condition: constant_arm(condition, DOCS19[condition] + 10) for condition in ALL}
    c_dir = c_arm_dir(tmp_path, steps)

    loaded, summary, failures = analysis.load_arm_steps(c_dir, arm_label="C")

    assert failures == []
    band = analysis.SEED_BANDS["p_dynamics"]
    assert loaded["p_dynamics"][band[0]] == int(DOCS19["p_dynamics"] + 10)
    assert summary["protocol"]["policy"] == "constraint"


def test_load_arm_steps_refuses_dev_protocol_and_summary_mismatch(tmp_path):
    # a dev-shaped directory (nonzero offset, n=4) is refused outright
    dev_steps = {}
    for condition in ALL:
        seeds = list(range(4)) if condition == "clean" else list(analysis.SEED_BANDS[condition])[:4]
        dev_steps[condition] = {seed: int(DOCS19[condition] + 10) for seed in seeds}
    dev_dir = c_arm_dir(tmp_path / "dev", dev_steps, seed_offset=600000, n_per_condition=4)

    _, _, failures = analysis.load_arm_steps(dev_dir, arm_label="C")

    assert any("seed_offset" in failure for failure in failures)
    assert any("n_per_condition" in failure for failure in failures)

    # a summary whose aggregates disagree with its own logs
    steps = {condition: constant_arm(condition, DOCS19[condition] + 10) for condition in ALL}
    tampered = c_arm_dir(tmp_path / "tampered", steps)
    summary = json.loads((tampered / "summary.json").read_text(encoding="utf-8"))
    summary["conditions"][0]["mean_steps"] += 1.0
    (tampered / "summary.json").write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")

    _, _, failures = analysis.load_arm_steps(tampered, arm_label="C")

    assert any("recomputed mean" in failure for failure in failures)


def test_c_arm_assertion_replays_real_logs_and_detects_chain_tampering(tmp_path):
    c_dir = tmp_path / "c"
    c_dir.mkdir()
    real_log(c_dir / "clean_0.jsonl", seed=0, horizon=10)
    real_log(c_dir / "clean_1.jsonl", seed=1, horizon=10)
    summary = {
        "model_signature": "abc",
        "model_signature_end": "abc",
    }

    report, failures = analysis.assert_c_arm(c_dir, summary)

    assert failures == []
    assert report["all_pass"] and report["log_count"] == 2

    # tamper: rewrite one recorded step in place — the hash chain must fail
    log_path = c_dir / "clean_0.jsonl"
    lines = log_path.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[1])
    record["payload"]["observation"]["energy"] = 999.0
    lines[1] = json.dumps(record)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    report, failures = analysis.assert_c_arm(c_dir, summary)

    assert not report["all_pass"]
    assert any("clean_0.jsonl" in failure for failure in failures)

    # a drifting model signature is an assertion failure too
    _, failures = analysis.assert_c_arm(
        c_dir, {"model_signature": "abc", "model_signature_end": "xyz"}
    )

    assert any("model_signature" in failure for failure in failures)


# -- statistics: three states, criterion 1, conjunction ------------------------


def synth_arm(condition: str, values: list[float]) -> dict[int, int]:
    seeds = list(range(analysis.N_PER_CONDITION)) if condition == "clean" else list(analysis.SEED_BANDS[condition])
    return {seed: int(value) for seed, value in zip(seeds, values)}


def test_paired_family_analysis_three_states():
    n = analysis.N_PER_CONDITION
    seeds = list(range(n))
    other = {seed: 100 for seed in seeds}

    passing = analysis.paired_family_analysis(
        {seed: 110 for seed in seeds}, other, seeds, mean_other=100.0
    )
    failing = analysis.paired_family_analysis(
        {seed: 90 for seed in seeds}, other, seeds, mean_other=100.0
    )
    mixed_other = dict(other)
    crossing = analysis.paired_family_analysis(
        {seed: 100 + (10 if index % 2 == 0 else -10) for index, seed in enumerate(seeds)},
        mixed_other,
        seeds,
        mean_other=100.0,
    )

    assert passing["state"] == "pass" and passing["ci_low"] > 0
    assert passing["required_n_if_not_pass"] is None
    assert failing["state"] == "confirmed_failure" and failing["ci_high"] < 0
    assert crossing["state"] == "indeterminate"
    assert crossing["required_n_if_not_pass"] >= 2  # back-solved n is reported


def test_criterion_one_conjunction_and_min_family():
    n = analysis.N_PER_CONDITION
    seeds = list(range(n))
    other = {seed: 100 for seed in seeds}
    make = lambda value: analysis.paired_family_analysis(
        {seed: 100 + value for seed in seeds}, other, seeds, mean_other=100.0
    )

    all_pass = {name: make(10) for name in SIX}
    clean_ok = make(10)
    verdict = analysis.criterion_one(all_pass, clean_ok)
    assert verdict["verdict"] == "hit" and verdict["min_ci_low"] == pytest.approx(10.0)

    one_bad = {name: make(10) for name in SIX}
    one_bad["p_scarcity"] = make(-5)
    verdict = analysis.criterion_one(one_bad, clean_ok)
    assert verdict["verdict"] == "not_hit"
    assert verdict["min_ci_low_family"] == "p_scarcity"
    assert verdict["min_ci_low"] == pytest.approx(-5.0)


def test_h1_conjunction_is_a_miss_regardless_of_criterion_one():
    n = analysis.N_PER_CONDITION
    seeds = list(range(n))
    other = {seed: 100 for seed in seeds}
    all_pass = {
        name: analysis.paired_family_analysis({seed: 110 for seed in seeds}, other, seeds, 100.0)
        for name in SIX
    }
    conjunction = analysis.h1_conjunction(analysis.criterion_one(all_pass, all_pass["p_hazard"]))

    assert conjunction["criterion_1"] == "hit"
    assert conjunction["h1_final_verdict"] == "miss"  # criterion 2 is closed not-established
    assert analysis.CRITERION_2_CLOSURE["status"] == "not_established"
    assert analysis.CRITERION_2_CLOSURE["ci95_approx"][1] < 10.3  # CI upper < 20% effect


# -- end-to-end main() on mock directories ------------------------------------


def mock_retest_tree(tmp_path, family_diffs: dict[str, float], b1_diff: float | None = None):
    """A full mock retest: frozen A' summary + a C eval directory whose
    per-seed lives sit at A + family_diffs[condition]; optional B1 directory."""
    a_steps = registered_style_steps()
    frozen = write_frozen_summary(tmp_path / "frozen" / "summary.json", a_steps)

    c_steps = {}
    for condition in ALL:
        diff = family_diffs.get(condition, 10.0)
        c_steps[condition] = {
            seed: int(a_steps[condition][index] + diff)
            for index, seed in enumerate(
                list(range(analysis.N_PER_CONDITION))
                if condition == "clean"
                else list(analysis.SEED_BANDS[condition])
            )
        }
    c_dir = c_arm_dir(tmp_path / "c_arm", c_steps)
    b1_dir = None
    if b1_diff is not None:
        b1_steps = {
            condition: {seed: value - int(b1_diff) for seed, value in per_seed.items()}
            for condition, per_seed in c_steps.items()
        }
        b1_dir = c_arm_dir(tmp_path / "b1_arm", b1_steps, policy="b1")
    return frozen, c_dir, b1_dir


def empty_spot_report():
    return {
        condition: {"first_seed": analysis.SEED_BANDS[condition][0], "last_seed": analysis.SEED_BANDS[condition][-1], "spots": {}}
        for condition in analysis.ALL_CONDITIONS
    }


@pytest.mark.parametrize("family_diffs,expected_verdict", [
    ({name: 10.0 for name in SIX}, "hit"),
    ({**{name: 10.0 for name in SIX}, "p_scarcity": -5.0}, "not_hit"),
])
def test_main_end_to_end_three_state_verdicts(tmp_path, monkeypatch, capsys, family_diffs, expected_verdict):
    frozen, c_dir, _ = mock_retest_tree(tmp_path, family_diffs)
    # the heavy replay assertions are covered by the focused tests above with
    # real logs; here the assembly/pairing/verdict path is under test
    monkeypatch.setattr(analysis, "spot_replay_a_prime", lambda a_prime, logs: (empty_spot_report(), []))
    monkeypatch.setattr(
        analysis,
        "assert_c_arm",
        lambda c, summary: ({"log_count": 0, "chain_ok": 0, "replayed_ok": 0, "all_pass": True}, []),
    )
    monkeypatch.setattr(
        sys, "argv",
        ["analyze_h1_retest.py", "--c-summary", str(c_dir), "--a-frozen", str(frozen), "--out", str(tmp_path / "report.json")],
    )

    assert analysis.main() == 0

    printed = capsys.readouterr().out
    assert f"criterion 1 verdict: {expected_verdict}" in printed
    assert "H1 conjunction: miss" in printed
    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert report["criterion_1"]["verdict"] == expected_verdict
    assert report["h1_conjunction"]["h1_final_verdict"] == "miss"
    assert report["secondary"]["dual_caliber"]["A'"]["worst_family"] in SIX
    if expected_verdict == "not_hit":
        family = report["criterion_1"]["families"]["p_scarcity"]
        assert family["state"] == "confirmed_failure"
        assert family["required_n_if_not_pass"] is not None


def test_main_secondary_blocks_c_vs_b1(tmp_path, monkeypatch, capsys):
    frozen, c_dir, b1_dir = mock_retest_tree(tmp_path, {name: 10.0 for name in SIX}, b1_diff=3)
    monkeypatch.setattr(analysis, "spot_replay_a_prime", lambda a_prime, logs: (empty_spot_report(), []))
    monkeypatch.setattr(
        analysis,
        "assert_c_arm",
        lambda c, summary: ({"log_count": 0, "chain_ok": 0, "replayed_ok": 0, "all_pass": True}, []),
    )
    monkeypatch.setattr(
        sys, "argv",
        [
            "analyze_h1_retest.py",
            "--c-summary", str(c_dir),
            "--a-frozen", str(frozen),
            "--b1-summary", str(b1_dir),
            "--out", str(tmp_path / "report.json"),
        ],
    )

    assert analysis.main() == 0

    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    comparison = report["secondary"]["c_vs_b1"]
    for condition in ALL:
        assert comparison[condition]["mean_diff"] == pytest.approx(3.0)
        assert comparison[condition]["state"] == "pass"
    assert report["secondary"]["dual_caliber"]["B1"]["seven_condition_average"] > 0


def test_main_stops_on_failed_pre_pairing_assertion(tmp_path, monkeypatch, capsys):
    """A shifted A' mean stops the whole flow before any pairing (docs/32 §3.4)."""
    steps = registered_style_steps({"p_hazard": 1.0})
    frozen = write_frozen_summary(tmp_path / "frozen" / "summary.json", steps)
    _, c_dir, _ = mock_retest_tree(tmp_path / "tree", {name: 10.0 for name in SIX})
    monkeypatch.setattr(analysis, "spot_replay_a_prime", lambda a_prime, logs: (empty_spot_report(), []))
    monkeypatch.setattr(
        analysis,
        "assert_c_arm",
        lambda c, summary: ({"log_count": 0, "chain_ok": 0, "replayed_ok": 0, "all_pass": True}, []),
    )
    monkeypatch.setattr(
        sys, "argv",
        ["analyze_h1_retest.py", "--c-summary", str(c_dir), "--a-frozen", str(frozen)],
    )

    assert analysis.main() == 1

    printed = capsys.readouterr().out
    assert "PRE-PAIRING ASSERTIONS FAILED" in printed
    assert "p_hazard" in printed
