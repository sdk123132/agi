"""C2-2: independent replication of the C2 negative-transfer suppression result.

Frozen criteria live in docs/0006_预注册_C2_负迁移抑制_2026-12-01.md.

Independence contract (B5): this module deliberately does NOT import
``experiment_c2``.  It re-derives the three frozen C2 worlds from the shared,
frozen apparatus (packet / worlds / receiver) using its OWN orchestration,
its OWN scoring loop, and its OWN B1/B2/B3 aggregation.  The replication is
therefore an independent re-implementation of the *experiment*, not a replay
of the C2 driver.  It writes to a separate, append-only result file so that
``results/C2_run1.json`` is never touched (B7).

The replication must reproduce the frozen readout exactly; that equality is
the B5 evidence and is checked against the *stored* run1 bytes by the runner.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .packet import source_packet
from .receiver import Decision, run_naive, run_old, run_receiver
from .worlds import TOL, Fit, World, fit_candidate, make_world

C2_WORLDS: tuple[str, ...] = ("affine_neg_world", "quadratic_shift_world", "offset_world")


def _evaluator_fit(decision: Decision, world: World) -> Fit:
    """Independent re-derivation of the evaluator-side fit.

    The apparatus rule is frozen: an abstaining arm is scored through the
    conservative ``quadratic_unit`` fallback.  This mirrors that rule without
    importing ``receiver.decision_fit``.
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


def replicate() -> dict:
    """Independently reproduce the frozen C2 result payload."""
    packet = source_packet()
    worlds = {name: evaluate_world_independent(packet, name) for name in C2_WORLDS}
    per_world = {name: _world_flags(worlds[name]) for name in C2_WORLDS}
    active = sum(1 for flags in per_world.values() if flags["b2_active_selection"])
    predictions = {
        "B1_receiver_not_worse": all(
            flags["b1_receiver_not_worse"] for flags in per_world.values()
        ),
        "B2_active_selection": active >= 2,
        "B3_budget_info_matched": all(
            flags["b3_budget_info_matched"] for flags in per_world.values()
        ),
    }
    core_pass = all(predictions.values())
    return {
        "experiment": "C2",
        "preregistration": "docs/0006_预注册_C2_负迁移抑制_2026-12-01.md",
        "worlds": worlds,
        "predictions": predictions,
        "active_worlds": active,
        "per_world": per_world,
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
    payload = replicate()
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