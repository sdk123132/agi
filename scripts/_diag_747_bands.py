"""Post-hoc device diagnosis for docs/747 (NOT a registered test).

docs/747 rule A1 failed: on the bands of docs/745 the v1 specification misses by 0.0165,
not by the 0.0495 that docs/739 reported on its own bands.  Two candidate causes:

  (a) the specification is not v1 (a mis-copy), or
  (b) the number is a property of the band pair, not of the specification.

The reading of src/viability_agi/causal/scm.py says (b) is possible: v1's parents are exactly
`plain`'s columns.  This script settles it by running the v1 specification on the bands of
docs/739 (2025000-2050000 fit, 2055000-2080000 test) and comparing with the stored numbers,
and by measuring how much the observed arm difference moves between band sets.

output: logs/diag747_bands.json
"""
from __future__ import annotations

import json
import os
import sys
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import (BLOCKS, SEEDS, SPECS, cell, fit_spec,
                                           repro_745, stack, transport_paired)
from scripts.causal_scm_v2_run import ANCHORS  # noqa: F401

V1_FIT = [2025000, 2030000, 2035000, 2040000, 2045000, 2050000]
V1_TEST = [2055000, 2060000, 2065000, 2070000, 2075000, 2080000]
ABL_FIT = [2090000, 2095000, 2100000, 2105000, 2110000, 2115000]
ABL_TEST = [2120000, 2125000, 2130000, 2135000, 2140000, 2145000]


def run(bands):
    jobs = [("sparse_8", band, b, s) for band in bands
            for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        return pool.map(cell, jobs, chunksize=2)


def band_ate(rows, bands):
    out = {}
    for band in bands:
        a0 = [float(r["arms"]["cells"]["alive"]) for r in rows if r["band"] == band]
        a1 = [float(r["arms"]["cand"]["alive"]) for r in rows if r["band"] == band]
        out[str(band)] = round(float(np.mean(a1) - np.mean(a0)), 6)
    vals = list(out.values())
    out["mean"] = round(float(np.mean(vals)), 6)
    return out


def main() -> int:
    out = {}
    # --- how much does the observed arm difference move between band sets? -----------
    rows_a = run(ABL_FIT)
    out["observed_ate_by_band_745_fit"] = band_ate(rows_a, ABL_FIT)
    out["model_ate_fit_bands"] = {}
    d_fit = stack(rows_a, set(ABL_FIT))
    for name in ("plain", "inter"):
        scm, _ = fit_spec(d_fit, SPECS[name])
        out["model_ate_fit_bands"][name] = round(scm.ate(d_fit), 6)

    # --- the decisive one: v1 specification on the v1 bands --------------------------
    rows_v1 = run(V1_FIT + V1_TEST)
    d_fit_v1 = stack(rows_v1, set(V1_FIT))
    out["observed_ate_by_band_739_fit"] = band_ate(rows_v1, V1_FIT)
    out["observed_ate_by_band_739_test"] = band_ate(rows_v1, V1_TEST)
    out["v1_bands"] = {"fit": V1_FIT, "test": V1_TEST, "specs": {}}
    for name in ("plain", "inter"):
        spec = SPECS[name]
        scm, _ = fit_spec(d_fit_v1, spec)
        entry = {"ate_fit": round(scm.ate(d_fit_v1), 6),
                 "repro_band_mean": repro_745(scm, rows_v1, V1_TEST),
                 "per_life_paired": {}}
        for label, src, tgt, code in (("T1_base_to_cand", "cells", "cand", 1.0),
                                      ("T2_cand_to_base", "cand", "cells", 0.0)):
            entry["per_life_paired"][label] = transport_paired(
                scm, rows_v1, V1_TEST, src, tgt, code)
        out["v1_bands"]["specs"][name] = entry

    stored = json.load(open(os.path.join(ROOT, "results", "causal_scm_20261120.json"),
                            encoding="utf-8"))
    out["stored_739"] = {k: v["mean_diff"] for k, v in stored["transports"].items()}
    out["stored_739_ate_model"] = stored["ate_model_fit_bands"]
    out["stored_739_ate_observed_test"] = stored["ate_observed_test_bands"]

    json.dump(out, open(os.path.join(ROOT, "logs", "diag747_bands.json"), "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
