"""Pooled analysis for Step B' runs (docs/26 §8 criteria).

Merges one or more Step B' output directories (pilot + extensions), pools the
paired per-life deltas, computes the registered verdict from the PAIRED
t-interval — the piece the training script itself does not emit:

  * Δ_online = mean(C) − mean(B3) over lives;
  * 95% CI = mean ± t_{0.975, n−1} · sd/√n;
  * CI lower bound > 0 AND effect ≥ 20% of the B3 mean  → 成立;
  * CI upper bound < 20% effect                          → 不成立;
  * otherwise                                            → 不可判定.

Usage:
    ./venv_std/bin/python scripts/analyze_step_b_prime.py \
        results/phase2_step_b_prime_pilot_v1 [results/phase2_step_b_prime_ext_v1 ...]
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

# Two-sided 95% t quantiles for the paired-delta degrees of freedom.
T_975 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
    8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160,
    14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093,
}


def main() -> None:
    dirs = [Path(a) for a in sys.argv[1:]]
    if not dirs:
        raise SystemExit(__doc__)
    lives = []
    for directory in dirs:
        summary = directory / "summary.json"
        if not summary.exists():
            print(f"skip {directory}: no summary.json")
            continue
        data = json.loads(summary.read_text(encoding="utf-8"))
        lives.extend(data["lives"])
        print(f"{directory}: {len(data['lives'])} lives")

    pair_ids = sorted({life["pair_seed"] for life in lives})
    paired = []
    skipped = []
    for pair in pair_ids:
        c = [l for l in lives if l["pair_seed"] == pair and l["arm"] == "C_full"]
        b3 = [l for l in lives if l["pair_seed"] == pair and l["arm"] == "B3_paused"]
        if len(c) == 1 and len(b3) == 1:
            paired.append(c[0]["probe_median_p_dynamics"] - b3[0]["probe_median_p_dynamics"])
        else:
            skipped.append(pair)
    if skipped:
        print(f"incomplete pairs skipped: {skipped}")

    n = len(paired)
    if n < 2:
        raise SystemExit("need at least 2 complete pairs for a t-interval")
    mean = statistics.fmean(paired)
    sd = statistics.stdev(paired)
    t_value = T_975.get(n - 1, 2.0)
    half_width = t_value * sd / math.sqrt(n)
    ci_low, ci_high = mean - half_width, mean + half_width

    b3_means = [l["probe_median_p_dynamics"] for l in lives if l["arm"] == "B3_paused"]
    b3_mean = statistics.fmean(b3_means)
    effect_target = 0.20 * b3_mean

    # Register C-arm adaptation evidence: how many updates were accepted at all.
    c_lives = [l for l in lives if l["arm"] == "C_full"]
    accepted_total = sum(1 for l in c_lives for d in l["update_decisions"] if d == "accepted")
    proposed_total = sum(len(l["update_decisions"]) for l in c_lives)

    if ci_low > 0 and mean >= effect_target:
        verdict = "ESTABLISHED (CI lower bound > 0 and effect >= 20%)"
    elif ci_high < effect_target:
        verdict = "NOT ESTABLISHED (CI upper bound < 20% effect)"
    else:
        verdict = "UNDETERMINABLE under this design"

    report = {
        "sources": [str(d) for d in dirs],
        "n_pairs": n,
        "paired_deltas": paired,
        "d_online_mean": mean,
        "d_online_sd": sd,
        "ci95": [ci_low, ci_high],
        "b3_mean": b3_mean,
        "effect_target_20pct": effect_target,
        "c_arm_adaptation": {
            "proposed": proposed_total,
            "accepted": accepted_total,
        },
        "verdict": verdict,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    out = dirs[0] / "pooled_analysis.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"written: {out}")


if __name__ == "__main__":
    main()
