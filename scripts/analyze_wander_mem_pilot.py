"""docs/58 §3 pilot interpretation numbers (diagnostic): paired CIs from the
ALREADY-COLLECTED two-arm eval logs plus the branch-census comparison — no new
eval runs, no existing file is modified. Arms: BASE (registered memory arm,
wander flag off) vs MEMWANDER (same + --wander-memory), checkpoint mlp_v5,
condition p_dynamics, seeds 981600-981679 (dev offset 981000).

Cells: MEMWANDER_vs_BASE on per-seed steps (the survival paired-difference
PRIMARY endpoint), plus the early20 mechanism quartet (forage_success,
energy_gained, energy_spent, damage_events) paired per seed, plus the branch
census comparison from the two replay_branch_census products (docs/52
composition for BASE; the wander-fallback split + fire rate for MEMWANDER;
the untouched memory-target-executed channel cross-checked).

diff convention: the cell is the paired diff MEMWANDER - BASE per seed (same
seed = same world across arms); positive favors MEMWANDER. three_state labels
follow analyze_h1b_step1.py: pass = CI entirely > 0, confirmed_failure = CI
entirely < 0, indeterminate = CI contains 0. paired_bootstrap_ci is imported
(registered RNG 20261030, 20000 resamples), not copied. Pilot numbers do not
enter conclusions (docs/58 §3 禁止事项).
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.episodic_action_probe import paired_bootstrap_ci  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402

ARMS = {"BASE": "neval_q2w_base_s981000", "MEMWANDER": "neval_q2w_memwander_s981000"}
CENSUS_FILES = {
    "BASE": "q2w_census_base_s981000.json",
    "MEMWANDER": "q2w_census_memwander_s981000.json",
}
REGRESSION_CENSUS = "q2w_regression_census_s979.json"
EARLY_WINDOW = 20
METRICS = ("forage_success", "energy_gained", "energy_spent", "damage_events")


def life_record(path: Path) -> dict:
    """One life's step count + first-20-step mechanism quartet from the event
    log (docs/48 §3 口径, recorded verbatim in the JSON):
    - window: the first EARLY_WINDOW step events of the life (truncated when
      the life died earlier);
    - forage_success: window steps with info.consumed_resource_id != null;
    - energy_gained: fsum of info.energy_gained — the env sets it only on a
      forage that actually moved energy (realized post-cap gain); rest gains
      are NOT recorded in that field;
    - energy_spent: realized observation.energy drops, sum(max(0, E[t-1] -
      E[t])) over consecutive observations from the reset state through the
      window's last step (passive + move costs as realized; increases never
      enter — forage gains are energy_gained, rest gains appear in neither);
    - damage_events: window steps whose observation.integrity is below the
      previous step's (binary per step, the ledger damage convention).
    """
    steps = 0
    prev_energy: float | None = None
    prev_integrity: float | None = None
    gained: list[float] = []
    spent = 0.0
    damage = 0
    for record in JsonlEventLog(path).read():
        payload = record["payload"]
        if record["event_type"] == "reset":
            obs = payload["observation"]
            prev_energy = float(obs["energy"])
            prev_integrity = float(obs["integrity"])
            continue
        if record["event_type"] != "step":
            continue
        steps += 1
        obs = payload["observation"]
        energy = float(obs["energy"])
        integrity = float(obs["integrity"])
        if steps <= EARLY_WINDOW:
            gained.append(float(payload["info"]["energy_gained"]))
            if prev_energy is not None and energy < prev_energy:
                spent += prev_energy - energy
            if prev_integrity is not None and integrity < prev_integrity:
                damage += 1
        prev_energy, prev_integrity = energy, integrity
    return {
        "steps": steps,
        "forage_success": sum(1 for g in gained if g > 0.0),
        "energy_gained": math.fsum(gained),
        "energy_spent": spent,
        "damage_events": damage,
    }


def per_seed_metrics(logs_dir: Path) -> dict[int, dict]:
    out = {}
    for path in sorted(Path(logs_dir).glob("p_dynamics_*.jsonl")):
        out[int(path.stem.split("_")[-1])] = life_record(path)
    if not out:
        raise SystemExit(f"no p_dynamics_*.jsonl in {logs_dir}")
    return out


def paired_series(a: dict[int, float], b: dict[int, float]) -> dict:
    seeds = sorted(set(a) & set(b))
    diffs = [a[s] - b[s] for s in seeds]
    low, high = paired_bootstrap_ci(diffs)
    return {
        "n": len(seeds),
        "mean_diff": round(statistics.fmean(diffs), 4),
        "ci95": [round(low, 4), round(high, 4)],
        "sd": round(statistics.stdev(diffs), 4) if len(seeds) > 1 else 0.0,
        "three_state": (
            "pass" if low > 0 else "confirmed_failure" if high < 0 else "indeterminate"
        ),
    }


def survived_from_summary(path: Path) -> int:
    summary = json.loads(Path(path).read_text(encoding="utf-8"))
    return int(summary["conditions"][0]["survived"])


def census_block(res: Path) -> dict:
    out: dict = {}
    for arm, filename in CENSUS_FILES.items():
        path = res / filename
        if not path.exists():
            out[arm] = {"missing": str(filename)}
            continue
        census = json.loads(path.read_text(encoding="utf-8"))
        aggregate = census["aggregate"]
        counts = aggregate["branch_counts"]
        wander = counts["branch_wander_fallback"]
        out[arm] = {
            "acceptance_all_match": census["acceptance"]["all_match"],
            "lives_matched": census["acceptance"]["lives_matched"],
            "lives_total": census["acceptance"]["lives_total"],
            "acts_compared": census["acceptance"]["acts_compared"],
            "aggregate": {
                "desired_index_calls": aggregate["desired_index_calls"],
                "branch_counts": counts,
                "shares_of_calls": aggregate["shares_of_calls"],
            },
            "wander_split": {
                "guided": counts["branch_wander_memory_guided"],
                "blind": counts["branch_wander_blind"],
                "wander_fallback": wander,
                "partition_holds": (
                    counts["branch_wander_memory_guided"] + counts["branch_wander_blind"]
                    == wander
                ),
                "guided_share_of_wander": (
                    counts["branch_wander_memory_guided"] / wander if wander else 0.0
                ),
            },
        }
    return out


def main() -> int:
    res = ROOT / "results"

    per_dir = {arm: per_seed_metrics(res / dirname) for arm, dirname in ARMS.items()}

    steps = {arm: {s: v["steps"] for s, v in per_dir[arm].items()} for arm in ARMS}
    primary = paired_series(steps["MEMWANDER"], steps["BASE"])
    primary["mean_steps"] = {
        arm: round(statistics.fmean(steps[arm].values()), 3) for arm in ARMS
    }
    primary["survived_counts"] = {
        arm: survived_from_summary(res / dirname / "summary.json")
        for arm, dirname in ARMS.items()
    }

    per_arm_means = {}
    for arm in ARMS:
        lives = per_dir[arm]
        per_arm_means[arm] = {
            "n_lives": len(lives),
            "lives_under_20": sum(
                1 for v in lives.values() if v["steps"] < EARLY_WINDOW
            ),
            **{
                metric: round(
                    statistics.fmean(v[metric] for v in lives.values()), 4
                )
                for metric in METRICS
            },
        }
    early20 = {
        "per_arm_means": per_arm_means,
        **{
            metric: paired_series(
                {s: v[metric] for s, v in per_dir["MEMWANDER"].items()},
                {s: v[metric] for s, v in per_dir["BASE"].items()},
            )
            for metric in METRICS
        },
    }

    censuses = census_block(res)
    regression_path = res / REGRESSION_CENSUS
    regression = None
    if regression_path.exists():
        reg = json.loads(regression_path.read_text(encoding="utf-8"))
        regression = {
            "source": reg["source"],
            "acceptance": {
                key: reg["acceptance"][key]
                for key in (
                    "lives_total", "lives_matched", "lives_steps_survival_consistent",
                    "acts_compared", "all_match",
                )
            },
            "aggregate_branch_counts": reg["aggregate"]["branch_counts"],
            "aggregate_shares": reg["aggregate"]["shares_of_calls"],
        }

    result = {
        "what": (
            "docs/58 §3 two-arm pilot interpretation numbers (BASE vs "
            "MEMWANDER), recomputed from stored eval logs + branch censuses; "
            "diagnostic-level — pilot numbers do not enter conclusions "
            "(docs/58 §3 禁止事项)"
        ),
        "diff_convention": (
            "the cell is the per-seed paired diff MEMWANDER - BASE (same seed "
            "= same world across arms); positive favors MEMWANDER. "
            "three_state on the 95% CI of the mean diff: pass = CI entirely "
            "> 0, confirmed_failure = CI entirely < 0, indeterminate = CI "
            "contains 0"
        ),
        "primary_endpoint": primary,
        "early20_definitions": {
            "window": "first 20 step events of each life, truncated when the life died earlier",
            "forage_success": "count of window steps with info.consumed_resource_id != null",
            "energy_gained": (
                "math.fsum of info.energy_gained over the window; the env sets "
                "that field only on a forage that actually moved energy "
                "(realized post-cap gain) — rest gains are not recorded there"
            ),
            "energy_spent": (
                "sum(max(0, E[t-1] - E[t])) over consecutive observation.energy "
                "from the reset state through the window's last step — realized "
                "passive + move costs; increases excluded (forage gains are "
                "energy_gained; rest gains appear in neither field)"
            ),
            "damage_events": (
                "count of window steps whose observation.integrity is below the "
                "previous step's (binary per step, the ledger damage convention)"
            ),
            "pairing": (
                "per-seed paired differences across arms; paired_bootstrap_ci "
                "imported from scripts.episodic_action_probe (RNG 20261030, "
                "20000 resamples), not copied"
            ),
        },
        "early20": early20,
        "branch_census_comparison": censuses,
        "fire_gate": {
            "criterion": (
                "MEMWANDER branch_wander_memory_guided > 0 and guided + blind = "
                "wander_fallback (docs/58 §3 机制判据 1: 开火门)"
            ),
            "guided_total": (
                censuses["MEMWANDER"].get("wander_split", {}).get("guided")
                if isinstance(censuses["MEMWANDER"], dict) else None
            ),
            "partition_holds": (
                censuses["MEMWANDER"].get("wander_split", {}).get("partition_holds")
                if isinstance(censuses["MEMWANDER"], dict) else None
            ),
        },
        "default_path_regression_979": regression,
    }
    out = res / "wander_mem_pilot_comparisons.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print("== primary endpoint: steps paired diff (MEMWANDER - BASE) ==")
    print(
        f"mean_diff {primary['mean_diff']} ci95 {primary['ci95']} -> "
        f"{primary['three_state']} (mean {primary['mean_steps']}, "
        f"survived {primary['survived_counts']})"
    )
    print("== early20 per-arm means ==")
    for arm in ARMS:
        print(arm, json.dumps(early20["per_arm_means"][arm]))
    print("== early20 paired cells ==")
    for metric in METRICS:
        cell = early20[metric]
        print(f"{metric}: mean_diff {cell['mean_diff']} ci95 {cell['ci95']} -> {cell['three_state']}")
    print("== branch census comparison ==")
    for arm in ARMS:
        print(arm, json.dumps(censuses[arm].get("wander_split", censuses[arm])))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
