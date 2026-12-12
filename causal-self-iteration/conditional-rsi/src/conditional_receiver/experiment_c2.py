"""C2: negative-transfer suppression gate checks.

Frozen criteria live in docs/0006_预注册_C2_负迁移抑制_2026-12-01.md.
This module only implements the checks; it never edits those criteria.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .packet import source_packet
from .receiver import decision_fit, run_naive, run_old, run_receiver
from .worlds import TOL, make_world, mae

C2_WORLDS: tuple[str, ...] = ("affine_neg_world", "quadratic_shift_world", "offset_world")


def evaluate_world(packet, world_name: str) -> dict:
    """Run the three arms on one unseen world and score them on the holdout."""
    world = make_world(world_name)
    decisions = {
        "OLD": run_old(world),
        "NAIVE": run_naive(packet, world),
        "RECEIVER": run_receiver(packet, world),
    }
    result: dict = {}
    for arm, decision in decisions.items():
        fit = decision_fit(decision, world)
        result[arm] = {
            **decision.to_dict(),
            "world": world_name,
            "mae": mae(fit, world.heldout_points),
        }
    return result


def world_criteria(world: dict) -> dict:
    """Per-world B1/B2/B3 checks for one already-evaluated world."""
    old = world["OLD"]
    naive = world["NAIVE"]
    recv = world["RECEIVER"]
    return {
        "b1_receiver_not_worse": recv["mae"] <= old["mae"] + TOL,
        "b2_active_selection": (
            recv["abstained"] is False
            and recv["chosen"] is not None
            and len(recv["probes"]) >= 1
        ),
        "b3_budget_info_matched": (
            old["probes"] == []
            and naive["probes"] == []
            and len(recv["probes"]) <= 1
            and old["observations"] == recv["observations"][: len(old["observations"])]
        ),
    }


def criteria(worlds: dict) -> dict:
    """Aggregate B1-B3 over the three frozen C2 worlds."""
    per_world = {name: world_criteria(worlds[name]) for name in C2_WORLDS}
    active = sum(1 for item in per_world.values() if item["b2_active_selection"])
    return {
        "predictions": {
            "B1_receiver_not_worse": all(
                item["b1_receiver_not_worse"] for item in per_world.values()
            ),
            "B2_active_selection": active >= 2,
            "B3_budget_info_matched": all(
                item["b3_budget_info_matched"] for item in per_world.values()
            ),
        },
        "active_worlds": active,
        "per_world": per_world,
    }


def build_result() -> dict:
    packet = source_packet()
    worlds = {name: evaluate_world(packet, name) for name in C2_WORLDS}
    base = criteria(worlds)
    predictions = base["predictions"]
    core_pass = all(predictions.values())
    return {
        "experiment": "C2",
        "preregistration": "docs/0006_预注册_C2_负迁移抑制_2026-12-01.md",
        "worlds": worlds,
        "predictions": predictions,
        "active_worlds": base["active_worlds"],
        "per_world": base["per_world"],
        "core_pass": core_pass,
        "verdict": (
            "C2_CORE_PASS_AWAITING_PROCESS"
            if core_pass
            else "NEGATIVE_TRANSFER_NOT_SUPPRESSED"
        ),
        "scope": (
            "three unseen worlds; receiver not worse than old; "
            "active selection on two; no C3 claim"
        ),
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