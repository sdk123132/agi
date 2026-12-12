"""C8 driver: build the frozen in-family payload and write it append-only.

Three representation branches E1/E2/E3 on nine unseen worlds (docs/0037).  The
payload contains only in-family readings; the C8-2 cross matrix and the unified
out-of-family audit live in :mod:`experiment_c8_out_of_family`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .c8_design import BRANCHES, assemble_branch, stable

SCOPE = (
    "three in-family representations E1/E2/E3; nine unseen synthetic worlds; "
    "six columns; same budget/info/evaluator; target truth hidden"
)


def build_result() -> dict:
    branches = {branch: assemble_branch(branch) for branch in BRANCHES}
    payload = {
        "experiment": "c8",
        "preregistration": "docs/0037_预注册_C8_族外失败形状新表示_2026-12-01.md",
        "branches": branches,
        "branch_verdicts": {b: branches[b]["verdict"] for b in BRANCHES},
        "total_gain": {b: branches[b]["total_gain"] for b in BRANCHES},
        "scope": SCOPE,
    }
    return stable(payload)


def write_result(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    payload = build_result()
    write_result(args.out, payload)
    print(json.dumps({
        "out": str(args.out),
        "branch_verdicts": payload["branch_verdicts"],
        "total_gain": payload["total_gain"],
        "scope": SCOPE,
    }, ensure_ascii=False, sort_keys=True))
    return 0 if all(payload["branches"][b]["branch_pass"] for b in BRANCHES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
