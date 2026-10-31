import pytest

from episodic_fixtures import source
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver
from viability_agi.event_log import JsonlEventLog


def test_last_synchronous_append_is_readable_and_chained(tmp_path):
    journal = EpisodicJournal(tmp_path / "arm-a.jsonl", arm_id="a", life_id="life", projector_version="p1")
    first = journal.append("world_started", 0, {"world_seed": 7}, 0, 1)
    second = journal.append("shadow_recalled", 1, {"used_for_action": False}, 1, 2)
    records = journal.read()
    assert records[-1]["record_hash"] == second.record_hash
    assert records[-1]["previous_hash"] == first.record_hash
    assert journal.verify()


def test_reopening_a_journal_under_another_arm_is_refused(tmp_path):
    path = tmp_path / "shared.jsonl"
    journal = EpisodicJournal(path, arm_id="a", life_id="life", projector_version="p1")
    journal.append("world_started", 0, {"world_seed": 7}, 0, 1)
    with pytest.raises(ValueError, match="identity mismatch"):
        EpisodicJournal(path, arm_id="b", life_id="life", projector_version="p1")


def test_source_resolver_returns_the_exact_source_record(tmp_path):
    path = tmp_path / "episode.jsonl"
    log = JsonlEventLog(path)
    log.append("reset", 0, {"observation": {"energy": 70.0}})
    expected = log.append("step", 1, {"observation": {"energy": 70.0}})
    ref = source()
    object.__setattr__(ref, "source_record_hash", expected.record_hash)
    resolved = SourceResolver({ref.source_log_id: path}).resolve(ref)
    assert resolved["record_hash"] == expected.record_hash
    assert resolved["payload"] == {"observation": {"energy": 70.0}}


def test_source_resolver_accepts_the_exact_record_just_appended(tmp_path):
    path = tmp_path / "episode.jsonl"
    log = JsonlEventLog(path)
    resolver = SourceResolver({"episode": path})
    expected = log.append("step", 1, {"observation": {"energy": 70.0}})
    resolver.accept("episode", expected)
    ref = source()
    object.__setattr__(ref, "source_log_id", "episode")
    object.__setattr__(ref, "source_event_id", expected.event_id)
    object.__setattr__(ref, "source_record_hash", expected.record_hash)
    assert resolver.resolve(ref)["record_hash"] == expected.record_hash


def test_source_resolver_rejects_a_rehashed_but_unmatched_source(tmp_path):
    path = tmp_path / "episode.jsonl"
    log = JsonlEventLog(path)
    log.append("reset", 0, {"observation": {"energy": 70.0}})
    log.append("step", 1, {"observation": {"energy": 70.0}})
    ref = source()
    with pytest.raises(ValueError, match="source_record_hash mismatch"):
        SourceResolver({ref.source_log_id: path}).resolve(ref)
