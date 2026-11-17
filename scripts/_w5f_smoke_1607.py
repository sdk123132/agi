"""Smoke test for docs/1607 W5F before the full run.

Checks: (1) 1562 anchor replay both arms at sigma=0.05; (2) one sigma=0.10
life dual-arm trajectory identity; (3) extended-grid frozen-slice bit-exactness
on a tiny sample; (4) n12/k1.75/k2.5 coordinates present in the grid.
Read-only w.r.t. existing products; writes nothing.
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_paid_resample as paid
from d7_w4_passive_half import PASSIVE_HALF, baseline_pooled
from d7_w4_nbuy_extension import rescore, NBUY_EXT, K_GRID, B_GRID
from d7_w5_sigma_axis import run_life_w5
from d7_w5c_perres_1580 import run_life_w5c
from d7_w7grid_ext_1602 import rescore_ext
import d7_w5f_sigma010_ext_1607 as W

ok = True

# (1) anchor
src = json.loads((ROOT / "results" / "d7_w5_sigma_axis_1562.json")
                 .read_text(encoding="utf-8"))
stored = {r["seed"]: r["energy_timeline"] for r in src["new_rows_full"]
          if r["band"] == 2412000}
for s in W.ANCHOR_SEEDS:
    job = (2412000, s, W.STEPS, PASSIVE_HALF, W.SIGMA_ANCHOR)
    for nm, fn in (("global", run_life_w5), ("variant", run_life_w5c)):
        r = fn(job)
        same = json.dumps(r["energy_timeline"], sort_keys=True) == \
            json.dumps(stored.get(s), sort_keys=True)
        print(f"anchor {nm} seed={s} bitexact={same}")
        ok = ok and same

# (2) one sigma=0.10 life, dual arm
paid.SIGMA = W.SIGMA_F
job = (W.BAND_F[0], W.BAND_F[0] + 100, W.STEPS, PASSIVE_HALF, W.SIGMA_F)
rg = run_life_w5(job)
rc = run_life_w5c(job)
tl_same = json.dumps(rg["energy_timeline"], sort_keys=True) == \
    json.dumps(rc["energy_timeline"], sort_keys=True)
am_same = (bool(rg["alive"]) == bool(rc["alive"])
           and int(rg["meals"]) == int(rc["meals"]))
print(f"sigma0.10 dual-arm: timeline={tl_same} alive/meals={am_same} "
      f"opps_g={len(rg['opps'])} opps_v={len(rc['opps'])}")
ok = ok and tl_same and am_same

# (3) tiny grid: frozen slice bit-exact + new coords present
rows = [{"seed": r["seed"], "opps": r["opps"],
         "energy_timeline": r["energy_timeline"], "passive": PASSIVE_HALF}
        for r in (rc,)]
base = baseline_pooled(rows)
ge = rescore_ext(rows, base["n_cert"], B_GRID, W.NBUY_EXT_E, W.K_GRID_E)
gf = rescore(rows, base["n_cert"])
slice_ok = all(json.dumps(ge[k], sort_keys=True)
               == json.dumps(gf[k], sort_keys=True) for k in gf)
has_new = all(k in ge for k in ("b0.30_n12_k2.00", "b0.30_n1_k1.75",
                                "b0.30_n8_k2.50"))
print(f"grid: cells={len(ge)} frozen_slice_bitexact={slice_ok} "
      f"new_coords_present={has_new}")
ok = ok and slice_ok and has_new

print("SMOKE:", "ALL_PASS" if ok else "FAIL")
raise SystemExit(0 if ok else 1)