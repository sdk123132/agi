"""C4-2 (E6): independent replication of the C4 cross-generation result.

Frozen criteria / prediction table:
  docs/0013_预注册_C4_跨代承接_2026-12-01.md
  docs/0014_预注册_C4家系与多代冻结_2026-12-01.md

Independence contract (E6): this module deliberately does NOT import
``experiment_c4``.  It re-derives the three frozen C4 worlds from the shared,
frozen apparatus (packet / c4_design worlds / receiver) using its OWN
orchestration, its OWN scoring loop, and its OWN E1-E5 aggregation.  It writes
to a separate, append-only result file so ``results/C4_run1.json`` is never
touched (E8).

The payload shape is frozen to match ``results/C4_run1.json`` (the C4-1 base) so
that byte-for-byte equality with the stored first run can serve as the E6
evidence.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .c4_design import C4_WORLD_ORDER, GENERATIONS, make_design_world
from .packet import descendant_packet, source_packet
from .receiver import Decision, run_receiver
from .worlds import TOL, Fit, fit_candidate

C4_WORLDS: tuple[str, ...] = C4_WORLD_ORDER

SCOPE = (
    "three unseen worlds; two generations (G0 parent, G1 descendant); "
    "strict gain on one; all non-negative; same budget/info; no C5 claim"
)


def _evaluator_fit(decision: Decision, world) -> Fit:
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


def evaluate_arm_independent(packet, world_name: str) -> dict:
    """Run ONE receiver arm on one frozen C4 world and score on the holdout."""
    world = make_design_world(world_name)
    decision = run_receiver(packet, world)
    fit = _evaluator_fit(decision, world)
    return {
        **decision.to_dict(),
        "world": world_name,
        "mae": _mae_independent(fit, world.heldout_points),
    }


def _evaluate_pair(world_name: str) -> dict:
    return {
        "PARENT": evaluate_arm_independent(source_packet(), world_name),
        "DESCENDANT": evaluate_arm_independent(descendant_packet(), world_name),
    }


def _world_flags(world: dict) -> dict:
    parent = world["PARENT"]
    desc = world["DESCENDANT"]
    diff = parent["mae"] - desc["mae"]
    return {
        "diff": diff,
        "e2_non_negative": diff >= -TOL,
        "e4_budget_info_matched": (
            len(parent["probes"]) <= 1 and len(desc["probes"]) <= 1
        ),
    }


def replicate() -> dict:
    """Independently reproduce the frozen C4 result payload."""
    worlds = {name: _evaluate_pair(name) for name in C4_WORLDS}
    per_world = {name: _world_flags(worlds[name]) for name in C4_WORLDS}
    diffs = {name: per_world[name]["diff"] for name in C4_WORLDS}
    e1 = any(diffs[name] > TOL for name in C4_WORLDS)
    predictions = {
        "E1_descendant_better": e1,
        "E2_all_non_negative": all(
            per_world[name]["e2_non_negative"] for name in C4_WORLDS
        ),
        "E3_quality_not_retention": any(
            diffs[name] > TOL
            and worlds[name]["DESCENDANT"]["chosen"] is not None
            and worlds[name]["DESCENDANT"]["abstained"] is False
            for name in C4_WORLDS
        ),
        "E4_budget_info_matched": all(
            per_world[name]["e4_budget_info_matched"] for name in C4_WORLDS
        ),
        "E5_multigen_strict": len(GENERATIONS) >= 2 and e1,
    }
    core_pass = all(predictions.values())
    return {
        "experiment": "C4",
        "preregistration": "docs/0014_预注册_C4家系与多代冻结_2026-12-01.md",
        "generations": list(GENERATIONS),
        "worlds": worlds,
        "predictions": predictions,
        "diffs": diffs,
        "total_diff": sum(diffs.values()),
        "core_pass": core_pass,
        "verdict": (
            "C4_CORE_PASS_AWAITING_PROCESS"
            if core_pass
            else "MULTIGEN_NON_DEGRADATION_ONLY"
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