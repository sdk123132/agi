"""Cross-world transfer probe: carried vs fresh mechanism parameters.

Carries parameters learned from band 2193000 (main) and applies them directly
to band 2194000 (confirmation) without re-learning. Compares accuracy to
fresh learning on 2194000.

If carried accuracy ≈ fresh accuracy, parameters are transferable.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechLearner, transitions_from_log
from viability_agi.chain.mechanism import holds, width


def load_result(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def evaluate_carried(params_dict: dict, mechanisms_list: list, validation_transitions):
    """Apply carried parameters to validation transitions, no re-learning."""
    learner = MechLearner.from_dict({
        "params": params_dict,
        "mechanisms": mechanisms_list,
        "terms_offered": list({t for m in mechanisms_list for t in m["terms"]} | {"const"}),
        "journal": [],
        "refutations": [],
        "counts": {},
    })
    errors, coverage, total, points = 0, 0, 0.0, 0
    for t in validation_transitions:
        b = learner.predict(t.pre, t.action)
        if b is None:
            continue
        coverage += 1
        w = width(b)
        total += w
        points += (w <= 1e-9)
        if not holds(b, t.post):
            errors += 1
    correct = coverage - errors
    return {
        "coverage": coverage,
        "correct": correct,
        "errors": errors,
        "point_fraction": round(points / max(1, coverage), 6),
        "mean_width": round(total / max(1, coverage), 6),
    }


def main():
    main_result_path = Path("results/chain_mech_2193000_v040_20261112_r4.json")
    conf_result_path = Path("results/chain_mech_2194000_v040_20261112_r2.json")

    if not main_result_path.exists():
        print(f"Missing: {main_result_path}")
        return
    if not conf_result_path.exists():
        print(f"Missing: {conf_result_path}")
        return

    main_data = load_result(main_result_path)
    conf_data = load_result(conf_result_path)

    # Extract carried parameters and mechanisms from main band
    carried_params = main_data["learner"]["params"]
    carried_mechs = main_data["learner"]["mechanisms"]

    # Fresh results from confirmation band
    fresh_val = conf_data["validation"]

    # Load confirmation band validation transitions
    conf_log_dir = Path("logs/chain_mech_2194000")
    if not conf_log_dir.exists():
        # Try backup
        conf_log_dir = Path("logs/chain_mech_2194000_backup")

    if not conf_log_dir.exists():
        print("Missing confirmation band logs")
        return

    # Collect validation transitions (seeds 2194060-2194099)
    val_transitions = []
    for seed in range(2194060, 2194100):
        log_path = conf_log_dir / f"life_{seed}.jsonl"
        if log_path.exists():
            val_transitions.extend(transitions_from_log(log_path))

    print(f"Loaded {len(val_transitions)} validation transitions from confirmation band")

    # Evaluate carried parameters
    carried_result = evaluate_carried(carried_params, carried_mechs, val_transitions)

    print("\n=== Cross-world transfer results ===")
    print(f"Fresh (re-learned on 2194000):")
    print(f"  correct: {fresh_val['correct']}/{fresh_val['coverage']} = {fresh_val['correct']/fresh_val['coverage']:.1%}")
    print(f"  errors: {fresh_val['errors']}")
    print(f"  point_fraction: {fresh_val['point_fraction']:.1%}")
    print(f"  mean_width: {fresh_val['mean_width']:.3f}")

    print(f"\nCarried (parameters from 2193000, no re-learning):")
    print(f"  correct: {carried_result['correct']}/{carried_result['coverage']} = {carried_result['correct']/max(1,carried_result['coverage']):.1%}")
    print(f"  errors: {carried_result['errors']}")
    print(f"  point_fraction: {carried_result['point_fraction']:.1%}")
    print(f"  mean_width: {carried_result['mean_width']:.3f}")

    # Transfer ratio
    if fresh_val['coverage'] > 0 and carried_result['coverage'] > 0:
        fresh_acc = fresh_val['correct'] / fresh_val['coverage']
        carried_acc = carried_result['correct'] / carried_result['coverage']
        transfer_ratio = carried_acc / fresh_acc if fresh_acc > 0 else 0
        print(f"\nTransfer ratio: {transfer_ratio:.1%}")
        if transfer_ratio >= 0.95:
            print("VERDICT: parameters are transferable (≥95%)")
        elif transfer_ratio >= 0.80:
            print("VERDICT: parameters mostly transferable (80-95%)")
        else:
            print("VERDICT: parameters NOT transferable (<80%)")

    # Save result
    out = {
        "probe": "cross_world_transfer",
        "main_band": 2193000,
        "conf_band": 2194000,
        "fresh": fresh_val,
        "carried": carried_result,
        "transfer_ratio": transfer_ratio if fresh_val['coverage'] > 0 and carried_result['coverage'] > 0 else None,
    }
    out_path = Path("results/chain_mech_cross_world_transfer_20261112.json")
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
