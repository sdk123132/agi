"""Append-only, hash-chained evidence ledger.

Every gate outcome is written once, with the numbers that produced it, and each line carries
the hash of the previous line.  Editing an old line breaks the chain, which is what makes the
ledger usable as evidence rather than as notes.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone


class EvidenceLedger:
    def __init__(self, path: str):
        self.path = path
        self._prev = "GENESIS"
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                lines = [ln for ln in f.read().splitlines() if ln.strip()]
            if lines:
                self._prev = json.loads(lines[-1])["hash"]

    def append(self, record: dict) -> dict:
        body = dict(record)
        body.setdefault("ts", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        payload = json.dumps(body, ensure_ascii=False, sort_keys=True)
        h = hashlib.sha256((self._prev + payload).encode("utf-8")).hexdigest()
        line = dict(body, prev_hash=self._prev, hash=h)
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
        self._prev = h
        return line

    @staticmethod
    def verify(path: str) -> dict:
        if not os.path.exists(path):
            return {"ok": False, "count": 0, "reason": "missing"}
        prev = "GENESIS"
        n = 0
        with open(path, encoding="utf-8") as f:
            for i, ln in enumerate(f.read().splitlines(), 1):
                if not ln.strip():
                    continue
                obj = json.loads(ln)
                body = {k: v for k, v in obj.items() if k not in ("prev_hash", "hash")}
                payload = json.dumps(body, ensure_ascii=False, sort_keys=True)
                expect = hashlib.sha256((prev + payload).encode("utf-8")).hexdigest()
                if obj.get("prev_hash") != prev or obj.get("hash") != expect:
                    return {"ok": False, "count": n, "reason": f"broken at line {i}"}
                prev = obj["hash"]
                n += 1
        return {"ok": True, "count": n, "reason": "intact"}
