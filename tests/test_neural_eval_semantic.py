"""Torch-dependent tests for the neural_eval Day-3 semantic-memory wiring (docs/35 §3.4).

Skipped automatically where torch is absent (the stdlib-only venv); run them
with the torch runtime (server规程: LD_LIBRARY_PATH prefix, CPU device) or the
local anaconda python. The off-state regression anchor is the pre-edit
baseline: identical command, summary.json byte-identical.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("torch")

from scripts import neural_eval  # noqa: E402
from viability_agi.semantic_memory import (  # noqa: E402
    TRIP_MARGIN_BY_TIER,
    SemanticMemoryEntry,
    SemanticMemoryStore,
    derive_memory_id,
    derive_tags,
    family_summary_from_family,
    sha256_text,
)
from viability_agi.world_families import TABLE_WORLD_FAMILY  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT = PROJECT_ROOT / "results" / "neural_train_mlp_v5" / "life.json"
GEN1_STORE = PROJECT_ROOT / "results" / "semantic_memory_gen1"

FIXED_UTC = "2026-10-31T00:00:00+00:00"

requires_checkpoint = pytest.mark.skipif(
    not CHECKPOINT.exists(), reason="neural checkpoint not present on this machine"
)


def make_entry(source_log="results/neval_mlp_v5/eval_tie_0.jsonl", stats=None):
    stats = {
        "steps_survived": 100,
        "forage_count": 10,
        "energy_gained": 50.0,
        "damage_count": 0,
        "died": True,
        "lived_full": False,
        **(stats or {}),
    }
    summary = family_summary_from_family(TABLE_WORLD_FAMILY)
    sha = sha256_text(source_log)
    return SemanticMemoryEntry(
        memory_id=derive_memory_id(1, source_log, sha),
        generation=1,
        family_id=TABLE_WORLD_FAMILY.family_id,
        family_digest=sha256_text("table-world"),
        family_summary=summary,
        world_seed=0,
        source_log=source_log,
        source_log_sha256=sha,
        behavior_stats=stats,
        created_utc=FIXED_UTC,
        tags=derive_tags(stats, summary),
    )


def run_eval(monkeypatch, tmp_path, out_name, extra_args, observed_margins=None):
    """One neural_eval.main() call on CPU with n=1; returns the parsed summary."""
    out = tmp_path / out_name
    argv = [
        "neural_eval.py",
        "--checkpoint", str(CHECKPOINT),
        "--conditions", "clean",
        "--n", "1",
        "--device", "cpu",
        "--out", str(out),
        *extra_args,
    ]
    if observed_margins is not None:
        original = neural_eval.run_episode

        def spy(env, agent, horizon, log, **kwargs):
            observed_margins.append(agent.memory.trip_margin)
            return original(env, agent, horizon, log, **kwargs)

        monkeypatch.setattr(neural_eval, "run_episode", spy)
    monkeypatch.setattr(sys, "argv", argv)
    neural_eval.main()
    return json.loads((out / "summary.json").read_text(encoding="utf-8"))


def test_cli_validation(tmp_path):
    """argparse-level validation exits before any episode runs (no torch run)."""
    original_argv = sys.argv
    try:
        sys.argv = [
            "neural_eval.py", "--checkpoint", str(CHECKPOINT), "--out", str(tmp_path / "bad1"),
            "--semantic-k", "2",
        ]
        with pytest.raises(SystemExit, match="--semantic-k requires --semantic-memory"):
            neural_eval.main()
        sys.argv = [
            "neural_eval.py", "--checkpoint", str(CHECKPOINT), "--out", str(tmp_path / "bad2"),
            "--semantic-memory", str(GEN1_STORE), "--trip-margin-override", "5.0",
        ]
        with pytest.raises(SystemExit, match="mutually exclusive"):
            neural_eval.main()
    finally:
        sys.argv = original_argv


@requires_checkpoint
def test_off_state_summary_is_unchanged_and_deterministic(tmp_path, monkeypatch):
    """No --semantic-memory / --trip-margin-override: no new protocol keys, and
    two runs agree byte-for-byte (the pre-edit baseline anchor: identical
    command pre-edit produced the identical file, sha256 fe3bc249…)."""
    first = run_eval(monkeypatch, tmp_path, "off_a", [])
    run_eval(monkeypatch, tmp_path, "off_b", [])
    assert (tmp_path / "off_a" / "summary.json").read_bytes() == (
        tmp_path / "off_b" / "summary.json"
    ).read_bytes()
    assert "semantic_memory" not in first["protocol"]
    assert "trip_margin_override" not in first["protocol"]
    assert first["protocol"]["memory"]["trip_margin"] == 5.0
    assert first["model_signature"] == first["model_signature_end"]


@requires_checkpoint
@pytest.mark.skipif(not GEN1_STORE.exists(), reason="gen-1 store not migrated yet")
def test_semantic_mode_records_protocol_and_injects_per_life(tmp_path, monkeypatch):
    observed = []
    summary = run_eval(
        monkeypatch, tmp_path, "semantic",
        ["--semantic-memory", str(GEN1_STORE), "--semantic-k", "2"],
        observed_margins=observed,
    )
    block = summary["protocol"]["semantic_memory"]
    assert block["k"] == 2
    assert block["n_entries"] == 8
    assert block["store_sha256"] == hashlib.sha256(
        (GEN1_STORE / "semantic_memory.jsonl").read_bytes()
    ).hexdigest()
    assert block["manifest_sha256"] == hashlib.sha256(
        (GEN1_STORE / "manifest.jsonl").read_bytes()
    ).hexdigest()
    assert block["weights"] == {"family": 0.4, "world": 0.3, "stats": 0.2, "tag": 0.1}
    assert len(block["lives"]) == 1  # one protocol row per life (n=1)
    row = block["lives"][0]
    assert row["condition"] == "clean" and row["seed"] == 0
    assert row["profile_source"] == "family" and row["fallback"] == "none"
    assert len(row["memory_ids"]) == len(row["scores"]) == 2
    assert row["tier"] in TRIP_MARGIN_BY_TIER
    assert row["trip_margin"] == TRIP_MARGIN_BY_TIER[row["tier"]]
    # The mapped value really reached SpatialMemory before the episode ran.
    assert observed == [row["trip_margin"]]
    # Probe isolation: semantic memory changes no weights (docs/35 §4.2).
    off_summary = run_eval(monkeypatch, tmp_path, "off_cmp", [])
    assert summary["model_signature"] == off_summary["model_signature"]


@requires_checkpoint
def test_semantic_mode_injects_cautious_from_early_death_store(tmp_path, monkeypatch):
    store_dir = tmp_path / "cautious_store"
    store = SemanticMemoryStore(store_dir)
    for index in range(3):
        store.append(
            make_entry(
                source_log=f"results/neval_mlp_v5/caut_{index}.jsonl",
                stats={"steps_survived": 30 + index, "forage_count": 0},
            )
        )
    observed = []
    summary = run_eval(
        monkeypatch, tmp_path, "cautious",
        ["--semantic-memory", str(store_dir), "--semantic-k", "2"],
        observed_margins=observed,
    )
    row = summary["protocol"]["semantic_memory"]["lives"][0]
    assert row["tier"] == "CAUTIOUS" and row["trip_margin"] == 10.0
    assert observed == [10.0]


@requires_checkpoint
def test_trip_margin_override_arm(tmp_path, monkeypatch):
    observed = []
    summary = run_eval(
        monkeypatch, tmp_path, "override", ["--trip-margin-override", "2.5"],
        observed_margins=observed,
    )
    assert summary["protocol"]["memory"]["trip_margin"] == 2.5
    assert summary["protocol"]["trip_margin_override"] == 2.5
    assert "semantic_memory" not in summary["protocol"]
    assert observed == [2.5]
