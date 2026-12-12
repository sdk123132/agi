"""C5-1: multi-generation compounding vs saturation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .c5_design import C5_WORLD_ORDER, GENERATIONS, criteria_c5, predict_c5

SCOPE = "three unseen C5 worlds; G0-G3; same budget/info; compounding vs saturation"


def build_result() -> dict:
    design = predict_c5()
    worlds = design["worlds"]
    base = criteria_c5(worlds)
    predictions = base["predictions"]
    if base["regression"]:
        verdict = "C5_GEN_REGRESSION"
    elif base["further_gain"]:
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
        "gen_diffs": base["gen_diffs"],
        "total_g1_gain": base["total_g1_gain"],
        "total_g3_gain": base["total_g3_gain"],
        "further_gain": base["further_gain"],
        "regression": base["regression"],
        "verdict": verdict,
        "core_pass": verdict in {"C5_SATURATED_AFTER_G1", "C5_COMPOUNDING_PASS_SCOPED"},
        "expected_verdict": "C5_SATURATED_AFTER_G1",
        "prediction_match": verdict == "C5_SATURATED_AFTER_G1",
        "scope": SCOPE,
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
    payload = build_result()
    write_result(args.out, payload)
    print(json.dumps({
        "out": str(args.out),
        "core_pass": payload["core_pass"],
        "verdict": payload["verdict"],
        "predictions": payload["predictions"],
        "total_g1_gain": payload["total_g1_gain"],
        "total_g3_gain": payload["total_g3_gain"],
    }, ensure_ascii=False, sort_keys=True))
    return 0 if payload["core_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())