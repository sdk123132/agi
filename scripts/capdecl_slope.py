"""1348: three-band pricing-trigger lag slope (chain, descriptive, offline, zero new band).

Task 4 last item: descriptive slope of capture rate / D_trig / phase-lag across 3 bands.
1050 already judged decomposition_underpowered (4 factors CI include 0); this is DESCRIPTIVE
slope point estimates, NOT causal decomposition, NOT significance claim. Reuse capdecl1049_decomp.
src/ untouched, results/ append-only.
"""
from __future__ import annotations
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "capdecl_slope_20261115.json"
SRC = ROOT / "results" / "capdecl1049_decomp.json"
FAMS = ["sparse_8", "sparse_short6"]


def slope(vals):
    # least-squares slope over band index 1,2,3
    n = len(vals)
    xs = list(range(1, n + 1))
    mx = sum(xs) / n; my = sum(vals) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, vals))
    den = sum((x - mx) ** 2 for x in xs)
    return round(num / den, 6) if den else None


def main():
    j = json.loads(SRC.read_text(encoding="utf-8"))
    ft = j["factor_tables"]
    q2 = j["q2_phase_timing"]
    bands = ["1", "2", "3"]
    per_family = {}
    for fam in FAMS:
        cap = [ft[b][fam]["cap_exact_float"] for b in bands]
        dtrig = [ft[b][fam]["D_trig"]["float4"] for b in bands]
        rate_all = [ft[b][fam]["rate_all"]["float"] for b in bands]
        # phase-lag benefit: lag_10_plus benefit_float per band (late-fire benefit)
        lag10 = []
        for bi, b in enumerate(bands, 1):
            bk = f"band{bi}"
            lag10.append(q2[fam][bk]["lag_10_plus"]["benefit_float"])
        per_family[fam] = {
            "capture_rate_3band": cap, "capture_slope": slope(cap),
            "D_trig_3band": dtrig, "D_trig_slope": slope(dtrig),
            "rate_all_3band": rate_all, "rate_all_slope": slope(rate_all),
            "lag10plus_benefit_3band": lag10, "lag10plus_slope": slope(lag10),
        }
    out = {"probe": "capdecl_slope", "date": "2026-11-15", "docs": "1348/1349",
           "per_family": per_family, "verdict": "S1_descriptive_done",
           "caliber": "DESCRIPTIVE slope point estimates (least-squares over band 1,2,3); "
                      "NOT causal decomposition NOT significance test; 1050 decomposition_underpowered "
                      "(4 factors CI include 0, decline compatible with band sampling variation, "
                      "exchangeable null ordering prob 1/6); slopes NOT claimed significant",
           "note": "task 4 last item descriptive closure; capture rate sparse_8 declines (1077 warning); "
                   "D_trig (pricing trigger) slope quantifies trigger-rate decline; lag10plus benefit slope "
                   "quantifies late-fire benefit trend; owner reference only, no adoption no causal claim"}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict S1_descriptive_done", flush=True)
    for fam, p in per_family.items():
        print(fam, "cap", p["capture_rate_3band"], "slope", p["capture_slope"],
              "| D_trig", p["D_trig_3band"], "slope", p["D_trig_slope"],
              "| lag10", p["lag10plus_benefit_3band"], "slope", p["lag10plus_slope"], flush=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()