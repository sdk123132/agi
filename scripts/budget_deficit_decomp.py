"""docs/1264: 461 dead-life budget deficit decomposition (pure offline).

Reads GLM T3 deficit product, classifies each dead life:
  budget_locked    : rem_sum >= passive_floor_deficit (known resources enough,
                     but not eaten -> routing/budget problem)
  discovery_locked : rem_sum <  passive_floor_deficit (known not enough, must discover)
  no_known         : n_rem == 0 or rem_sum == 0 (no known remaining at death)
Verifies 461 count vs docs/1215. Zero new band/world/src.

Run: .venv/Scripts/python.exe scripts/budget_deficit_decomp.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "inbox" / "glm_t3_deficit_20261114.json"


def quant(vals, q):
    if not vals:
        return None
    s = sorted(vals)
    return round(s[min(len(s) - 1, int(q * len(s)))], 3)


def main():
    dst = ROOT / "results/budget_deficit_decomp_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    j = json.loads(SRC.read_text(encoding="utf-8"))
    seeds = [k for k in j if not k.startswith("_")]
    n = len(seeds)
    cats = {"budget_locked": [], "discovery_locked": [], "no_known": []}
    rem_sums, deficits, e_nows, n_rems = [], [], [], []
    for s in seeds:
        r = j[s]
        rem = float(r.get("rem_sum", 0.0) or 0.0)
        deficit = float(r.get("passive_floor_deficit", 0.0) or 0.0)
        nrem = int(r.get("n_rem", 0) or 0)
        rem_sums.append(rem); deficits.append(deficit)
        e_nows.append(float(r.get("e_now", 0.0) or 0.0)); n_rems.append(nrem)
        if nrem == 0 or rem <= 0.0:
            cats["no_known"].append(s)
        elif rem >= deficit:
            cats["budget_locked"].append(s)
        else:
            cats["discovery_locked"].append(s)
    counts = {k: len(v) for k, v in cats.items()}
    fracs = {k: round(len(v) / n, 4) if n else None for k, v in cats.items()}
    count_ok = abs(n - 461) / 461 <= 0.05
    if not count_ok:
        verdict = "B4_device_drift"
    elif fracs["budget_locked"] >= 0.5:
        verdict = "B1_budget_dominant"
    elif (fracs["discovery_locked"] + fracs["no_known"]) >= 0.5:
        verdict = "B2_discovery_dominant"
    else:
        verdict = "B3_mixed"
    payload = {"n_dead": n, "count_vs_1215_ok": count_ok,
               "class_counts": counts, "class_fracs": fracs,
               "rem_sum_quantiles": {"p10": quant(rem_sums, 0.1), "p25": quant(rem_sums, 0.25),
                                     "p50": quant(rem_sums, 0.5), "p75": quant(rem_sums, 0.75),
                                     "p90": quant(rem_sums, 0.9)},
               "deficit_quantiles": {"p10": quant(deficits, 0.1), "p25": quant(deficits, 0.25),
                                     "p50": quant(deficits, 0.5), "p75": quant(deficits, 0.75),
                                     "p90": quant(deficits, 0.9)},
               "e_now_quantiles": {"p50": quant(e_nows, 0.5), "p90": quant(e_nows, 0.9)},
               "n_rem_quantiles": {"p50": quant(n_rems, 0.5), "p90": quant(n_rems, 0.9)},
               "budget_locked_sample": cats["budget_locked"][:15],
               "verdict": verdict}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("n_dead=%s count_ok=%s" % (n, count_ok))
    print("counts=%s fracs=%s" % (counts, fracs))
    print("rem_sum q=%s" % payload["rem_sum_quantiles"])
    print("deficit q=%s" % payload["deficit_quantiles"])
    print("e_now q=%s n_rem q=%s" % (payload["e_now_quantiles"], payload["n_rem_quantiles"]))
    print("VERDICT=%s -> %s" % (verdict, dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())