"""C7 round: double build + independent replication + append-only adjudication."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from conditional_receiver.experiment_c7 import build_result  # noqa: E402
from conditional_receiver.experiment_c7_replication import replicate  # noqa: E402

HISTORICAL = {
    "results/C5_run1.json": "ccb0672c7180b786c30ff70c81fa4f6e3a6a8f2dec3f8c99633a984328dfd286",
    "results/C5b_B1_run1.json": "5122d32465952f06a48e393d8bd43cda1e5ebb2a2309561c3f43e7565978f376",
    "results/C5b_B2_cloud_run1.json": "a0de652ee8ca007fbc8a56693c930d3b7bf818156fc3a5e06aae8bffeec476f9",
    "results/C6_generalization_run1.json": "22d1b0cedf4d624aabdeac9bca64e79a5ea65a6467bee08f122dcbf725f823ea",
}


def canonical(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def exclusive_write(path: Path, data: bytes) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return False
    path.write_bytes(data)
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", default="local")
    parser.add_argument("--prefix", default="C7")
    args = parser.parse_args(argv)

    run1 = build_result()
    run2 = build_result()
    repl = replicate()
    b1, b2, br = canonical(run1), canonical(run2), canonical(repl)
    double_ok = b1 == b2
    repl_ok = b1 == br

    shas = {rel: sha_file(ROOT / rel) for rel in HISTORICAL}
    hist_ok = all(shas[rel] == expected for rel, expected in HISTORICAL.items())

    prefix = args.prefix
    adjudication = {
        "experiment": "C7",
        "preregistration": run1["preregistration"],
        "node": args.node,
        "verdict": run1["verdict"],
        "sub_reason": run1["sub_reason"],
        "total_gain": run1["total_gain"],
        "diffs": run1["diffs"],
        "predictions": run1["predictions"],
        "double_run_byte_identical": double_ok,
        "replication_byte_identical": repl_ok,
        "sha256": sha_bytes(b1),
        "historical_sha_ok": hist_ok,
        "historical_sha256": shas,
        "evidence": [
            f"results/{prefix}_run1.json",
            f"results/{prefix}_run2.json",
            f"results/{prefix}_replication.json",
        ],
    }

    paths = {
        f"results/{prefix}_run1.json": b1,
        f"results/{prefix}_run2.json": b2,
        f"results/{prefix}_replication.json": br,
        f"results/{prefix}_adjudication.json": canonical(adjudication),
    }
    written = [rel for rel, data in paths.items() if exclusive_write(ROOT / rel, data)]
    if not written:
        print("NOOP_EXISTS")
        return 3
    print(json.dumps({
        "verdict": adjudication["verdict"],
        "total_gain": adjudication["total_gain"],
        "double_run_byte_identical": double_ok,
        "replication_byte_identical": repl_ok,
        "historical_sha_ok": hist_ok,
        "sha256": adjudication["sha256"],
        "written": written,
    }, ensure_ascii=False, sort_keys=True))
    return 0 if (double_ok and repl_ok and hist_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())