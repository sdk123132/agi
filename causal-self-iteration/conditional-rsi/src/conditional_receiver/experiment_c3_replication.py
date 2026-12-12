"""C3-2 (D6): independent replication of the C3 strict-positive-transfer result.

Frozen criteria / prediction table:
  docs/0009_预注册_C3_严格正迁移_2026-12-01.md
  docs/0010_预注册_C3未见族冻结_2026-12-01.md

Independence contract (D6): this module deliberately does NOT import
``experiment_c3``.  It re-derives the three frozen C3 worlds from the shared,
frozen apparatus (packet / worlds / receiver) using its OWN orchestration, its
OWN scoring loop, and its OWN D1-D5 aggregation.  It writes to a separate,
append-only result file so ``results/C3_run1.json`` is never touched (D8).

The payload shape is frozen to match ``results/C3_run1.json`` (the C3-1 base) so
that byte-for-byte equality with the stored first run can serve as the D6 evidence.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .packet import source_packet
from .receiver import Decision, run_naive, run_old, run_receiver
from .worlds import TOL, Fit, World, fit_candidate, make_world

C3_WORLDS: tuple[str, ...] = (
    "c3_affine_world",
    "c3_quadratic_world",
    "c3_const_world",
)

SCOPE = (
    "three unseen worlds; strict improvement on one; all non-negative; "
    "total positive; no C4 claim"
)


def _evaluator_fit(decision: Decision, world: World) -> Fit:
    """Independent re-derivation of the evaluator-side fit (frozen fallback rule).

    An abstaining arm is scored through the conservative ``quadratic_unit``
    fallback.  This mirrors that rule without importing ``receiver.decision_fit``.
    """
    candidate = decision.chosen if decision.chosen is not None else "quadratic_unit"
    fit = fit_candidate(candidate, decision.observations)
    if fit is None:
        raise ValueError(f"cannot evaluate candidate {candidate!r}")
    return fit


def _mae_independent(fit: Fit, points: tuple[tuple[float, float], ...]) -> float:
    """Independent scoring loop (no dependency on ``worlds.mae``)."""
    if not points:
        raise ValueError("valuation points must not be empty")
    total = 0.0
    for x, y in points:
        total += abs(fit.predict(x) - y)
    return total / len(points)


def evaluate_world_independent(packet, world_name: str) -> dict:
    """Run the three arms on one frozen world and score on the private holdout."""
    world = make_world(world_name)
    decisions = {
        "OLD": run_old(world),
        "NAIVE": run_naive(packet, world),
        "RECEIVER": run_receiver(packet, world),
    }
    out: dict = {}
    for arm, decision in decisions.items():
        fit = _evaluator_fit(decision, world)
        out[arm] = {
            **decision.to_dict(),
            "world": world_name,
            "mae": _mae_independent(fit, world.heldout_points),
        }
    return out


def _world_flags(world: dict) -> dict:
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


def replicate() -> dict:
    """Independently reproduce the frozen C3 result payload."""
    packet = source_packet()
    worlds = {name: evaluate_world_independent(packet, name) for name in C3_WORLDS}
    per_world = {name: _world_flags(worlds[name]) for name in C3_WORLDS}
    diffs = {name: per_world[name]["diff"] for name in C3_WORLDS}
    predictions = {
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
    }
    core_pass = all(predictions.values())
    return {
        "experiment": "C3",
        "preregistration": "docs/0010_预注册_C3未见族冻结_2026-12-01.md",
        "worlds": worlds,
        "predictions": predictions,
        "diffs": diffs,
        "total_diff": sum(diffs.values()),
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
    payload = replicate()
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