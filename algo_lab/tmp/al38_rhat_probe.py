"""Exploratory probe: what does uv5's RLS actually estimate, and how close is it?

Not a judgment. The uv5 stack's claimed gain is built on online estimation of the
body's sensor radius (docs/125: the gain looks like one body constant). The lab
reported totals; this probe asks a narrower question: at the end of a life, how close
is the estimate to the world's true sensor radius, and does that differ by condition?

Prior art: RLS convergence with persistent excitation is textbook; nothing here is
invented - the point is the measured error in THIS world, which nobody has reported.

Exploratory (algo_lab territory): no registered band, no judgment criteria, no mainline
claim. Seeds are the registered SEED_BANDS heads, read-only reuse.

output: results/explore_rhat_20261107.json
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]  # algo_lab/tmp/ -> repo root
for p in ("", "src", "algo_lab", "algo_lab/algorithms", "algo_lab/algorithms/uv4",
          "algo_lab/algorithms/uv5"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

from al26_bind import bind_module  # noqa: E402

BIND = bind_module()

from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402
from viability_agi.uv5.loop_uv5 import UV5LifeConfig, run_uv5_life  # noqa: E402

CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision", "p_hazard",
              "p_body", "p_scarcity")
N = 10


def main() -> int:
    t0 = time.time()
    rows = []
    for cond in CONDITIONS:
        base = int(SEED_BANDS[cond].start)
        for i in range(N):
            seed = base + i
            truth_sensor = float(perturbed_world(cond, seed).sensor_radius)
            truth_reach = float(perturbed_world(cond, seed).interaction_radius)
            r = run_uv5_life(UV5LifeConfig(condition=cond, seed=seed, treatment="loop",
                                           injector=None, verify_every=100,
                                           verify_channels="CB"))
            rows.append({"condition": cond, "seed": seed,
                         "truth_sensor": truth_sensor, "truth_reach": truth_reach,
                         "r_hat_end": float(r["r_hat_end"]),
                         "abs_err_vs_reach": abs(float(r["r_hat_end"]) - truth_reach),
                         "abs_err_vs_sensor": abs(float(r["r_hat_end"]) - truth_sensor),
                         "survived": bool(r["survived"]), "steps": int(r["steps"]),
                         "n_updates": int(r["n_updates_end"])})

    by_cond = {}
    for cond in CONDITIONS:
        sub = [r for r in rows if r["condition"] == cond]
        by_cond[cond] = {
            "n": len(sub),
            "truth_reach": float(np.mean([r["truth_reach"] for r in sub])),
            "truth_sensor": float(np.mean([r["truth_sensor"] for r in sub])),
            "r_hat_mean": float(np.mean([r["r_hat_end"] for r in sub])),
            "mae_vs_reach": float(np.mean([r["abs_err_vs_reach"] for r in sub])),
            "mae_vs_sensor": float(np.mean([r["abs_err_vs_sensor"] for r in sub])),
            "survived_rate": float(np.mean([r["survived"] for r in sub])),
            "updates_mean": float(np.mean([r["n_updates"] for r in sub])),
        }

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "what": "uv5 RLS end-of-life estimate vs true sensor radius (exploratory)",
        "engine_binding": {k: BIND.get(k) for k in ("bound", "frozen_crlf_md5")},
        "scale": {"conditions": len(CONDITIONS), "seeds_each": N, "lives": len(rows)},
        "by_condition": by_cond,
        "overall_mae_vs_reach": float(np.mean([r["abs_err_vs_reach"] for r in rows])),
        "overall_mae_vs_sensor": float(np.mean([r["abs_err_vs_sensor"] for r in rows])),
        "overall_survived_rate": float(np.mean([r["survived"] for r in rows])),
        "seconds": round(time.time() - t0, 1),
        "rows": rows,
    }
    out = ROOT / "results" / "explore_rhat_v2_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for cond, v in by_cond.items():
        print(f"{cond:16s} reach={v['truth_reach']:.2f} sensor={v['truth_sensor']:.1f} "
              f"r_hat={v['r_hat_mean']:.3f} mae_reach={v['mae_vs_reach']:.3f} "
              f"mae_sensor={v['mae_vs_sensor']:.2f} surv={v['survived_rate']:.2f}")
    print(f"overall mae_vs_reach={payload['overall_mae_vs_reach']:.4f} "
          f"mae_vs_sensor={payload['overall_mae_vs_sensor']:.4f} seconds={payload['seconds']}")
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
