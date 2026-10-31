"""H1b step 1 criteria (docs/43 §3): paired CIs from the ALREADY-COLLECTED
eval logs — no new eval runs. Cells:
  v0.5+TR vs v0.5-constraint (clean / p_dynamics)   — fast-layer swap gain
  O1+TR   vs A'              (clean / p_dynamics)   — remaining floor gap
  v0.5+TR vs A'              (clean / p_dynamics)
Reads the six eval log directories under results/ and the frozen A' summary;
writes results/h1b_step1_criteria.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402


def steps_from_log(path: Path) -> float:
    records = JsonlEventLog(path).read()
    return float(sum(1 for r in records if r["event_type"] == "step"))


def per_seed(logs_dir: Path, condition: str) -> dict[int, float]:
    out = {}
    for path in sorted(Path(logs_dir).glob(f"{condition}_*.jsonl")):
        out[int(path.stem.split("_")[-1])] = steps_from_log(path)
    if not out:
        raise SystemExit(f"no {condition}_*.jsonl in {logs_dir}")
    return out


def paired(a: dict[int, float], b: dict[int, float]) -> dict:
    seeds = sorted(set(a) & set(b))
    diffs = [a[s] - b[s] for s in seeds]
    low, high = paired_bootstrap_ci(diffs)
    return {
        "n": len(seeds),
        "mean_diff": statistics.fmean(diffs),
        "ci95": [low, high],
        "sd": statistics.stdev(diffs),
        "three_state": (
            "pass" if low > 0 else "confirmed_failure" if high < 0 else "indeterminate"
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", default=str(ROOT / "results"))
    parser.add_argument("--a-frozen", default=str(ROOT / "results" / "phase1_perturbations_v2_frozen" / "summary.json"))
    args = parser.parse_args()
    res = Path(args.results)

    frozen = json.loads(Path(args.a_frozen).read_text(encoding="utf-8"))

    def aprime(condition: str, seeds: list[int]) -> dict[int, float]:
        raw = frozen["raw"][condition]["reflex"]["steps"]
        if len(raw) != len(seeds):
            raise SystemExit(f"A' {condition}: {len(raw)} != {len(seeds)}")
        return {int(s): float(v) for s, v in zip(seeds, raw)}

    cells = {}
    v05_c = per_seed(res / "neval_h1retest_C", "clean")
    v05_d = per_seed(res / "neval_h1retest_C", "p_dynamics")
    tr_v05_c = per_seed(res / "neval_h1b_tr_neural_train_mlp_v5_clean", "clean")
    tr_v05_d = per_seed(res / "neval_h1b_tr_neural_train_mlp_v5_dynamics", "p_dynamics")
    tr_o1_c = per_seed(res / "neval_h1b_tr_neural_train_pdyn_l1_clean", "clean")
    tr_o1_d = per_seed(res / "neval_h1b_tr_neural_train_pdyn_l1_dynamics", "p_dynamics")

    cells["v05_tr_vs_v05_constraint_clean"] = paired(tr_v05_c, v05_c)
    cells["v05_tr_vs_v05_constraint_p_dynamics"] = paired(tr_v05_d, v05_d)
    cells["v05_tr_vs_A_prime_clean"] = paired(tr_v05_c, aprime("clean", sorted(tr_v05_c)))
    cells["v05_tr_vs_A_prime_p_dynamics"] = paired(tr_v05_d, aprime("p_dynamics", sorted(tr_v05_d)))
    cells["O1_tr_vs_A_prime_clean"] = paired(tr_o1_c, aprime("clean", sorted(tr_o1_c)))
    cells["O1_tr_vs_A_prime_p_dynamics"] = paired(tr_o1_d, aprime("p_dynamics", sorted(tr_o1_d)))

    result = {
        "what": "docs/43 §3 H1b step 1 paired criteria, recomputed from stored eval logs (no new evals)",
        "date": "2026-10-31",
        "cells": cells,
        "note": "paired_bootstrap_ci imported (RNG 20261030), not copied. Diagnostic-level numbers per docs/43 §6.",
    }
    out = res / "h1b_step1_criteria.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
