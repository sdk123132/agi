"""C8 round: double build + independent replication + C8-2 audit + append-only.

Writes ``results/{prefix}_run1.json``, ``_run2.json``, ``_replication.json``,
``_out_of_family.json`` and ``_adjudication.json``.  Never overwrites an
existing file (D13 append-only).  Verifies the frozen historical SHAs (D12).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from conditional_receiver.experiment_c8 import build_result  # noqa: E402
from conditional_receiver.experiment_c8_replication import replicate  # noqa: E402
from conditional_receiver.experiment_c8_out_of_family import audit  # noqa: E402
from conditional_receiver.c8_design import BRANCHES  # noqa: E402

HISTORICAL = {
    "results/C5_run1.json": "ccb0672c7180b786c30ff70c81fa4f6e3a6a8f2dec3f8c99633a984328dfd286",
    "results/C5b_B1_run1.json": "5122d32465952f06a48e393d8bd43cda1e5ebb2a2309561c3f43e7565978f376",
    "results/C5b_B2_cloud_run1.json": "a0de652ee8ca007fbc8a56693c930d3b7bf818156fc3a5e06aae8bffeec476f9",
    "results/C6_generalization_run1.json": "22d1b0cedf4d624aabdeac9bca64e79a5ea65a6467bee08f122dcbf725f823ea",
    "results/C7_run1.json": "2c8cb49f0344bf5a1dc923f8d0bbdccee22cd3c40e685b9ea9d1dba667d9c7c4",
    "results/C7_out_of_family.json": "0caf29ed940da7c0312d547b407f49a631b3e2218072aa26319169da7e2d3508",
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


def portfolio_verdict(branch_verdicts: dict, cross_regression: bool) -> str:
    if any(v == "C8_BUDGET_OR_TARGET_LEAK" for v in branch_verdicts.values()):
        return "HALTED_FOR_AUDIT"
    if any(v == "C8_BRANCH_PASS_SCOPED" for v in branch_verdicts.values()) and not cross_regression:
        return "C8_PORTFOLIO_PASSED_SCOPED"
    if all(v != "C8_BRANCH_PASS_SCOPED" for v in branch_verdicts.values()) and \
            all(v in {"C8_NO_GAIN", "REPRESENTATION_LABEL_ONLY", "C8_APPARATUS_FAIL"} for v in branch_verdicts.values()):
        return "C8_PORTFOLIO_EXHAUSTED"
    return "IN_PROGRESS"


def gate_verdict(branch_verdicts: dict, out_of_family: str, cross_regression: bool,
                 double_ok: bool, repl_ok: bool, audit_ok: bool) -> tuple[str, bool]:
    if not (double_ok and repl_ok and audit_ok):
        return "C8_NONDETERMINISTIC_OR_UNREPLICATED", False
    if any(v == "C8_APPARATUS_FAIL" for v in branch_verdicts.values()) or out_of_family == "C8_AUDIT_APPARATUS_FAIL":
        return "C8_APPARATUS_FAIL", False
    if any(v == "REPRESENTATION_LABEL_ONLY" for v in branch_verdicts.values()):
        return "REPRESENTATION_LABEL_ONLY", False
    if cross_regression:
        return "C8_CROSS_FAMILY_REGRESSION", False
    if all(v == "C8_BRANCH_PASS_SCOPED" for v in branch_verdicts.values()) and \
            out_of_family in {"C8_GENERALIZATION_BOUNDED", "C8_GENERALIZES_SCOPED"}:
        return "C8_GAIN_PASS_SCOPED", True
    return "C8_NO_GAIN", False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", default="local")
    parser.add_argument("--prefix", default="C8")
    args = parser.parse_args(argv)

    run1 = build_result()
    run2 = build_result()
    repl = replicate()
    audit1 = audit()
    audit2 = audit()

    b1, b2, br = canonical(run1), canonical(run2), canonical(repl)
    ba1, ba2 = canonical(audit1), canonical(audit2)
    double_ok = b1 == b2
    repl_ok = b1 == br
    audit_ok = ba1 == ba2

    shas = {rel: sha_file(ROOT / rel) for rel in HISTORICAL}
    hist_ok = all(shas[rel] == expected for rel, expected in HISTORICAL.items())

    branch_verdicts = run1["branch_verdicts"]
    cross_regression = bool(audit1["cross_regression"])
    portfolio = portfolio_verdict(branch_verdicts, cross_regression)
    gate_v, gate_pass = gate_verdict(
        branch_verdicts, audit1["verdict"], cross_regression, double_ok, repl_ok, audit_ok)

    prefix = args.prefix
    adjudication = {
        "experiment": "C8",
        "preregistration": run1["preregistration"],
        "node": args.node,
        "branch_verdicts": branch_verdicts,
        "branch_pass": run1["branches"] and {b: run1["branches"][b]["branch_pass"] for b in BRANCHES},
        "total_gain": run1["total_gain"],
        "predictions_all_true": {b: all(run1["branches"][b]["predictions"].values()) for b in BRANCHES},
        "portfolio_verdict": portfolio,
        "out_of_family_verdict": audit1["verdict"],
        "cross_regression": cross_regression,
        "gate_verdict": gate_v,
        "gate_pass": gate_pass,
        "double_run_byte_identical": double_ok,
        "replication_byte_identical": repl_ok,
        "audit_byte_identical": audit_ok,
        "sha256": sha_bytes(b1),
        "audit_sha256": sha_bytes(ba1),
        "historical_sha_ok": hist_ok,
        "historical_sha256": shas,
        "evidence": [
            f"results/{prefix}_run1.json",
            f"results/{prefix}_run2.json",
            f"results/{prefix}_replication.json",
            f"results/{prefix}_out_of_family.json",
            f"results/{prefix}_adjudication.json",
        ],
    }

    paths = {
        f"results/{prefix}_run1.json": b1,
        f"results/{prefix}_run2.json": b2,
        f"results/{prefix}_replication.json": br,
        f"results/{prefix}_out_of_family.json": ba1,
        f"results/{prefix}_adjudication.json": canonical(adjudication),
    }
    written = [rel for rel, data in paths.items() if exclusive_write(ROOT / rel, data)]
    if not written:
        print("NOOP_EXISTS")
        return 3
    print(json.dumps({
        "branch_verdicts": branch_verdicts,
        "out_of_family_verdict": audit1["verdict"],
        "portfolio_verdict": portfolio,
        "gate_verdict": gate_v,
        "gate_pass": gate_pass,
        "double_run_byte_identical": double_ok,
        "replication_byte_identical": repl_ok,
        "audit_byte_identical": audit_ok,
        "historical_sha_ok": hist_ok,
        "sha256": adjudication["sha256"],
        "audit_sha256": adjudication["audit_sha256"],
        "written": written,
    }, ensure_ascii=False, sort_keys=True))
    return 0 if (double_ok and repl_ok and audit_ok and hist_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
