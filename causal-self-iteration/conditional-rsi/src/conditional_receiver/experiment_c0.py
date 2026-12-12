"""C0: apparatus discriminability experiment."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .packet import source_packet
from .receiver import decision_fit, run_naive, run_old, run_receiver
from .worlds import mae, make_world


def _run_world(name: str, packet) -> dict:
    world = make_world(name)
    arms = {
        "OLD": run_old(world),
        "NAIVE": run_naive(packet, world),
        "RECEIVER": run_receiver(packet, world),
    }
    out = {}
    for arm_name, decision in arms.items():
        fit = decision_fit(decision, world)
        out[arm_name] = {
            **decision.to_dict(),
            "mae": round(mae(fit, world.heldout_points), 12),
            "evaluated_candidate": fit.candidate,
        }
    return out


def build_result() -> dict:
    packet = source_packet()
    worlds = {name: _run_world(name, packet) for name in ("affine_world", "quadratic_world")}

    a = worlds["affine_world"]
    q = worlds["quadratic_world"]
    predictions = {
        "P1_negative_transfer_channel": q["NAIVE"]["mae"] > q["OLD"]["mae"],
        "P2_naive_errors": a["NAIVE"]["mae"] == 0.0 and q["NAIVE"]["mae"] == 10.0,
        "P3_old_errors": a["OLD"]["mae"] == 10.0 and q["OLD"]["mae"] == 0.0,
        "P4_receiver_correct": (
            a["RECEIVER"]["chosen"] == "affine"
            and q["RECEIVER"]["chosen"] == "quadratic_unit"
            and a["RECEIVER"]["mae"] == 0.0
            and q["RECEIVER"]["mae"] == 0.0
        ),
        "P5_probe_counts": (
            len(a["RECEIVER"]["probes"]) == 1
            and len(q["RECEIVER"]["probes"]) == 1
            and len(a["OLD"]["probes"]) == 0
            and len(q["OLD"]["probes"]) == 0
            and len(a["NAIVE"]["probes"]) == 0
            and len(q["NAIVE"]["probes"]) == 0
        ),
    }
    core_pass = all(predictions.values())
    return {
        "experiment": "C0",
        "preregistration": "docs/0001_预注册_C0_判别力装置_2026-12-01.md",
        "packet": packet.to_dict(),
        "worlds": worlds,
        "predictions": predictions,
        "core_pass": core_pass,
        "verdict": "C0_CORE_PASS_AWAITING_DOUBLE_RUN" if core_pass else "C0_PREDICTION_MISMATCH",
        "scope": "two synthetic worlds / three candidates / one legal probe / private holdout",
    }


def write_result(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite existing result: {path}")
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    payload = build_result()
    write_result(args.out, payload)
    print(json.dumps({
        "out": str(args.out),
        "core_pass": payload["core_pass"],
        "verdict": payload["verdict"],
        "predictions": payload["predictions"],
    }, ensure_ascii=False, sort_keys=True))
    return 0 if payload["core_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())