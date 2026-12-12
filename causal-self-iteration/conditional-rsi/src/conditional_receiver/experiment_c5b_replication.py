"""C5b-1: independent replication of the B1 readout.

Does not import ``experiment_c5b``.  Re-orchestrates the six columns with its
own MAE loop from the frozen ``c5b_design`` primitives (worlds, piecewise fit,
selection engine).  Sharing the frozen primitives mirrors the C5 replication
convention (``experiment_c5_replication`` shares ``c5_design``/``receiver``).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .c5b_design import (
    ARMS,
    C5B_WORLD_ORDER,
    VISIBILITIES,
    assemble_payload,
    make_design_world,
    run_arm,
)
from .packet import descendant_packet


def _mae_independent(predictor, points) -> float:
    total = 0.0
    for x, y in points:
        total += abs(predictor.predict(x) - y)
    return total / len(points)


def _collect_world_independent(name: str) -> dict:
    world = make_design_world(name)
    packet = descendant_packet()
    out: dict = {}
    for visibility in VISIBILITIES:
        for arm in ARMS:
            result = run_arm(arm, visibility, packet, world)
            item = result.to_dict()
            item["world"] = name
            item["mae"] = _mae_independent(result.predictor, world.heldout_points)
            out[f"{arm}_{visibility}"] = item
    return out


def replicate() -> dict:
    worlds = {name: _collect_world_independent(name) for name in C5B_WORLD_ORDER}
    return assemble_payload(worlds)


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
    payload = replicate()
    write_result(args.out, payload)
    print(json.dumps({
        "out": str(args.out),
        "verdict": payload["verdict"],
        "sub_reason": payload["sub_reason"],
        "prediction_match": payload["prediction_match"],
        "apparatus_ok": payload["apparatus_ok"],
    }, ensure_ascii=False, sort_keys=True))
    return 0 if payload["apparatus_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())