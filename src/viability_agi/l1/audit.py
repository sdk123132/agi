"""AL8 audit.py：mini 哈希链审计日志。

[ALGO-LAB 探索] 直接复用主仓库 src/viability_agi/event_log.py 的
JsonlEventLog（append-only JSONL，record_hash=SHA256(规范 JSON)，
previous_hash 链式）——审计层与主线同构，方便将来"接口怎么接"。
只读导入，不修改主仓库任何文件。
"""
from __future__ import annotations

from pathlib import Path

from viability_agi.event_log import JsonlEventLog


class MiniAudit:
    """对 JsonlEventLog 的薄包装：统一 agent/environment 标识 + verify()。"""

    def __init__(self, path: str | Path):
        self.log = JsonlEventLog(
            path,
            agent_id="algo-lab-l1-loop",
            environment_id="l1-loop-prototype",
            environment_version="0.1.0",
        )

    def append(self, event_type: str, step: int, payload: dict):
        return self.log.append(event_type, step, payload)

    def verify(self) -> bool:
        return self.log.verify()

    def read(self):
        return self.log.read()

    @property
    def path(self) -> Path:
        return self.log.path
