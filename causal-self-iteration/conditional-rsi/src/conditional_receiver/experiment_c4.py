"""C4: cross-generation reception gain checks (parent G0 vs descendant G1).

Frozen criteria and predictions:
  - gate definition / constraints / verdict tree: docs/0013_预注册_C4_跨代承接_2026-12-01.md
  - frozen family, unseen worlds + pre-registered table: docs/0014_预注册_C4家系与多代冻结_2026-12-01.md

This module implements the scored C4-1 execution: it runs the parent receiver
(frozen source packet ``C0-source-v1``) and the descendant receiver
(``C4-descendant-v2``) on the three frozen C4 worlds, scores both on the
private holdout through the same evaluator-side fallback rule used by C0-C3,
and aggregates the E1-E5 readout checks.

It never edits the frozen criteria or the frozen prediction table.  E6
(independent replication, see later ``C4-2``), E7 (contract tests) and E8
(append-only results) are process checks attached by the runner *after* the
independent re-derivation is compared against the on-disk first run.

The payload shape mirrors ``experiment_c3.build_result`` so the parent/descendant
readout can be compared arm-by-arm against ``c4_design.predict_c4`` (the frozen
table), giving the contract tests a red-capable cross-check.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .c4_design import C4_WORLD_ORDER, GENERATIONS, make_design_world
from .packet import descendant_packet, source_packet
from .receiver import decision_fit, run_receiver
from .worlds import TOL

C4_WORLDS: tuple[str, ...] = C4_WORLD_ORDER

SCOPE = (
    "three unseen worlds; two generations (G0 parent, G1 descendant); "
    "strict gain on one; all non-negative; same budget/info; no C5 claim"
)


def _mae(fit, points: tuple[tuple[float, float], ...]) -> float:
    if not points:
        raise ValueError("valuation points must not be empty")
    total = 0.0
    for x, y in points:
        total += abs(fit.predict(x) - y)
    return total / len(points)


def evaluate_world(world_name: str) -> dict:
    """Run parent (G0) and descendant (G1) on one frozen C4 world; score holdout."""
    world = make_design_world(world_name)
    decisions = {
        "PARENT": run_receiver(source_packet(), world),
        "DESCENDANT": run_receiver(descendant_packet(), world),
    }
    result: dict = {}
    for arm, decision in decisions.items():
        fit = decision_fit(decision, world)
        result[arm] = {
            **decision.to_dict(),
            "world": world_name,
            "mae": _mae(fit, world.heldout_points),
        }
    return result


def world_criteria(world: dict) -> dict:
    """Per-world E2/E4 flags for one already-evaluated C4 world.

    E1/E3/E5 are aggregates over all three worlds and are computed in
    :func:`criteria`.
    """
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


def criteria(worlds: dict) -> dict:
    """Aggregate the frozen E1-E5 checks over the three frozen C4 worlds."""
    per_world = {name: world_criteria(worlds[name]) for name in C4_WORLDS}
    diffs = {name: per_world[name]["diff"] for name in C4_WORLDS}
    e1 = any(diffs[name] > TOL for name in C4_WORLDS)
    e2 = all(per_world[name]["e2_non_negative"] for name in C4_WORLDS)
    e3 = any(
        diffs[name] > TOL
        and worlds[name]["DESCENDANT"]["chosen"] is not None
        and worlds[name]["DESCENDANT"]["abstained"] is False
        for name in C4_WORLDS
    )
    e4 = all(per_world[name]["e4_budget_info_matched"] for name in C4_WORLDS)
    e5 = len(GENERATIONS) >= 2 and e1
    return {
        "predictions": {
            "E1_descendant_better": e1,
            "E2_all_non_negative": e2,
            "E3_quality_not_retention": e3,
            "E4_budget_info_matched": e4,
            "E5_multigen_strict": e5,
        },
        "diffs": diffs,
        "total_diff": sum(diffs.values()),
        "per_world": per_world,
    }


def build_result() -> dict:
    """Build the scored C4 payload (E1-E5 core; E6-E8 attached by the runner)."""
    worlds = {name: evaluate_world(name) for name in C4_WORLDS}
    base = criteria(worlds)
    predictions = base["predictions"]
    core_pass = all(predictions.values())
    return {
        "experiment": "C4",
        "preregistration": "docs/0014_预注册_C4家系与多代冻结_2026-12-01.md",
        "generations": list(GENERATIONS),
        "worlds": worlds,
        "predictions": predictions,
        "diffs": base["diffs"],
        "total_diff": base["total_diff"],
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