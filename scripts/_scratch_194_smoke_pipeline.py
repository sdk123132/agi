"""Pipeline smoke for docs/193, before the real run.

The judgment has never executed end to end. Preflights checked constants, worlds and
wiring, and preflight_wiring ran run_life - but nothing has exercised:
  * train_source() for real (60 lives at judgment scale),
  * multiprocessing Pool with run_target (snapshot pickling across workers),
  * the aggregation of many episodes into one result.

This script does exactly that, at smoke scale, on throwaway worlds:
  source: 2 lives instead of 60
  targets: 3 arms x 2 families x seeds {1,2} = 12 episodes instead of 2,400
  seeds 1 and 2 are throwaway worlds, NOT the registered bands (950100-950159,
  949100, 949600)

It writes results/smoke_pipeline_20261107.json and never touches
results/l2real_neural_transfer.json.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from multiprocessing import Pool  # noqa: E402
import numpy as np  # noqa: E402
import l2real_neural_transfer as R  # noqa: E402


def main() -> int:
    t0 = time.time()
    R.SOURCE_LIVES = 2          # smoke only; the judgment uses 60

    carrier = R.train_source()
    snap = carrier.snapshot()
    source_seconds = round(time.time() - t0, 1)

    tasks = [(arm, fam, seed, snap)
             for arm in R.ARMS
             for fam in R.TARGET_FAMILIES
             for seed in (1, 2)]

    t1 = time.time()
    with Pool(4) as pool:
        rows = pool.map(R.run_target, tasks)
    target_seconds = round(time.time() - t1, 1)

    agg = {}
    for (arm, fam, seed, _), r in zip(tasks, rows):
        agg.setdefault(f"{fam}|{arm}", []).append(r)

    summary = {
        k: {"n": len(v),
            "alive": float(np.mean([x["steps"] >= R.HORIZON for x in v])),
            "mean_steps": float(np.mean([x["steps"] for x in v])),
            "meals_first50": float(np.mean([x["meals_first50"] for x in v]))}
        for k, v in sorted(agg.items())
    }

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "purpose": "plumbing only - not a result, not a judgment, throwaway worlds",
        "scale": {"source_lives": R.SOURCE_LIVES, "target_episodes": len(tasks),
                  "workers": 4, "horizon": R.HORIZON, "W": R.W},
        "snapshot": {"params": int(snap.size), "shape_ok": snap.ndim == 1},
        "timing_seconds": {"source": source_seconds, "targets": target_seconds},
        "summary": summary,
        "extrapolation_note": ("judgment scale is 60 source lives and 2,400 episodes; "
                               "per-episode cost here x 200 gives a rough floor only"),
        "checks": {
            "pool_returned_all": len(rows) == len(tasks),
            "all_episodes_ran": all(r["steps"] > 0 for r in rows),
            "fields_present": all({"steps", "meals_first50", "meals_total"} <= set(r) for r in rows),
        },
    }
    payload["all_pass"] = all(payload["checks"].values())

    out = ROOT / "results" / "smoke_pipeline_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
