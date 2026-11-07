"""AL8 versions.py：候选版本账本（propose → verify → promote/reject）。

[ALGO-LAB 探索] 每个版本 = 一份完整快照（snapshot.MemorySnapshot）+
出处（谁提议、为什么）+ 状态（pending/promoted/rejected）+ 验证判决。
版本事件按序写进审计哈希链（audit.py，复用主仓库
viability_agi/event_log.py 的 JsonlEventLog），账本本身防篡改。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from viability_agi.l1.snapshot import MemorySnapshot


@dataclass
class CandidateVersion:
    vid: str
    parent_vid: str | None
    snapshot: MemorySnapshot
    provenance: dict[str, Any]          # 提议来源（periodic / injection 等）
    status: str = "pending"             # pending | promoted | rejected
    verdict: dict[str, Any] | None = None


@dataclass
class VersionLedger:
    audit: Any = None                   # audit.MiniAudit 或 None（不落链）
    versions: list[CandidateVersion] = field(default_factory=list)
    _next_id: int = 1

    def genesis(self, snapshot: MemorySnapshot) -> CandidateVersion:
        v = self.propose(snapshot, provenance={"source": "genesis"})
        self.promote(v, verdict={"reason": "genesis", "auto": True})
        return v

    def propose(self, snapshot: MemorySnapshot,
                provenance: dict[str, Any]) -> CandidateVersion:
        parent = self.incumbent_vid()
        v = CandidateVersion(
            vid=f"v{self._next_id:04d}",
            parent_vid=parent,
            snapshot=snapshot,
            provenance=dict(provenance),
        )
        self._next_id += 1
        self.versions.append(v)
        if self.audit is not None:
            self.audit.append("version_proposed", step=snapshot.meta.get("t", -1), payload={
                "vid": v.vid, "parent_vid": parent,
                "digest": snapshot.digest, "meta": snapshot.meta,
                "provenance": v.provenance,
            })
        return v

    def promote(self, v: CandidateVersion, verdict: dict[str, Any]) -> None:
        v.status = "promoted"
        v.verdict = verdict
        if self.audit is not None:
            self.audit.append("version_promoted", step=v.snapshot.meta.get("t", -1),
                              payload={"vid": v.vid, "digest": v.snapshot.digest,
                                       "verdict": verdict})

    def reject(self, v: CandidateVersion, verdict: dict[str, Any]) -> None:
        v.status = "rejected"
        v.verdict = verdict
        if self.audit is not None:
            self.audit.append("version_rejected", step=v.snapshot.meta.get("t", -1),
                              payload={"vid": v.vid, "digest": v.snapshot.digest,
                                       "verdict": verdict})

    def incumbent(self) -> CandidateVersion | None:
        for v in reversed(self.versions):
            if v.status == "promoted":
                return v
        return None

    def incumbent_vid(self) -> str | None:
        v = self.incumbent()
        return v.vid if v else None
