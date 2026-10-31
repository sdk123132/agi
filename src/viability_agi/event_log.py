"""Append-only JSONL event log with a tamper-evident hash chain."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class EventRecord:
    event_id: int
    event_type: str
    agent_id: str
    environment_id: str
    environment_version: str
    step: int
    created_utc: str
    payload: dict[str, Any]
    previous_hash: str
    record_hash: str


class JsonlEventLog:
    def __init__(
        self,
        path: str | Path,
        agent_id: str = "agent-0",
        environment_id: str = "phase0-v0",
        environment_version: str = "0.1.0",
    ):
        self.path = Path(path)
        self.agent_id = agent_id
        self.environment_id = environment_id
        self.environment_version = environment_version
        self.path.parent.mkdir(parents=True, exist_ok=True)
        existing = self.read()
        self._next_id = existing[-1]["event_id"] + 1 if existing else 1
        self._last_hash = existing[-1]["record_hash"] if existing else "0" * 64

    def append(self, event_type: str, step: int, payload: dict[str, Any]) -> EventRecord:
        if not isinstance(payload, dict):
            raise TypeError("event payload must be a dict")
        unsigned = {
            "event_id": self._next_id,
            "event_type": event_type,
            "agent_id": self.agent_id,
            "environment_id": self.environment_id,
            "environment_version": self.environment_version,
            "step": step,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
            "previous_hash": self._last_hash,
        }
        record_hash = self._hash(unsigned)
        record = {**unsigned, "record_hash": record_hash}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        self._next_id += 1
        self._last_hash = record_hash
        return EventRecord(**record)

    def read(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        with self.path.open("r", encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def read_last(self) -> dict[str, Any] | None:
        if not self.path.exists() or self.path.stat().st_size == 0:
            return None
        with self.path.open("rb") as handle:
            handle.seek(0, 2)
            position = max(0, handle.tell() - 2)
            while position > 0:
                handle.seek(position)
                if handle.read(1) == b"\n":
                    position += 1
                    break
                position -= 1
            handle.seek(position)
            line = handle.readline().strip()
        return json.loads(line) if line else None

    def verify(self) -> bool:
        previous_hash = "0" * 64
        for index, record in enumerate(self.read(), start=1):
            if record.get("event_id") != index:
                return False
            if record.get("previous_hash") != previous_hash:
                return False
            supplied_hash = record.get("record_hash")
            unsigned = {key: value for key, value in record.items() if key != "record_hash"}
            if supplied_hash != self._hash(unsigned):
                return False
            previous_hash = supplied_hash
        return True

    @staticmethod
    def _hash(record: dict[str, Any]) -> str:
        canonical = json.dumps(
            record,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()
