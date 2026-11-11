"""docs/799: turn the Brier advantage into a power table - how many bands to resolve 0.004?

The line has been reporting pass/fail without answering the size question.  theory/power.py holds
the formula, Var = tau^2/k + sigma^2/(k*m); what it needs is tau (between-band SD) and sigma
(within-band block SD), which no stored artefact carries.  So this script re-runs the P7 window
with the same seeds - a reproduction, not a new experiment - checks it lands on the same delta to
the digit, decomposes the block values, and then prints the table.

output: results/causal_scm_power_20261120.json  (refuses to overwrite)
usage : python scripts/causal_scm_power_table.py [--smoke]
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import BLOCKS, SEEDS, SPECS, fit_spec, stack  # noqa: E402
from scripts.causal_scm_brier_run import (CODE, SRC, TGT, design_arrays, run_jobs)  # noqa: E402
from viability_agi.theory.power import bands_needed, blocks_needed, mde  # noqa: E402

FIT = [2710000 + 5000 * i for i in range(6)]
TEST = [2740000 + 5000 * i for i in range(6)]
OBS_MDE_795 = 0.001946
OBS_DELTA_795 = 0.003731
Z_CR1 = 2.571                      # t(5), the critical value CR1 used at G=6
TARGETS = (0.004, 0.003, 0.002, 0.001)
K_GRID = (6, 8, 10, 12, 16, 20)


def main() -> int:
    smoke = "--smoke" in sys.argv
    global BLOCKS
    if smoke:
        BLOCKS = 4
        out_path = os.path.join(ROOT, "logs", "smoke_scm_power.json")
    else:
        out_path = os.path.join(ROOT, "results", "causal_scm_power_20261120.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    jobs = [("sparse_8", band, b, s) for band in FIT + TEST
            for b in range(BLOCKS) for s in range(SEEDS)]
    rows = run_jobs(jobs, workers)
    idx = {}
    for r in rows:
        idx.setdefault((r["band"], r["block"]), []).append(r)

    d_fit = stack([r for r in rows if r["band"] in FIT], None)
    errs = {}
    for name in ("plain", "inter"):
        scm, _ = fit_spec(d_fit, SPECS[name])
        out = {}
        for band in TEST:
            for blk in range(BLOCKS):
                keep = [r for r in idx.get((band, blk), []) if r["arms"][SRC]["last"]]
                if not keep:
                    continue
                p = scm.counterfactual(design_arrays(keep, SRC), CODE)["Y"]
                y = np.asarray([float(r["arms"][TGT]["alive"]) for r in keep])
                out[(band, blk)] = (np.clip(p, 0.0, 1.0) - y) ** 2
        errs[name] = out
    keys = sorted(set(errs["plain"]) & set(errs["inter"]))
    per_block = {k: float(errs["plain"][k].mean() - errs["inter"][k].mean()) for k in keys}
    delta = float(np.mean(list(per_block.values())))

    by_band = {}
    for (band, _blk), v in per_block.items():
        by_band.setdefault(band, []).append(v)
    band_means = {b: float(np.mean(v)) for b, v in by_band.items()}
    within = [float(np.var(v, ddof=1)) for v in by_band.values() if len(v) > 1]
    sigma2 = float(np.mean(within)) if within else 0.0
    m_actual = int(np.mean([len(v) for v in by_band.values()]))
    tau2 = max(0.0, float(np.var(list(band_means.values()), ddof=1)) - sigma2 / max(m_actual, 1))
    tau, sigma = tau2 ** 0.5, sigma2 ** 0.5
    formula_mde = mde(k=len(by_band), m=m_actual, sigma=sigma, tau=tau, z=Z_CR1)
    rel = abs(formula_mde - OBS_MDE_795) / OBS_MDE_795 if OBS_MDE_795 else None
    drift = abs(delta - OBS_DELTA_795) <= 1e-6

    table = []
    for k in K_GRID:
        table.append({"k": k, "m": m_actual,
                      "mde": round(mde(k=k, m=m_actual, sigma=sigma, tau=tau, z=Z_CR1), 6)})
    needed = []
    for t in TARGETS:
        row = {"target": t}
        if Z_CR1 * tau >= t:
            row["bands"] = "floor"
            row["why"] = round(Z_CR1 * tau, 6)
        else:
            row["bands"] = bands_needed(t, m_actual, sigma, tau, z=Z_CR1)
        try:
            row["blocks_at_k6"] = blocks_needed(t, len(by_band), sigma, tau, z=Z_CR1)
        except ValueError:
            row["blocks_at_k6"] = "floor"
        needed.append(row)

    monotone = all(table[i]["mde"] >= table[i + 1]["mde"] for i in range(len(table) - 1))
    floor_ok = all((r["bands"] == "floor") == (Z_CR1 * tau >= r["target"]) for r in needed)
    ok_w1 = bool(drift and rel is not None and rel <= 0.20)

    res = {"registry": "docs/799", "fit_bands": FIT, "test_bands": TEST,
           "blocks": BLOCKS, "seeds": SEEDS, "delta_reproduced": round(delta, 6),
           "delta_795": OBS_DELTA_795, "zero_drift": drift,
           "sigma2": round(sigma2, 8), "tau2": round(tau2, 8),
           "sigma": round(sigma, 6), "tau": round(tau, 6),
           "mde_formula": round(formula_mde, 6), "mde_795": OBS_MDE_795,
           "relative_gap": round(rel, 4) if rel is not None else None,
           "table": table, "needed": needed, "monotone": monotone,
           "floor_rule_ok": floor_ok,
           "verdict": ("power_device_broken" if not drift else
                       "power_formula_mismatch" if not ok_w1 else
                       "power_table_broken" if not (monotone and floor_ok) else
                       "power_table_consistent"),
           "predicted": "W1 within 0.20; 0.004 needs 6 bands; 0.002 needs 8-14; 0.001 hits the floor",
           "seconds": round(time.time() - t0, 1)}
    res["prediction_holds"] = bool(res["verdict"] == "power_table_consistent"
                                   and needed[0]["bands"] == 6
                                   and isinstance(needed[2]["bands"], int)
                                   and 8 <= needed[2]["bands"] <= 14
                                   and needed[3]["bands"] == "floor")
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("delta %+.6f (795 %+.6f, drift %s) | sigma %.6f tau %.6f"
          % (delta, OBS_DELTA_795, not drift, sigma, tau))
    print("mde formula %.6f vs observed %.6f | rel gap %.3f" % (formula_mde, OBS_MDE_795, rel))
    print("table", [(t["k"], t["mde"]) for t in table])
    print("needed", [(n["target"], n["bands"], n["blocks_at_k6"]) for n in needed])
    print("verdict", res["verdict"], "| prediction_holds", res["prediction_holds"])
    print("json", out_path, "|", res["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
