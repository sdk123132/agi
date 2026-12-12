"""C5b-1: B1 representation-extension experiment (primary path).

Builds the frozen six-column readout from ``c5b_design`` and applies the
frozen verdict tree.  This module imports the frozen primitives; the
independent replication path lives in ``experiment_c5b_replication``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .c5b_design import C5B_WORLD_ORDER, SCOPE, assemble_payload, collect_world


def build_worlds() -> dict:
    return {name: collect_world(name) for name in C5B_WORLD_ORDER}


def build_result() -> dict:
    return assemble_payload(build_worlds())


def write_result(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite existing result: {path}")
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
        "verdict": payload["verdict"],
        "sub_reason": payload["sub_reason"],
        "prediction_match": payload["prediction_match"],
        "apparatus_ok": payload["apparatus_ok"],
        "total_gain": payload["total_gain"],
        "scope": SCOPE,
    }, ensure_ascii=False, sort_keys=True))
    return 0 if payload["apparatus_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())