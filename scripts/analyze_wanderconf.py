"""docs/59 formal reproduction comparison numbers (mechanical; no interpretation).

Consumes ONLY this run's products (written by q2w_wanderconf_s983_driver.sh):
- target lives: results/neval_wanderconf_{base,memwander}/slice00..slice17
  (18 slices x 50 lives each, seeds 985000..985899, one slice per 50-seed block)
- train lives:  results/neval_wanderconf_train_{base,memwander}/slice00..slice17
  (each arm's own train-world lives, seeds 983000..983899 — archived per
  docs/59 §2, NOT in the target pairing)
- branch censuses: results/q2w_census_wconf_{base,memwander}_sliceXX.json

diff convention: the cell is the per-seed paired diff MEMWANDER - BASE (same
seed = same world across arms); positive favors MEMWANDER. three_state on the
95% CI of the mean diff: pass = CI entirely > 0, confirmed_failure = CI
entirely < 0, indeterminate = CI contains 0. paired_bootstrap_ci is imported
from scripts.episodic_action_probe (registered RNG 20261030, 20000 resamples),
not copied; the early20 quartet parser life_record is imported from
scripts.analyze_wander_mem_pilot so the docs/58 口径 has one implementation.

Full precision: no rounding anywhere in this file (slice mean_steps_summary is
the eval's recorded 3-decimal value, kept beside the full-precision recompute).

Fail-closed: every slice's summary protocol block is checked against the
registered docs/59 §2 configuration before any number is produced; any
violation aborts the analysis with a nonzero exit and no output JSON.

docs/59 §3/§4: 判读归主会话 — this script writes numbers and mechanical labels
only; it never names a verdict.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.analyze_wander_mem_pilot import EARLY_WINDOW, METRICS, life_record  # noqa: E402
from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402

N_SLICES = 18
PAIRS_PER_SLICE = 50
ARMS = {"BASE": "neval_wanderconf_base", "MEMWANDER": "neval_wanderconf_memwander"}
TRAIN_DIRS = {
    "BASE": "neval_wanderconf_train_base",
    "MEMWANDER": "neval_wanderconf_train_memwander",
}
TARGET_BAND = (985000, 985899)
TRAIN_BAND = (983000, 983899)
TARGET_OFFSET0 = 984400  # slice i -> 984400 + 50*i (band start 600 + offset)
TRAIN_OFFSET0 = 982400
CHECKPOINT = "results/neural_train_mlp_v5/life.json"
MEMORY_PARAMS = {
    "tau": 150.0,
    "trip_gate": 2.0,
    "trip_margin": 5.0,
    "trip_confidence": 0.5,
    "walk_cost_per_unit": 2.5,
}


def check_protocol(summary: dict, slice_index: int, kind: str, arm: str) -> dict:
    """docs/59 §2 protocol verification, fail-closed (per eval-run summary)."""
    expected_offset = (TARGET_OFFSET0 if kind == "target" else TRAIN_OFFSET0) + 50 * slice_index
    expect_wander = arm == "MEMWANDER"
    p = summary["protocol"]
    checks = {
        "checkpoint": p["checkpoint"] == CHECKPOINT,
        "conditions": p["conditions"] == ["p_dynamics"],
        "n_per_condition": p["n_per_condition"] == PAIRS_PER_SLICE,
        "horizon": p["horizon"] == 300,
        "policy": p["policy"] == "constraint",
        "proposal_source": p["proposal_source"] == "memory",
        "always_veto": bool(p["veto_enabled"])
        and p["veto_gate_threshold"] is None
        and p.get("bucket_gate_ratio") is None,
        "seed_offset": p["seed_offset"] == expected_offset,
        "memory_params": all(p["memory"][k] == v for k, v in MEMORY_PARAMS.items()),
        "wander_memory": bool(p.get("wander_memory", False)) == expect_wander,
        "signature_stable": summary["model_signature"] == summary["model_signature_end"],
        "episodes": summary["conditions"][0]["episodes"] == PAIRS_PER_SLICE,
    }
    bad = [name for name, ok in checks.items() if not ok]
    if bad:
        raise SystemExit(
            f"protocol violation: {arm}/{kind}/slice{slice_index:02d}: {bad}"
        )
    return checks


def collect_slices(res: Path, dirname: str, kind: str, arm: str):
    per_seed: dict[int, dict] = {}
    slices = []
    for i in range(N_SLICES):
        sdir = res / dirname / f"slice{i:02d}"
        summary_path = sdir / "summary.json"
        if not summary_path.exists():
            raise SystemExit(f"missing slice summary: {summary_path}")
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        checks = check_protocol(summary, i, kind, arm)
        record = summary["conditions"][0]
        band0 = TARGET_BAND[0] if kind == "target" else TRAIN_BAND[0]
        expected_seeds = set(range(band0 + 50 * i, band0 + 50 * i + PAIRS_PER_SLICE))
        lives: dict[int, dict] = {}
        for log_path in sorted(sdir.glob("p_dynamics_*.jsonl")):
            seed = int(log_path.stem.split("_")[-1])
            lives[seed] = life_record(log_path)
        if set(lives) != expected_seeds:
            missing = sorted(expected_seeds - set(lives))
            extra = sorted(set(lives) - expected_seeds)
            raise SystemExit(
                f"seed set mismatch in {sdir}: missing {missing[:5]} extra {extra[:5]}"
            )
        per_seed.update(lives)
        slices.append(
            {
                "slice": i,
                "dir": str(sdir.relative_to(res)),
                "episodes": record["episodes"],
                "survived": record["survived"],
                "mean_steps_summary": record["mean_steps"],
                "mean_steps_full": statistics.fmean(v["steps"] for v in lives.values()),
                "protocol_checks": checks,
            }
        )
    return per_seed, slices


def paired_cell(diff_by_seed: dict[int, float]) -> dict:
    seeds = sorted(diff_by_seed)
    diffs = [diff_by_seed[s] for s in seeds]
    low, high = paired_bootstrap_ci(diffs)
    return {
        "n": len(diffs),
        "mean_diff": statistics.fmean(diffs),
        "ci95": [low, high],
        "sd_diff": statistics.stdev(diffs) if len(diffs) > 1 else 0.0,
        "three_state": (
            "pass" if low > 0 else "confirmed_failure" if high < 0 else "indeterminate"
        ),
    }


def aggregate_censuses(res: Path, arm: str) -> dict:
    per_slice = []
    totals = {name: 0 for name in (
        "branch_visible_food_direct",
        "branch_affordable_called",
        "branch_rejected_cost",
        "branch_rejected_confidence",
        "branch_memory_target_executed",
        "branch_rest_fallback",
        "branch_wander_fallback",
        "branch_wander_memory_guided",
        "branch_wander_blind",
    )}
    acts_compared = 0
    for i in range(N_SLICES):
        path = res / f"q2w_census_wconf_{arm.lower()}_slice{i:02d}.json"
        if not path.exists():
            raise SystemExit(f"missing census: {path}")
        census = json.loads(path.read_text(encoding="utf-8"))
        counts = census["aggregate"]["branch_counts"]
        for name in totals:
            totals[name] += counts[name]
        acts_compared += census["acceptance"]["acts_compared"]
        per_slice.append(
            {
                "slice": i,
                "all_match": census["acceptance"]["all_match"],
                "lives_matched": census["acceptance"]["lives_matched"],
                "lives_total": census["acceptance"]["lives_total"],
                "partition_holds": (
                    counts["branch_wander_memory_guided"] + counts["branch_wander_blind"]
                    == counts["branch_wander_fallback"]
                ),
                "branch_counts": counts,
            }
        )
    wander = totals["branch_wander_fallback"]
    guided = totals["branch_wander_memory_guided"]
    blind = totals["branch_wander_blind"]
    return {
        "per_slice": per_slice,
        "aggregate_branch_counts": totals,
        "acts_compared": acts_compared,
        "wander_split": {
            "guided": guided,
            "blind": blind,
            "wander_fallback": wander,
            "partition_holds": guided + blind == wander,
            "fire_rate": (guided / wander) if wander else 0.0,
        },
    }


def main() -> int:
    res = ROOT / "results"

    target = {}
    slices = {}
    for arm, dirname in ARMS.items():
        target[arm], slices[arm] = collect_slices(res, dirname, "target", arm)

    base_seeds = set(target["BASE"])
    if base_seeds != set(target["MEMWANDER"]):
        raise SystemExit("target seed sets differ across arms — pairing broken")
    if base_seeds != set(range(TARGET_BAND[0], TARGET_BAND[1] + 1)):
        raise SystemExit("target seed coverage != docs/59 §2 band 985000-985899")

    seeds = sorted(base_seeds)
    primary = paired_cell(
        {s: target["MEMWANDER"][s]["steps"] - target["BASE"][s]["steps"] for s in seeds}
    )
    primary_full = {
        **primary,
        "mean_steps": {
            arm: statistics.fmean(v["steps"] for v in target[arm].values())
            for arm in ARMS
        },
        "survived": {
            arm: sum(sl["survived"] for sl in slices[arm]) for arm in ARMS
        },
        "max_steps": {
            arm: max(v["steps"] for v in target[arm].values()) for arm in ARMS
        },
    }

    early20 = {
        "per_arm_means": {
            arm: {
                "n_lives": len(target[arm]),
                "lives_under_20": sum(
                    1 for v in target[arm].values() if v["steps"] < EARLY_WINDOW
                ),
                **{
                    metric: statistics.fmean(v[metric] for v in target[arm].values())
                    for metric in METRICS
                },
            }
            for arm in ARMS
        },
        **{
            metric: paired_cell(
                {s: target["MEMWANDER"][s][metric] - target["BASE"][s][metric] for s in seeds}
            )
            for metric in METRICS
        },
    }

    census_memwander = aggregate_censuses(res, "MEMWANDER")
    census_base = aggregate_censuses(res, "BASE")
    fire_gate = {
        "criterion": (
            "MEMWANDER branch_wander_memory_guided > 0 and guided + blind = "
            "wander_fallback (docs/59 §3 保护终点: 开火率 > 0 机制参与门)"
        ),
        "fire_rate": census_memwander["wander_split"]["fire_rate"],
        "guided_total": census_memwander["wander_split"]["guided"],
        "partition_holds": census_memwander["wander_split"]["partition_holds"],
        "guided_positive": census_memwander["wander_split"]["guided"] > 0,
        "flag_off_acceptance_base": {
            "guided": census_base["wander_split"]["guided"],
            "blind": census_base["wander_split"]["blind"],
            "both_zero": (
                census_base["wander_split"]["guided"] == 0
                and census_base["wander_split"]["blind"] == 0
            ),
            "all_match_all_slices": all(s["all_match"] for s in census_base["per_slice"]),
        },
    }

    train = {}
    for arm, dirname in TRAIN_DIRS.items():
        train_per_seed, train_slices = collect_slices(res, dirname, "train", arm)
        if set(train_per_seed) != set(range(TRAIN_BAND[0], TRAIN_BAND[1] + 1)):
            raise SystemExit(f"train seed coverage mismatch: {arm}")
        train[arm] = {
            "n_lives": len(train_per_seed),
            "seed_band": list(TRAIN_BAND),
            "survived": sum(sl["survived"] for sl in train_slices),
            "mean_steps_full": statistics.fmean(
                v["steps"] for v in train_per_seed.values()
            ),
            "role": (
                "archived train-world lives, the arm's own flag (docs/59 §2 "
                "各自训练命); NOT in the target pairing"
            ),
            "slices": train_slices,
        }

    result = {
        "what": (
            "docs/59 formal reproduction comparison numbers (BASE vs MEMWANDER, "
            "18 slices x 50 pairs per arm, target seeds 985000-985899); "
            "mechanical outputs only — interpretation belongs to the main "
            "session (docs/59 §3/§4)"
        ),
        "diff_convention": (
            "the cell is the per-seed paired diff MEMWANDER - BASE (same seed "
            "= same world across arms); positive favors MEMWANDER. "
            "three_state on the 95% CI of the mean diff: pass = CI entirely "
            "> 0, confirmed_failure = CI entirely < 0, indeterminate = CI "
            "contains 0 (paired_bootstrap_ci, RNG 20261030, 20000 resamples)"
        ),
        "registration": {
            "docs": "docs/59_wander-mem正式复现预注册.md",
            "arms": {
                "BASE": "--proposal-source memory (wander_memory off)",
                "MEMWANDER": "--proposal-source memory --wander-memory",
            },
            "target_seed_band": list(TARGET_BAND),
            "train_seed_band": list(TRAIN_BAND),
            "n_pairs": len(seeds),
            "slices": N_SLICES,
            "pairs_per_slice": PAIRS_PER_SLICE,
            "checkpoint": CHECKPOINT,
            "condition": "p_dynamics",
            "horizon": 300,
        },
        "slice_completion": {arm: slices[arm] for arm in ARMS},
        "primary_endpoint": primary_full,
        "early20_definitions": {
            "window": (
                "first 20 step events of each life, truncated when the life "
                "died earlier (docs/48 §3 口径, parser shared with docs/58)"
            ),
            "forage_success": "count of window steps with info.consumed_resource_id != null",
            "energy_gained": (
                "math.fsum of info.energy_gained over the window; the env sets "
                "that field only on a forage that actually moved energy"
            ),
            "energy_spent": (
                "sum(max(0, E[t-1] - E[t])) over consecutive observation.energy "
                "from the reset state through the window's last step"
            ),
            "damage_events": (
                "count of window steps whose observation.integrity is below "
                "the previous step's (binary per step)"
            ),
            "pairing": "per-seed paired differences across arms",
        },
        "early20": early20,
        "fire_gate": fire_gate,
        "census_memwander": census_memwander,
        "train_lives": train,
    }
    out = res / "wanderconf_comparisons.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print("== slice completion (target) ==")
    for arm in ARMS:
        for sl in slices[arm]:
            print(
                f"{arm} slice{sl['slice']:02d}: episodes {sl['episodes']} "
                f"survived {sl['survived']} mean_steps {sl['mean_steps_full']}"
            )
    print("== primary endpoint: steps paired diff (MEMWANDER - BASE), n=900 ==")
    print(
        f"mean_diff {primary_full['mean_diff']} ci95 {primary_full['ci95']} -> "
        f"{primary_full['three_state']}"
    )
    print(f"mean_steps {primary_full['mean_steps']} survived {primary_full['survived']}")
    print("== early20 paired cells ==")
    for metric in METRICS:
        cell = early20[metric]
        print(
            f"{metric}: mean_diff {cell['mean_diff']} ci95 {cell['ci95']} -> "
            f"{cell['three_state']}"
        )
    print("== fire gate ==")
    print(json.dumps(fire_gate, indent=2))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
