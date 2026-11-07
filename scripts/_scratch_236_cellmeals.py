"""Per-cell delta-meals for the interface probe (docs/227 branches are per-cell).

The registered probe stored only aggregate meals, so the branches cannot be applied
per cell from results/interface_probe_20261107.json. This recomputes the same three
arms on the same seeds and keeps the per-cell paired delta with its own CI.

output: results/interface_probe_cellmeals_20261107.json
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import interface_probe as P  # noqa: E402

N = 200


def cell(task):
    cond, family, seed = task
    return P.one_cell(("A" if cond == "A" else "B", family, seed))


def main() -> int:
    t0 = time.time()
    tasks = [(b, f, base + i) for b, base in P.BANDS.items()
             for f in P.FAMILIES for i in range(N)]
    with Pool(6) as pool:
        rows = pool.map(cell, tasks, chunksize=4)

    out = {}
    for b in P.BANDS:
        for f in P.FAMILIES:
            sel = [r for r in rows if r["band"] == b and r["family"] == f]
            meals = {a: np.array([r[a]["meals"] for r in sel], float) for a in P.ARMS}
            d = meals["frozen_ols"] - meals["null"]
            rng = np.random.default_rng(20261107)
            idx = rng.integers(0, len(d), size=(20000, len(d)))
            m = d[idx].mean(axis=1)
            out[f"{b}|{f}"] = {
                "n": len(sel),
                "meals": {a: float(meals[a].mean()) for a in P.ARMS},
                "delta_frozen_minus_null": float(d.mean()),
                "ci": [float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))],
            }

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "registry": "docs/236 (applies docs/227 branches per cell)",
        "design": {"families": P.FAMILIES, "bands": P.BANDS, "seeds": N,
                   "arms": list(P.ARMS), "lives": len(rows) * 3},
        "per_cell": out,
        "seconds": round(time.time() - t0, 1),
    }
    path = ROOT / "results" / "interface_probe_cellmeals_20261107.json"
    if path.exists():
        print("REFUSING to overwrite", path, file=sys.stderr)
        return 2
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in out.items():
        print(f"{k:20s} n={v['n']} frozen={v['meals']['frozen_ols']:.2f} "
              f"null={v['meals']['null']:.2f} delta={v['delta_frozen_minus_null']:+.2f} "
              f"CI[{v['ci'][0]:+.2f},{v['ci'][1]:+.2f}]")
    print("seconds", payload["seconds"], "->", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
