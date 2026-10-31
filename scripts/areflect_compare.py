"""docs/55 §3 paired comparison: FEMA-akoff (A1) and A0 vs A-prime, per seed.

Mechanical rule (docs/55): primary endpoint = paired survival difference
(A1 - A', n=3000, paired_bootstrap_ci) three states; secondary endpoint =
paired damage-rate difference three states. Same for A0 vs A'. Differences
are computed on the server from

- A1/A0: results/episodic_femacomp_fema_akoff_merged/summary.json (pairs),
  the registered femacomp product, not rerun;
- A':  results/areflect_cross_world/summary.json (per_seed), this preregistered
  new run, chain-verified and 100% replayed before analysis.

Three states per endpoint (CI excludes 0 -> directional; contains 0 ->
indeterminate). For steps, positive difference = the arm outlives A'. For the
damage rate, positive difference = the arm is damaged more often than A'
(worse). No aggregation beyond the two registered endpoints: the primary
three state is the survival one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402

MERGED = PROJECT_ROOT / "results" / "episodic_femacomp_fema_akoff_merged" / "summary.json"
AREFLECT = PROJECT_ROOT / "results" / "areflect_cross_world" / "summary.json"


def three_state_steps(differences: list[float]) -> str:
    """CI of paired step differences; positive = the arm outlives A-prime."""
    low, high = paired_bootstrap_ci(differences)
    if low > 0:
        return "pass"
    if high < 0:
        return "confirmed_failure"
    return "indeterminate"


def three_state_damage(differences: list[float]) -> str:
    """CI of paired damage-rate differences; positive = the arm damaged more (worse)."""
    low, high = paired_bootstrap_ci(differences)
    if high < 0:
        return "pass"
    if low > 0:
        return "confirmed_failure"
    return "indeterminate"


def endpoint(differences: list[float]) -> dict:
    low, high = paired_bootstrap_ci(differences)
    variance = statistics.fmean([(d - statistics.fmean(differences)) ** 2 for d in differences])
    return {
        "difference_mean": statistics.fmean(differences),
        "difference_ci95": [low, high],
        "difference_paired_sd": variance ** 0.5,
        "n": len(differences),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--merged", default=str(MERGED))
    parser.add_argument("--areflect", default=str(AREFLECT))
    parser.add_argument("--out", default=str(PROJECT_ROOT / "results" / "areflect_comparisons.json"))
    args = parser.parse_args()

    merged = json.loads(Path(args.merged).read_text(encoding="utf-8"))
    areflect = json.loads(Path(args.areflect).read_text(encoding="utf-8"))

    protocol = areflect["protocol"]
    seed_range = protocol["target_seed_range"]
    expected = list(range(seed_range[0], seed_range[1] + 1))
    if protocol["mode"] != "formal" or not areflect["summary"]["all_episode_chains_verified"] \
            or not areflect["summary"]["all_replayed"]:
        raise SystemExit("A-prime summary is not a verified formal run")
    if len(merged["pairs"]) != len(expected) or len(areflect["per_seed"]) != len(expected):
        raise SystemExit(f"pair count mismatch: merged {len(merged['pairs'])}, areflect {len(areflect['per_seed'])}, expected {len(expected)}")

    a1 = {pair["A1"]["seed"]: pair["A1"] for pair in merged["pairs"]}
    a0 = {pair["A0"]["seed"]: pair["A0"] for pair in merged["pairs"]}
    aprime = {record["seed"]: record for record in areflect["per_seed"]}
    if sorted(a1) != expected or sorted(a0) != expected or sorted(aprime) != expected:
        raise SystemExit("seed sets do not match the registered target band")

    comparisons = {}
    for name, arm, records in (
        ("A1_fema_akoff_vs_aprime", "A1", a1),
        ("A0_no_memory_vs_aprime", "A0", a0),
    ):
        steps_diff = [records[seed]["steps"] - aprime[seed]["steps"] for seed in expected]
        rate_diff = [
            records[seed]["damage_events_per_hundred"] - aprime[seed]["damage_events_per_hundred"]
            for seed in expected
        ]
        steps = endpoint(steps_diff)
        rate = endpoint(rate_diff)
        comparisons[name] = {
            "arm": arm,
            "arm_mean_steps": statistics.fmean(records[seed]["steps"] for seed in expected),
            "arm_median_steps": statistics.median(records[seed]["steps"] for seed in expected),
            "arm_survived": sum(records[seed]["steps"] == merged["protocol"]["horizon"] for seed in expected),
            "arm_mean_damage_events_per_hundred": statistics.fmean(
                records[seed]["damage_events_per_hundred"] for seed in expected
            ),
            "arm_total_damage_events": sum(records[seed]["damage_events"] for seed in expected),
            "aprime_mean_steps": areflect["summary"]["mean_steps"],
            "aprime_median_steps": areflect["summary"]["median_steps"],
            "aprime_survived": areflect["summary"]["survived"],
            "aprime_mean_damage_events_per_hundred": areflect["summary"]["mean_damage_events_per_hundred"],
            "aprime_total_damage_events": areflect["summary"]["total_damage_events"],
            "primary_survival_steps": {
                "difference": f"{arm}.steps - A_prime.steps",
                **steps,
                "three_state": three_state_steps(steps_diff),
            },
            "secondary_damage_rate": {
                "difference": f"{arm}.damage_events_per_hundred - A_prime.damage_events_per_hundred",
                **rate,
                "three_state": three_state_damage(rate_diff),
            },
        }

    payload = {
        "protocol": {
            "preregistration": "docs/55_FEMA-akoff同协议A-prime配对比较预注册.md",
            "condition": "cross_world_p_hazard_without_geometric_veto_v4",
            "horizon": merged["protocol"]["horizon"],
            "target_seed_range": merged["protocol"]["target_seed_range"],
            "pairs": len(expected),
            "merged_summary": str(Path(args.merged).relative_to(PROJECT_ROOT)),
            "merged_summary_sha256": hashlib.sha256(Path(args.merged).read_bytes()).hexdigest(),
            "areflect_summary": str(Path(args.areflect).relative_to(PROJECT_ROOT)),
            "areflect_summary_sha256": hashlib.sha256(Path(args.areflect).read_bytes()).hexdigest(),
            "bootstrap": "scripts.episodic_action_probe.paired_bootstrap_ci (frozen, seed 20261030, 20000 resamples)",
            "primary_endpoint": "paired steps difference (A1 - A', A0 - A'), three states",
            "secondary_endpoint": "paired damage_events_per_hundred difference, three states",
        },
        "comparisons": comparisons,
    }
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["comparisons"], ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
