"""C5b cloud round: run B1 twice + independent replication, compare to local SHA."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from conditional_receiver.experiment_c5b import build_result  # noqa: E402
from conditional_receiver.experiment_c5b_replication import replicate  # noqa: E402

LOCAL_REFERENCE_SHA = "5122d32465952f06a48e393d8bd43cda1e5ebb2a2309561c3f43e7565978f376"


def canonical(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def exclusive_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    path.write_bytes(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", required=True)
    args = parser.parse_args(argv)

    tests = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    print(tests.stdout, end="")
    if tests.stderr:
        print(tests.stderr, end="", file=sys.stderr)
    if tests.returncode != 0:
        print("CONTRACT_RED")
        return 1

    payload1 = build_result()
    payload2 = build_result()
    payload_rep = replicate()
    b1, b2, br = canonical(payload1), canonical(payload2), canonical(payload_rep)
    if not (b1 == b2 == br):
        print("NONDETERMINISTIC_OR_UNREPLICATED")
        return 1
    sha = hashlib.sha256(b1).hexdigest()
    if sha != LOCAL_REFERENCE_SHA:
        print(f"LOCAL_REFERENCE_MISMATCH local={LOCAL_REFERENCE_SHA} cloud={sha}")
        return 2

    paths = {
        "run1": ROOT / "results" / "C5b_B1_cloud_run1.json",
        "run2": ROOT / "results" / "C5b_B1_cloud_run2.json",
        "replication": ROOT / "results" / "C5b_B1_cloud_replication.json",
    }
    existing = [p for p in paths.values() if p.exists()]
    if existing:
        print(f"NOOP_EXISTS {[str(p) for p in existing]}")
        return 3
    exclusive_write(paths["run1"], b1)
    exclusive_write(paths["run2"], b2)
    exclusive_write(paths["replication"], br)

    adjudication = {
        "gate": "C5b",
        "branch": "B1",
        "node": args.node,
        "local_reference_sha256": LOCAL_REFERENCE_SHA,
        "cloud_sha256": sha,
        "double_run_byte_identical": True,
        "replication_byte_identical": True,
        "verdict": payload1["verdict"],
        "sub_reason": payload1["sub_reason"],
        "prediction_match": payload1["prediction_match"],
        "apparatus_ok": payload1["apparatus_ok"],
        "evidence": [str(p.relative_to(ROOT)) for p in paths.values()],
    }
    adj = ROOT / "results" / "C5b_B1_cloud_adjudication.json"
    if adj.exists():
        print("NOOP_EXISTS adjudication")
        return 3
    exclusive_write(adj, canonical(adjudication))
    print(json.dumps(adjudication, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())