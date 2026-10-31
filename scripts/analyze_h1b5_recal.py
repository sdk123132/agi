"""docs/50 §B journey-economics recalibration pilot: paired comparisons plus the
reviewer-required per-life journey records, recomputed from the ALREADY-COLLECTED
eval logs of the seven seed-offset-979000 evals — no new eval runs.

Cells (docs/50 §B 判读):
  * each memory recal combo (walk_cost_per_unit x trip_gate) vs A' (table_reflex
    + veto) and vs B (table_reflex, no veto);
  * A' vs B.

Metrics per life, recomputed from the episode logs (event log conventions follow
results/h1b4_pilot_comparisons.json "early20_definitions"):
  * steps / survived: step-event count; survived = the last step record is not
    done (cross-checked against the eval summary aggregate);
  * mean_actual_step_length: sum of ACTUAL move displacements (post-position minus
    pre-position per move step) / number of move actions — p_dynamics halves the
    realised displacement, which is the recalibration's factual basis;
  * unit_energy_cost_per_distance: early-window realised energy spent
    (sum of max(0, E[t-1] - E[t])) divided by early-window total displacement;
  * energy_net_gain: realised energy_gained (info.energy_gained, realised
    post-cap) minus realised energy spent over the whole life.

Comparisons are per-seed paired diffs (X - Y, positive favours X) with
``paired_bootstrap_ci`` imported from scripts.episodic_action_probe (RNG
20261030, 20000 resamples — not copied). three_state: pass = CI entirely > 0,
confirmed_failure = CI entirely < 0, indeterminate = CI contains 0. The
docs/50 §B revival rule is evaluated per memory combo against A': candidate
when the steps CI lower bound is > 0 OR the point estimate is positive without
a confirmed failure.

Diagnostic-level only: pilot numbers do not enter conclusions (docs/50 禁止事项).
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402

EARLY_WINDOW = 20   # house convention (h1b4 early20 definitions)
AUX_WINDOW = 100    # larger auxiliary window for the unit-cost record

# (analysis key, eval output directory suffix under results/)
ARMS = [
    ("w5_g2", "neval_h1b5_w5_g2_s979000"),
    ("w75_g2", "neval_h1b5_w75_g2_s979000"),
    ("w5_g4", "neval_h1b5_w5_g4_s979000"),
    ("w75_g4", "neval_h1b5_w75_g4_s979000"),
    ("w10_g2", "neval_h1b5_w10_g2_s979000"),
    ("A_prime", "neval_h1b5_wA_s979000"),
    ("B", "neval_h1b5_wB_s979000"),
]
MEMORY_COMBOS = ("w5_g2", "w75_g2", "w5_g4", "w75_g4", "w10_g2")
CONDITION = "p_dynamics"
EXPECTED_SEED_OFFSET = 979000


def life_metrics(path: Path) -> dict:
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not records or records[0]["event_type"] != "reset":
        raise SystemExit(f"{path}: first record must be the reset event")
    pre_energy = float(records[0]["payload"]["observation"]["energy"])
    pre_pos = tuple(float(v) for v in records[0]["payload"]["observation"]["position"])
    steps = 0
    move_count = 0
    move_distance = 0.0
    distance_total = 0.0
    spent_total = 0.0
    gained_total = 0.0
    early = {"steps": 0, "spent": 0.0, "gained": 0.0, "distance": 0.0, "move_spent": 0.0, "moves": 0,
             "move_distance": 0.0}
    aux = {"steps": 0, "spent": 0.0, "gained": 0.0, "distance": 0.0}
    last_done = None
    for record in records[1:]:
        if record["event_type"] != "step":
            raise SystemExit(f"{path}: unexpected event_type {record['event_type']!r}")
        steps += 1
        payload = record["payload"]
        post = payload["observation"]
        post_energy = float(post["energy"])
        post_pos = tuple(float(v) for v in post["position"])
        gained = float(payload["info"]["energy_gained"])
        spent = max(0.0, pre_energy - post_energy)
        distance = math.dist(pre_pos, post_pos)
        is_move = payload["action"]["kind"] == "move"
        if is_move:
            move_count += 1
            move_distance += distance
        distance_total += distance
        spent_total += spent
        gained_total += gained
        if steps <= EARLY_WINDOW:
            early["steps"] += 1
            early["spent"] += spent
            early["gained"] += gained
            early["distance"] += distance
            if is_move:
                early["moves"] += 1
                early["move_spent"] += spent
                early["move_distance"] += distance
        if steps <= AUX_WINDOW:
            aux["steps"] += 1
            aux["spent"] += spent
            aux["gained"] += gained
            aux["distance"] += distance
        pre_energy, pre_pos = post_energy, post_pos
        last_done = bool(payload["done"])
    if last_done is None:
        raise SystemExit(f"{path}: no step records")
    metrics = {
        "steps": steps,
        "survived": not last_done,
        "move_count": move_count,
        "move_distance_total": move_distance,
        "distance_total": distance_total,
        "mean_actual_step_length": (move_distance / move_count) if move_count else None,
        "energy_spent_total": spent_total,
        "energy_gained_total": gained_total,
        "energy_net_gain": gained_total - spent_total,
        "early20": {
            "steps": early["steps"],
            "spent": early["spent"],
            "gained": early["gained"],
            "distance": early["distance"],
            "unit_energy_cost_per_distance": (early["spent"] / early["distance"]) if early["distance"] > 0 else None,
            "move_step_spent": early["move_spent"],
            "unit_energy_cost_per_move_distance": (
                early["move_spent"] / early["move_distance"]
            ) if early["move_distance"] > 0 else None,
            "net_gain": early["gained"] - early["spent"],
        },
        "early100": {
            "steps": aux["steps"],
            "spent": aux["spent"],
            "gained": aux["gained"],
            "distance": aux["distance"],
            "unit_energy_cost_per_distance": (aux["spent"] / aux["distance"]) if aux["distance"] > 0 else None,
        },
    }
    return metrics


def load_arm(results: Path, key: str, directory: str) -> dict:
    arm_dir = results / directory
    summary = json.loads((arm_dir / "summary.json").read_text(encoding="utf-8"))
    protocol = summary["protocol"]
    assert protocol["seed_offset"] == EXPECTED_SEED_OFFSET, f"{key}: seed_offset"
    assert protocol["conditions"] == [CONDITION], f"{key}: conditions"
    assert protocol["n_per_condition"] == 80, f"{key}: n"
    assert protocol["horizon"] == 300, f"{key}: horizon"
    condition_record = next(c for c in summary["conditions"] if c["condition"] == CONDITION)
    lives = {}
    for path in sorted(arm_dir.glob(f"{CONDITION}_*.jsonl")):
        seed = int(path.stem.split("_")[-1])
        lives[seed] = life_metrics(path)
    assert len(lives) == 80, f"{key}: expected 80 lives, got {len(lives)}"
    assert sum(1 for life in lives.values() if life["survived"]) == condition_record["survived"], (
        f"{key}: survived count differs from the eval summary"
    )
    recomputed_mean = statistics.fmean(life["steps"] for life in lives.values())
    assert abs(recomputed_mean - condition_record["mean_steps"]) <= 0.001, f"{key}: mean steps"
    return {
        "directory": directory,
        "protocol": {
            "proposal_source": protocol["proposal_source"],
            "veto_enabled": protocol["veto_enabled"],
            "memory_walk_cost_per_unit": protocol["memory"]["walk_cost_per_unit"],
            "memory_trip_gate": protocol["memory"]["trip_gate"],
            "memory_trip_margin": protocol["memory"]["trip_margin"],
            "checkpoint": protocol["checkpoint"],
            "seed_offset": protocol["seed_offset"],
        },
        "summary_aggregate": condition_record,
        "lives": lives,
    }


def mean_or_none(values: list) -> float | None:
    present = [v for v in values if v is not None]
    return statistics.fmean(present) if present else None


def arm_aggregate(lives: dict) -> dict:
    return {
        "lives": len(lives),
        "survived": sum(1 for life in lives.values() if life["survived"]),
        "mean_steps": statistics.fmean(life["steps"] for life in lives.values()),
        "mean_actual_step_length": mean_or_none([life["mean_actual_step_length"] for life in lives.values()]),
        "unit_energy_cost_per_distance_early20": mean_or_none(
            [life["early20"]["unit_energy_cost_per_distance"] for life in lives.values()]
        ),
        "unit_energy_cost_per_distance_early100": mean_or_none(
            [life["early100"]["unit_energy_cost_per_distance"] for life in lives.values()]
        ),
        "mean_energy_net_gain": statistics.fmean(life["energy_net_gain"] for life in lives.values()),
        "mean_energy_gained_total": statistics.fmean(life["energy_gained_total"] for life in lives.values()),
        "mean_energy_spent_total": statistics.fmean(life["energy_spent_total"] for life in lives.values()),
    }


def paired_cell(a: dict, b: dict, metric: callable) -> dict:
    seeds = sorted(set(a) & set(b))
    assert len(seeds) == len(a) == len(b), "seed coverage differs across arms"
    diffs = [metric(a[s]) - metric(b[s]) for s in seeds]
    low, high = paired_bootstrap_ci(diffs)
    if low > 0:
        state = "pass"
    elif high < 0:
        state = "confirmed_failure"
    else:
        state = "indeterminate"
    return {
        "n": len(seeds),
        "mean_diff": statistics.fmean(diffs),
        "ci95": [low, high],
        "sd": statistics.stdev(diffs) if len(diffs) > 1 else 0.0,
        "three_state": state,
    }


def comparison(a: dict, b: dict, a_lives: dict, b_lives: dict) -> dict:
    cell = {
        "steps": paired_cell(a_lives, b_lives, lambda life: float(life["steps"])),
        "survived": paired_cell(a_lives, b_lives, lambda life: float(life["survived"])),
        "mean_actual_step_length": paired_cell(
            a_lives, b_lives, lambda life: float(life["mean_actual_step_length"] or 0.0)
        ),
        "unit_energy_cost_per_distance_early20": paired_cell(
            a_lives,
            b_lives,
            lambda life: float(life["early20"]["unit_energy_cost_per_distance"] or 0.0),
        ),
        "energy_net_gain": paired_cell(a_lives, b_lives, lambda life: float(life["energy_net_gain"])),
        "mean_steps": {a: arm_aggregate_value(a_lives), b: arm_aggregate_value(b_lives)},
    }
    return cell


def arm_aggregate_value(lives: dict) -> float:
    return statistics.fmean(life["steps"] for life in lives.values())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", default=str(ROOT / "results"))
    parser.add_argument("--out", default=None, help="default: results/h1b5_recal_comparisons.json")
    args = parser.parse_args()
    results = Path(args.results)
    out = Path(args.out) if args.out else results / "h1b5_recal_comparisons.json"

    arms = {}
    for key, directory in ARMS:
        arm = load_arm(results, key, directory)
        arms[key] = arm
        if key in MEMORY_COMBOS:
            assert arm["protocol"]["proposal_source"] == "memory", f"{key}: proposal_source"
            assert arm["protocol"]["veto_enabled"] is True, f"{key}: veto"
        elif key == "A_prime":
            assert arm["protocol"]["proposal_source"] == "table_reflex", f"{key}: proposal_source"
            assert arm["protocol"]["veto_enabled"] is True, f"{key}: veto"
        elif key == "B":
            assert arm["protocol"]["proposal_source"] == "table_reflex", f"{key}: proposal_source"
            assert arm["protocol"]["veto_enabled"] is False, f"{key}: veto"

    aggregates = {key: arm_aggregate(arm["lives"]) for key, arm in arms.items()}
    seeds = sorted(arms["A_prime"]["lives"])
    assert all(sorted(arm["lives"]) == seeds for arm in arms.values()), "seed sets differ"

    comparisons = {}
    for combo in MEMORY_COMBOS:
        comparisons[f"{combo}_vs_A_prime"] = comparison(combo, "A_prime", arms[combo]["lives"], arms["A_prime"]["lives"])
        comparisons[f"{combo}_vs_B"] = comparison(combo, "B", arms[combo]["lives"], arms["B"]["lives"])
    comparisons["A_prime_vs_B"] = comparison("A_prime", "B", arms["A_prime"]["lives"], arms["B"]["lives"])

    revival = {}
    for combo in MEMORY_COMBOS:
        cell = comparisons[f"{combo}_vs_A_prime"]["steps"]
        candidate = cell["ci95"][0] > 0 or (cell["mean_diff"] > 0 and cell["three_state"] != "confirmed_failure")
        revival[combo] = {
            "steps_mean_diff": cell["mean_diff"],
            "steps_ci95": cell["ci95"],
            "steps_three_state": cell["three_state"],
            "revival_candidate_vs_A_prime": candidate,
        }
    revival["any_candidate"] = any(entry["revival_candidate_vs_A_prime"] for entry in revival.values()
                                   if isinstance(entry, dict) and "revival_candidate_vs_A_prime" in entry)

    report = {
        "what": "docs/50 §B journey-economics recalibration pilot: paired comparisons and the "
                "reviewer-required per-life journey records, recomputed from the stored eval logs "
                "(no new evals); diagnostic-level — pilot numbers do not enter conclusions (docs/50 禁止事项)",
        "preregistration": "docs/50_对齐确认与再标定双pilot预注册.md §B",
        "date": "2026-10-31",
        "band": {
            "condition": CONDITION,
            "seed_offset": EXPECTED_SEED_OFFSET,
            "seeds": [seeds[0], seeds[-1]],
            "n": len(seeds),
            "horizon": 300,
            "checkpoint": arms["A_prime"]["protocol"]["checkpoint"],
        },
        "metric_definitions": {
            "steps": "count of step events in the life's episode log",
            "survived": "the last step record is not done (cross-checked against the eval summary aggregate)",
            "mean_actual_step_length": "sum of actual move displacements (post-position minus pre-position per "
                                       "move step) / number of move actions",
            "energy_spent": "sum of max(0, E[t-1] - E[t]) over consecutive observation.energy from the reset "
                            "state (realised passive + move costs; increases excluded)",
            "energy_gained": "sum of info.energy_gained (realised post-cap gain; the env records it only on a "
                             "forage that moved energy)",
            "energy_net_gain": "energy_gained_total - energy_spent_total",
            "unit_energy_cost_per_distance_early20": "early20 window spent / early20 window total displacement "
                                                     "(window = first 20 step events, truncated when the life "
                                                     "died earlier)",
            "unit_energy_cost_per_distance_early100": "same ratio over the first 100 step events (auxiliary, "
                                                      "more stable)",
            "pairing": "per-seed paired differences across arms; paired_bootstrap_ci imported from "
                       "scripts.episodic_action_probe (RNG 20261030, 20000 resamples), not copied",
            "diff_convention": "every 'X_vs_Y' cell is the per-seed paired diff X - Y; positive favours X",
        },
        "arms": {
            key: {
                "directory": arm["directory"],
                "protocol": arm["protocol"],
                "aggregate": aggregates[key],
                "lives": {str(seed): life for seed, life in sorted(arm["lives"].items())},
            }
            for key, arm in arms.items()
        },
        "comparisons": comparisons,
        "revival_rule_vs_A_prime": revival,
    }
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"written: {out}")
    for key in aggregates:
        agg = aggregates[key]
        print(f"{key:8s} survived {agg['survived']:2d}/{agg['lives']} mean_steps {agg['mean_steps']:7.2f} "
              f"step_len {agg['mean_actual_step_length']:.4f} unit_cost_e20 {agg['unit_energy_cost_per_distance_early20']:.3f} "
              f"net_gain {agg['mean_energy_net_gain']:+8.2f}")
    print("REVIVAL_RULE: " + json.dumps(revival, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
