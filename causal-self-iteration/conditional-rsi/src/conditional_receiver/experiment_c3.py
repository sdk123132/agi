"""C3: strict positive-transfer gate checks.

Frozen criteria and predictions:
  - gate definition / constraints / verdict tree: docs/0009_预注册_C3_严格正迁移_2026-12-01.md
  - unseen worlds + pre-registered per-arm table: docs/0010_预注册_C3未见族冻结_2026-12-01.md

This module implements the D1-D5 readout checks and the scored payload build.
It never edits the frozen criteria or the frozen prediction table.  D6 (independent
replication, see ``experiment_c3_replication``), D7 (contract tests) and D8
(append-only results) are process checks attached by the runner *after* the
independent re-derivation is compared against the on-disk first run.

The payload shape is frozen to match ``results/C3_run1.json`` (the C3-1 base):
it carries only the D1-D5 predictions, per-world readout, `diffs` and `total_diff`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .packet import source_packet
from .receiver import decision_fit, run_naive, run_old, run_receiver
from .worlds import TOL, make_world, mae

C3_WORLDS: tuple[str, ...] = (
    "c3_affine_world",
    "c3_quadratic_world",
    "c3_const_world",
)

SCOPE = (
    "three unseen worlds; strict improvement on one; all non-negative; "
    "total positive; no C4 claim"
)


def evaluate_world(packet, world_name: str) -> dict:
    """Run the three arms on one frozen C3 world and score them on the holdout."""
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
    """Per-world D1/D2/D4/D5 flags for one already-evaluated C3 world.

    D3 (total positive) is an aggregate over all three worlds and is computed in
    :func:`criteria`.
    """
    old = world["OLD"]
    naive = world["NAIVE"]
    recv = world["RECEIVER"]
    diff = old["mae"] - recv["mae"]
    return {
        "diff": diff,
        "d1_strict": diff > TOL,
        "d2_non_negative": diff >= -TOL,
        "d4_budget_info_matched": (
            old["probes"] == []
            and naive["probes"] == []
            and len(recv["probes"]) <= 1
            and old["observations"] == recv["observations"][: len(old["observations"])]
        ),
        "d5_active_improvement": (
            diff > TOL and recv["chosen"] is not None and recv["abstained"] is False
        ),
    }


def criteria(worlds: dict) -> dict:
    """Aggregate the frozen D1-D5 checks over the three frozen C3 worlds."""
    per_world = {name: world_criteria(worlds[name]) for name in C3_WORLDS}
    diffs = {name: per_world[name]["diff"] for name in C3_WORLDS}
    return {
        "predictions": {
            "D1_strict_improvement": any(
                per_world[name]["d1_strict"] for name in C3_WORLDS
            ),
            "D2_all_non_negative": all(
                per_world[name]["d2_non_negative"] for name in C3_WORLDS
            ),
            "D3_total_positive": sum(diffs.values()) > 0.0,
            "D4_budget_info_matched": all(
                per_world[name]["d4_budget_info_matched"] for name in C3_WORLDS
            ),
            "D5_active_improvement": any(
                per_world[name]["d5_active_improvement"] for name in C3_WORLDS
            ),
        },
        "diffs": diffs,
        "total_diff": sum(diffs.values()),
        "per_world": per_world,
    }


def build_result() -> dict:
    """Build the scored C3 payload (D1-D5 core; D6-D8 attached by the runner)."""
    packet = source_packet()
    worlds = {name: evaluate_world(packet, name) for name in C3_WORLDS}
    base = criteria(worlds)
    predictions = base["predictions"]
    core_pass = all(predictions.values())
    return {
        "experiment": "C3",
        "preregistration": "docs/0010_预注册_C3未见族冻结_2026-12-01.md",
        "worlds": worlds,
        "predictions": predictions,
        "diffs": base["diffs"],
        "total_diff": base["total_diff"],
        "core_pass": core_pass,
        "verdict": (
            "C3_CORE_PASS_AWAITING_PROCESS"
            if core_pass
            else "NEGATIVE_TRANSFER_SUPPRESSED_ONLY"
        ),
        "scope": SCOPE,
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
        "total_diff": payload["total_diff"],
    }, ensure_ascii=False, sort_keys=True))
    return 0 if payload["core_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())