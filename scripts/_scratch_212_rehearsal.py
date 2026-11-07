"""Rehearsal: how long does one judgment unit cost at scale, on a throwaway band?

Not a judgment. Uses the runner's own `_run_unit` (all three arms per unit) but on
972000-972019, a segment docs/201 lists as free in both ledgers and which is NOT the
registered judgment band (960100-960179 stays untouched).

Purpose: replace the 0.175 s/life extrapolation with a measured units-per-second
number under Pool(6), so tomorrow's run window is planned from data.

output: results/uv5_rehearsal_timing_20261107.json
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "algo_lab", "algo_lab/algorithms", "algo_lab/algorithms/uv4",
          "algo_lab/algorithms/uv5"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

from al26_bind import bind_module  # noqa: E402

BIND = bind_module()

import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location(
    "uv5r", str(ROOT / "scripts" / "uv5_reproduction.py"))
uv5r = importlib.util.module_from_spec(_spec)
sys.modules["uv5r"] = uv5r
_spec.loader.exec_module(uv5r)

BAND = 972_000
CONDS = ("clean", "p_body")
N = 20
WORKERS = 6


def main() -> int:
    tasks = [("rehearsal", c, BAND + i) for c in CONDS for i in range(N)]
    t0 = time.time()
    with Pool(WORKERS, initializer=uv5r._worker_init) as pool:
        rows = pool.map(uv5r._run_unit, tasks, chunksize=4)
    dt = time.time() - t0

    units_per_s = len(tasks) / dt
    full_units = 3 * 0 + 7 * 80 * 2   # 7 conditions x 80 seeds x 2 bands
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "what": "rehearsal timing on a free band (not the judgment band)",
        "band": f"{BAND}-{BAND + N - 1}",
        "conditions": list(CONDS), "seeds_each": N,
        "units": len(tasks), "workers": WORKERS,
        "seconds": round(dt, 2),
        "units_per_second": round(units_per_s, 3),
        "projected_full_run_minutes": round(full_units / units_per_s / 60, 2),
        "full_units": full_units,
        "engine_binding": {k: BIND.get(k) for k in ("bound", "frozen_crlf_md5")},
        "sample": rows[0],
        "survived_rates": {
            c: round(sum(r[c] for r in rows if r["condition"] == cond) /
                     max(1, sum(1 for r in rows if r["condition"] == cond)), 3)
            for cond in CONDS for c in ("uv5", "v011", "uv4v2")
        },
    }
    out = ROOT / "results" / "uv5_rehearsal_timing_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"units={len(tasks)} in {dt:.1f}s -> {units_per_s:.2f} units/s; "
          f"projected full {full_units} units = {payload['projected_full_run_minutes']} min")
    print("survived:", payload["survived_rates"])
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
