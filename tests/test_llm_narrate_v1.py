"""Tests for the llm_narrate v1 extension (docs/35 §8 Day 2/3).

The legacy v0 mode must stay byte-for-byte in behavior (same files, same
fields); the v1 store mode adds validated entries into a SemanticMemoryStore
with the D8 offline degradation. The narration service is faked throughout —
no test talks to a real LLM.
"""

from __future__ import annotations

import hashlib
import json
import urllib.error
from pathlib import Path

import pytest

from viability_agi.event_log import JsonlEventLog
from viability_agi.semantic_memory import SemanticMemoryStore
from viability_agi.world_families import TABLE_WORLD_FAMILY, WorldFamilyConfig, family_to_json
from scripts import llm_narrate

PROJECT_ROOT = Path(__file__).resolve().parents[1]
S1_FAMILY = PROJECT_ROOT / "configs" / "h2_families" / "s1.json"
FAMILY_MANIFEST = PROJECT_ROOT / "configs" / "h2_families" / "MANIFEST.json"

FIXED_UTC = "2026-10-31T00:00:00+00:00"


class _FakeResponse:
    def __init__(self, content: str = "该个体存活至第10步后死亡。期间进食1次，获得能量25.0。"):
        self._content = content

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return json.dumps({"choices": [{"message": {"content": self._content}}]}).encode("utf-8")


def write_episode(path: Path, *, n_steps: int = 10) -> Path:
    log = JsonlEventLog(path)
    log.append(
        "reset", 0,
        {"controller": "neural-individual", "world_seed": 0,
         "observation": {"alive": True, "energy": 50.0, "integrity": 60.0,
                         "position": [2.0, 2.0], "step": 0}},
    )
    for step in range(1, n_steps):
        log.append("step", step,
                   {"action": {"kind": "forage", "dx": 0.0, "dy": 0.0},
                    "info": {"action": "forage", "consumed_resource_id": None, "energy_gained": 0.0},
                    "observation": {"alive": True, "energy": 50.0, "integrity": 60.0,
                                    "position": [2.0, 2.0], "step": step}})
    log.append("step", n_steps,
               {"action": {"kind": "forage", "dx": 0.0, "dy": 0.0},
                "info": {"action": "forage", "consumed_resource_id": "food-0", "energy_gained": 25.0},
                "observation": {"alive": False, "energy": 0.0, "integrity": 60.0,
                                "position": [2.0, 2.0], "step": n_steps}})
    return path


@pytest.fixture()
def episode_logs(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    write_episode(logs / "ep_0.jsonl")
    write_episode(logs / "ep_1.jsonl", n_steps=20)
    (logs / "ledger.jsonl").write_text('{"event_type": "note"}\n', encoding="utf-8")
    return logs


# -- legacy v0 mode: unchanged behavior -------------------------------------------------


def test_legacy_mode_writes_the_v0_five_field_files(episode_logs, tmp_path, monkeypatch):
    monkeypatch.setattr(
        llm_narrate.urllib.request, "urlopen", lambda request, timeout=None: _FakeResponse()
    )
    out = tmp_path / "out"
    assert llm_narrate.main(["--logs", str(episode_logs), "--out", str(out)]) is None
    files = sorted(out.glob("*.memory.json"))
    assert [f.name for f in files] == ["ep_0.memory.json", "ep_1.memory.json"]
    entry = json.loads(files[0].read_text(encoding="utf-8"))
    assert entry == {
        "llm_generated": True,
        "model": "qwen3.8-27b",
        "source_log": str(episode_logs / "ep_0.jsonl"),
        "source_log_sha256": hashlib.sha256((episode_logs / "ep_0.jsonl").read_bytes()).hexdigest(),
        "narrative": "该个体存活至第10步后死亡。期间进食1次，获得能量25.0。",
    }


def test_legacy_mode_still_refuses_non_empty_out(episode_logs, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "leftover").write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="non-empty directory"):
        llm_narrate.main(["--logs", str(episode_logs), "--out", str(out)])


def test_legacy_mode_fails_loudly_when_service_down(episode_logs, tmp_path, monkeypatch):
    """The D8 degradation is a v1 store-mode feature only; legacy stays loud."""
    def refuse(request, timeout=None):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(llm_narrate.urllib.request, "urlopen", refuse)
    with pytest.raises(urllib.error.URLError):
        llm_narrate.main(["--logs", str(episode_logs), "--out", str(tmp_path / "out")])


def test_new_flags_require_store_mode(episode_logs, tmp_path):
    with pytest.raises(SystemExit, match="--generation/--family-json/--audit require --store"):
        llm_narrate.main(["--logs", str(episode_logs), "--out", str(tmp_path / "o"), "--generation", "1"])
    with pytest.raises(SystemExit, match="not both"):
        llm_narrate.main(["--logs", str(episode_logs), "--out", str(tmp_path / "o"),
                          "--store", str(tmp_path / "s")])
    with pytest.raises(SystemExit, match="--out is required"):
        llm_narrate.main(["--logs", str(episode_logs)])


# -- v1 store mode ------------------------------------------------------------------------


def test_store_mode_degraded_when_service_offline(episode_logs, tmp_path, monkeypatch):
    """docs/35 §10 D8: unreachable service -> narrative="", model="degraded:offline",
    structured fields still ingested."""
    def refuse(request, timeout=None):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(llm_narrate.urllib.request, "urlopen", refuse)
    store_dir = tmp_path / "store"
    code = llm_narrate.main([
        "--logs", str(episode_logs), "--store", str(store_dir),
        "--generation", "1", "--family-json", str(S1_FAMILY),
    ])
    assert code == 0
    store = SemanticMemoryStore(store_dir)
    assert len(store) == 2  # the audit ledger is skipped
    entry = store.entries()[0]
    assert entry.narrative == ""
    assert entry.model == "degraded:offline"
    assert entry.llm_generated is True
    assert entry.generation == 1
    assert entry.stats_source == "event-log-recompute"
    assert entry.behavior_stats["steps_survived"] == 10
    assert entry.behavior_stats["forage_count"] == 1
    assert entry.behavior_stats["energy_gained"] == 25.0
    assert entry.pipeline_version == "llm-narrate-v1"
    # --family-json: the per-family file's SHA-256 IS its digest (docs/34 §2.1).
    assert entry.family_digest == hashlib.sha256(S1_FAMILY.read_bytes()).hexdigest()
    assert entry.family_id == "h2-seen-s1-sparse-uniform"
    assert len(store.manifest_lines()) == 2


def test_store_mode_with_llm_stores_narrative_and_is_idempotent(episode_logs, tmp_path, monkeypatch):
    monkeypatch.setattr(
        llm_narrate.urllib.request, "urlopen", lambda request, timeout=None: _FakeResponse()
    )
    store_dir = tmp_path / "store"
    argv = ["--logs", str(episode_logs), "--store", str(store_dir), "--generation", "2"]
    assert llm_narrate.main(argv) == 0
    store = SemanticMemoryStore(store_dir)
    assert len(store) == 2
    assert store.entries()[0].narrative == "该个体存活至第10步后死亡。期间进食1次，获得能量25.0。"
    assert store.entries()[0].model == "qwen3.8-27b"
    assert store.entries()[0].generation == 2  # 沉淀代数 stamped
    # Re-run: same source logs -> same memory_ids -> skipped, nothing appended.
    assert llm_narrate.main(argv) == 0
    assert len(SemanticMemoryStore(store_dir)) == 2


def test_store_mode_defaults_to_table_family_without_family_json(episode_logs, tmp_path, monkeypatch):
    monkeypatch.setattr(
        llm_narrate.urllib.request, "urlopen", lambda request, timeout=None: _FakeResponse()
    )
    store_dir = tmp_path / "store"
    assert llm_narrate.main([
        "--logs", str(episode_logs), "--store", str(store_dir), "--generation", "1",
    ]) == 0
    entry = SemanticMemoryStore(store_dir).entries()[0]
    assert entry.family_id == TABLE_WORLD_FAMILY.family_id
    assert len(entry.family_digest) == 64


def test_store_mode_requires_generation(episode_logs, tmp_path):
    with pytest.raises(SystemExit, match="--generation is required"):
        llm_narrate.main(["--logs", str(episode_logs), "--store", str(tmp_path / "s")])
    with pytest.raises(SystemExit, match=">= 1"):
        llm_narrate.main(["--logs", str(episode_logs), "--store", str(tmp_path / "s"),
                          "--generation", "0"])


def test_family_json_rejects_wrapper_and_llm_provenance(episode_logs, tmp_path):
    with pytest.raises(SystemExit, match="--family-json"):
        llm_narrate.main(["--logs", str(episode_logs), "--store", str(tmp_path / "s"),
                          "--generation", "1", "--family-json", str(FAMILY_MANIFEST)])
    llm_family = tmp_path / "llm_family.json"
    llm_family.write_text(family_to_json(WorldFamilyConfig(family_id="llm-made", provenance="llm")), encoding="utf-8")
    with pytest.raises(SystemExit, match="rule families"):
        llm_narrate.main(["--logs", str(episode_logs), "--store", str(tmp_path / "s"),
                          "--generation", "1", "--family-json", str(llm_family)])


def test_audit_flag_refuses_broken_source_chain(episode_logs, tmp_path, monkeypatch):
    monkeypatch.setattr(
        llm_narrate.urllib.request, "urlopen", lambda request, timeout=None: _FakeResponse()
    )
    # Tamper with ep_0's hash chain (flip a record_hash byte).
    path = episode_logs / "ep_0.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[1])
    record["record_hash"] = "0" * 64
    lines[1] = json.dumps(record, ensure_ascii=False, sort_keys=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    store_dir = tmp_path / "store"
    code = llm_narrate.main([
        "--logs", str(episode_logs), "--store", str(store_dir),
        "--generation", "1", "--audit",
    ])
    assert code == 1  # ep_0 refused...
    store = SemanticMemoryStore(store_dir)
    assert [Path(entry.source_log).name for entry in store.entries()] == ["ep_1.jsonl"]
    # Without --audit the same broken log is ingested (hash recorded, audit re-checks later).
    store_dir_2 = tmp_path / "store2"
    assert llm_narrate.main([
        "--logs", str(episode_logs), "--store", str(store_dir_2), "--generation", "1",
    ]) == 0
    assert len(SemanticMemoryStore(store_dir_2)) == 2
