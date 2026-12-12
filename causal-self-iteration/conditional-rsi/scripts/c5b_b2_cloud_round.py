"""C5b B2 cloud round: double run + independent replication + frozen SHA compare."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from conditional_receiver.experiment_c5b_b2 import build_result  # noqa: E402
from conditional_receiver.experiment_c5b_b2_replication import replicate  # noqa: E402

LOCAL_REFERENCE_SHA = "a0de652ee8ca007fbc8a56693c930d3b7bf818156fc3a5e06aae8bffeec476f9"


def canonical(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def write_exclusive(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(str(path))
    path.write_bytes(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", required=True)
    args = parser.parse_args(argv)

    tests = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
    )
    print(tests.stdout, end="")
    if tests.returncode != 0:
        print("CONTRACT_RED")
        return 1

    p1, p2, pr = build_result(), build_result(), replicate()
    b1, b2, br = canonical(p1), canonical(p2), canonical(pr)
    if not (b1 == b2 == br):
        print("NONDETERMINISTIC_OR_UNREPLICATED")
        return 1
    sha = hashlib.sha256(b1).hexdigest()
    if sha != LOCAL_REFERENCE_SHA:
        print(f"LOCAL_REFERENCE_MISMATCH local={LOCAL_REFERENCE_SHA} cloud={sha}")
        return 2

    paths = {
        "run1": ROOT / "results" / "C5b_B2_cloud_run1.json",
        "run2": ROOT / "results" / "C5b_B2_cloud_run2.json",
        "replication": ROOT / "results" / "C5b_B2_cloud_replication.json",
    }
    if any(p.exists() for p in paths.values()):
        print("NOOP_EXISTS")
        return 3
    write_exclusive(paths["run1"], b1)
    write_exclusive(paths["run2"], b2)
    write_exclusive(paths["replication"], br)
    adj = {
        "gate": "C5b",
        "branch": "B2",
        "node": args.node,
        "local_reference_sha256": LOCAL_REFERENCE_SHA,
        "cloud_sha256": sha,
        "double_run_byte_identical": True,
        "replication_byte_identical": True,
        "verdict": p1["verdict"],
        "total_gain": p1["total_gain"],
        "predictions": p1["predictions"],
        "evidence": [str(p.relative_to(ROOT)) for p in paths.values()],
    }
    adj_path = ROOT / "results" / "C5b_B2_cloud_adjudication.json"
    if adj_path.exists():
        print("NOOP_EXISTS adjudication")
        return 3
    write_exclusive(adj_path, canonical(adj))
    print(json.dumps(adj, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())