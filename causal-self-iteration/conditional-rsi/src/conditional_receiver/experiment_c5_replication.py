"""C5-3: independent replication of the C5 generation readout.

Does not import ``experiment_c5``; re-derives each generation with its own
orchestration and scoring loop from the frozen C5 design.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .c5_design import C5_WORLD_ORDER, GENERATIONS, generation_packet, make_design_world
from .receiver import run_receiver
from .worlds import TOL, fit_candidate


def _mae_independent(fit, points) -> float:
    total = 0.0
    for x, y in points:
        total += abs(fit.predict(x) - y)
    return total / len(points)


def _evaluate_one(gen: str, world_name: str) -> dict:
    world = make_design_world(world_name)
    decision = run_receiver(generation_packet(gen), world)
    candidate = decision.chosen if decision.chosen is not None else "quadratic_unit"
    fit = fit_candidate(candidate, decision.observations)
    if fit is None:
        raise ValueError(f"cannot evaluate {candidate!r}")
    return {
        **decision.to_dict(),
        "world": world_name,
        "mae": _mae_independent(fit, world.heldout_points),
    }


def replicate() -> dict:
    worlds = {
        name: {gen: _evaluate_one(gen, name) for gen in GENERATIONS}
        for name in C5_WORLD_ORDER
    }
    gen_diffs = {
        name: {
            "G0_to_G1": worlds[name]["G0"]["mae"] - worlds[name]["G1"]["mae"],
            "G1_to_G2": worlds[name]["G1"]["mae"] - worlds[name]["G2"]["mae"],
            "G2_to_G3": worlds[name]["G2"]["mae"] - worlds[name]["G3"]["mae"],
        }
        for name in C5_WORLD_ORDER
    }
    d1 = all(len(worlds[n][g]["probes"]) <= 1 for n in C5_WORLD_ORDER for g in GENERATIONS)
    d2 = any(gen_diffs[n]["G0_to_G1"] > TOL for n in C5_WORLD_ORDER)
    d3 = all(gen_diffs[n]["G1_to_G2"] >= -TOL for n in C5_WORLD_ORDER)
    d4 = all(gen_diffs[n]["G2_to_G3"] >= -TOL for n in C5_WORLD_ORDER)
    further = any(
        gen_diffs[n]["G1_to_G2"] > TOL or gen_diffs[n]["G2_to_G3"] > TOL
        for n in C5_WORLD_ORDER
    )
    regression = any(
        gen_diffs[n]["G1_to_G2"] < -TOL or gen_diffs[n]["G2_to_G3"] < -TOL
        for n in C5_WORLD_ORDER
    )
    predictions = {
        "D1_budget_info_matched": d1,
        "D2_g1_improves_over_g0": d2,
        "D3_g2_not_worse_than_g1": d3,
        "D4_g3_not_worse_than_g2": d4,
        "D5_saturated_after_g1": not further,
    }
    if regression:
        verdict = "C5_GEN_REGRESSION"
    elif further:
        verdict = "C5_COMPOUNDING_PASS_SCOPED"
    elif all(predictions.values()):
        verdict = "C5_SATURATED_AFTER_G1"
    else:
        verdict = "C5_APPARATUS_FAIL"
    return {
        "experiment": "C5",
        "preregistration": "docs/0019_预注册_C5_多代持续增长_2026-12-01.md",
        "generations": list(GENERATIONS),
        "worlds": worlds,
        "predictions": predictions,
        "gen_diffs": gen_diffs,
        "total_g1_gain": sum(gen_diffs[n]["G0_to_G1"] for n in C5_WORLD_ORDER),
        "total_g3_gain": sum(worlds[n]["G0"]["mae"] - worlds[n]["G3"]["mae"] for n in C5_WORLD_ORDER),
        "further_gain": further,
        "regression": regression,
        "verdict": verdict,
        "core_pass": verdict in {"C5_SATURATED_AFTER_G1", "C5_COMPOUNDING_PASS_SCOPED"},
        "expected_verdict": "C5_SATURATED_AFTER_G1",
        "prediction_match": verdict == "C5_SATURATED_AFTER_G1",
        "scope": "three unseen C5 worlds; G0-G3; same budget/info; compounding vs saturation",
    }


def write_result(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite existing result: {path}")
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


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