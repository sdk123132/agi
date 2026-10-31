"""Synchronous memory-operation journals and authoritative source resolution."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from .episodic_types import SourceRef
from .event_log import EventRecord, JsonlEventLog


class EpisodicJournal:
    def __init__(self, path: Path, *, arm_id: str, life_id: str, projector_version: str):
        self.arm_id = arm_id
        self.life_id = life_id
        self.projector_version = projector_version
        self._log = JsonlEventLog(
            path,
            agent_id=f"episodic-{arm_id}",
            environment_id=life_id,
            environment_version=projector_version,
        )
        existing = self._log.read()
        if any(
            record["agent_id"] != f"episodic-{arm_id}"
            or record["environment_id"] != life_id
            or record["environment_version"] != projector_version
            for record in existing
        ):
            raise ValueError("journal identity mismatch")
        if existing and not self._log.verify():
            raise ValueError("journal hash chain is invalid")

    @property
    def path(self) -> Path:
        return self._log.path

    def append(
        self,
        event_type: str,
        step_in_life: int,
        payload: dict[str, object],
        revision_before: int,
        revision_after: int,
    ) -> EventRecord:
        protected_payload = {
            **payload,
            "revision_before": revision_before,
            "revision_after": revision_after,
        }
        record = self._log.append(event_type, step_in_life, protected_payload)
        persisted = self._log.read_last()
        if persisted["record_hash"] != record.record_hash:
            raise OSError("synchronous journal read-back does not match the appended record")
        return record

    def read(self) -> list[dict[str, object]]:
        return self._log.read()

    def verify(self) -> bool:
        return self._log.verify()


class SourceResolver:
    def __init__(self, log_paths: dict[str, Path]):
        self.log_paths = dict(log_paths)
        self._records: dict[tuple[str, int], dict[str, object]] = {}
        self.refresh()

    def refresh(self) -> None:
        records_by_source: dict[tuple[str, int], dict[str, object]] = {}
        for source_log_id, path in self.log_paths.items():
            log = JsonlEventLog(path)
            records = log.read()
            if records and not log.verify():
                raise ValueError(f"source log hash chain is invalid: {source_log_id}")
            for record in records:
                records_by_source[(source_log_id, record["event_id"])] = record
        self._records = records_by_source

    def accept(self, source_log_id: str, record: EventRecord) -> None:
        if source_log_id not in self.log_paths:
            raise ValueError("unknown source log")
        self._records[(source_log_id, record.event_id)] = asdict(record)

    def resolve(self, source: SourceRef) -> dict[str, object]:
        record = self._records.get((source.source_log_id, source.source_event_id))
        if record is None:
            raise ValueError("source event is missing")
        if record["record_hash"] != source.source_record_hash:
            raise ValueError("source_record_hash mismatch")
        return record
