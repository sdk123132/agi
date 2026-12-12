"""Post-audit local reproduction of B2 (closes N1 with an explicit label)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from conditional_receiver.experiment_c5b_b2 import build_result  # noqa: E402
from conditional_receiver.experiment_c5b_b2_replication import replicate  # noqa: E402


def canonical(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def write_exclusive(path: Path, data: bytes) -> None:
    if path.exists():
        raise FileExistsError(str(path))
    path.write_bytes(data)


def main() -> int:
    targets = {
        "run1": ROOT / "results" / "C5b_B2_local_run1.json",
        "run2": ROOT / "results" / "C5b_B2_local_run2.json",
        "replication": ROOT / "results" / "C5b_B2_local_replication.json",
        "adjudication": ROOT / "results" / "C5b_B2_local_adjudication.json",
    }
    if any(p.exists() for p in targets.values()):
        print("NOOP_EXISTS")
        return 3
    p1, p2, pr = build_result(), build_result(), replicate()
    b1, b2, br = canonical(p1), canonical(p2), canonical(pr)
    if not (b1 == b2 == br):
        print("NONDETERMINISTIC_OR_UNREPLICATED")
        return 1
    sha = hashlib.sha256(b1).hexdigest()
    write_exclusive(targets["run1"], b1)
    write_exclusive(targets["run2"], b2)
    write_exclusive(targets["replication"], br)
    adj = {
        "kind": "post_audit_local_reproduction",
        "gate": "C5b",
        "branch": "B2",
        "sha256": sha,
        "verdict": p1["verdict"],
        "total_gain": p1["total_gain"],
        "evidence": [
            "results/C5b_B2_local_run1.json",
            "results/C5b_B2_local_run2.json",
            "results/C5b_B2_local_replication.json",
        ],
    }
    write_exclusive(targets["adjudication"], canonical(adj))
    print(json.dumps({"sha256": sha, "verdict": p1["verdict"], "total_gain": p1["total_gain"]}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())