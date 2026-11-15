"""docs/62 §6 rework (continue) -- provisional paired comparison recomputed from
raw episode logs, C-TR vs A', for all seven conditions.

This is a CROSS-CHECK, not the registered analyzer. It exists because the
stored ``results/h1v2gen_comparisons.json`` (mtime 15:33) predates the corrected
v2 A' rerun (16:32) and still carries the §5 numbers. The registered
``scripts/analyze_h1v2gen.py`` remains authoritative for the formal verdict and
the early20 protection quartet (it needs the full environment; this script is
stdlib-only).

Method (all log-derived, one code path for both arms):
  * steps     = number of ``step`` events (validated == A' summary ``steps``);
  * survived  = final step's observation.alive;
  * damage    = integrity-decrease count vs the reset baseline (per hundred).
Paired per seed (C-TR − A', same seed); percentile bootstrap 95% CI.
Output: results/h1v2gen_aprime_comparison_recompute_PROVISIONAL.json
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.recompute_aprime_damage import (  # noqa: E402
    CONDITIONS,
    RESULTS,
    a_seed,
    bootstrap_ci,
    ctr_seed,
    damage_from_log,
    index_seeds,
)


def steps_state(low: float, high: float) -> str:
    if low > 0:
        return "pass"           # C-TR strictly better
    if high < 0:
        return "confirmed_failure"  # C-TR strictly worse
    return "indeterminate"


def mean_ci(values: list[float]) -> tuple[float, float, float]:
    low, high = bootstrap_ci(values)
    return statistics.fmean(values), low, high


def main() -> int:
    report = {
        "what": "PROVISIONAL paired C-TR vs A' recompute from raw logs (docs/62 §6 rework continue)",
        "authority": "cross-check only; scripts/analyze_h1v2gen.py remains the registered analyzer",
        "note": "steps/survival/damage only; early20 protection quartet not recomputed here",
        "conditions": {},
    }
    header = (f"{'condition':20s} {'n':>4s} {'ctr_stp':>8s} {'a_stp':>8s} {'stp_diff':>9s} "
              f"{'CI':>18s} {'state':>18s} {'surv_diff':>9s} {'dmg_diff':>9s}")
    print(header)
    for cond, (a_dir, c_dir) in CONDITIONS.items():
        a_map = index_seeds(RESULTS / a_dir, "target-*.jsonl", a_seed)
        c_map = index_seeds(RESULTS / c_dir, f"{cond}_*.jsonl", ctr_seed)
        seeds = sorted(set(a_map) & set(c_map))
        if not seeds:
            print(f"{cond:20s}  -- no paired logs")
            continue
        st_diffs, sv_diffs, dm_diffs = [], [], []
        ctr_steps, a_steps = [], []
        ctr_surv, a_surv = [], []
        for seed in seeds:
            a = damage_from_log(a_map[seed])
            c = damage_from_log(c_map[seed])
            st_diffs.append(c["steps"] - a["steps"])
            sv_diffs.append(float(c["survived"]) - float(a["survived"]))
            dm_diffs.append(c["damage_events_per_hundred"] - a["damage_events_per_hundred"])
            ctr_steps.append(c["steps"]); a_steps.append(a["steps"])
            ctr_surv.append(float(c["survived"])); a_surv.append(float(a["survived"]))
        st_mean, st_lo, st_hi = mean_ci(st_diffs)
        sv_mean, sv_lo, sv_hi = mean_ci(sv_diffs)
        dm_mean, dm_lo, dm_hi = mean_ci(dm_diffs)
        state = steps_state(st_lo, st_hi)

        # cross-check A' steps mean against the stored summary
        sum_chk = "n/a"
        sp = RESULTS / a_dir / "summary.json"
        if sp.exists():
            stored = json.loads(sp.read_text(encoding="utf-8"))["summary"]["mean_steps"]
            sum_chk = "OK" if abs(stored - statistics.fmean(a_steps)) < 1e-6 else f"DRIFT({stored:.3f})"

        report["conditions"][cond] = {
            "n": len(seeds),
            "ctr_mean_steps": statistics.fmean(ctr_steps),
            "a_mean_steps": statistics.fmean(a_steps),
            "steps_diff": st_mean, "steps_ci95": [st_lo, st_hi], "steps_state": state,
            "ctr_survival_rate": statistics.fmean(ctr_surv),
            "a_survival_rate": statistics.fmean(a_surv),
            "survival_diff": sv_mean, "survival_ci95": [sv_lo, sv_hi],
            "damage_rate_diff": dm_mean, "damage_ci95": [dm_lo, dm_hi],
            "a_steps_summary_check": sum_chk,
        }
        print(f"{cond:20s} {len(seeds):4d} {statistics.fmean(ctr_steps):8.3f} "
              f"{statistics.fmean(a_steps):8.3f} {st_mean:9.3f} [{st_lo:7.3f},{st_hi:7.3f}] "
              f"{state:>18s} {sv_mean:9.4f} {dm_mean:9.4f}  ({sum_chk})")

    out = RESULTS / "h1v2gen_aprime_comparison_recompute_PROVISIONAL.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
