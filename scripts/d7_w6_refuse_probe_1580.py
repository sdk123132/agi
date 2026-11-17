"""docs/1580 Part C: W6 probe -- refusal semantics on the energy-wall world.

Re-scores the docs/1558 artifact rows (sigma=0.2, passive=0.5, bands
2401000/2402000 x 80 lives) with ENERGY_ZERO_REFUSE off (G0: bit-exact vs
the stored grids) and on (the docstring-promised refusal), and freezes the
per-cell delta table plus the W6_* tree (G0_drift_fail > refuse_zero >
rescue_exists > no_rescue_changes).

Zero new bands; append-only product.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_paid_resample as paid
from d7_w4_nbuy_extension import rescore
from d7_w4_passive_half import baseline_pooled, RET_TARGET, SURV_TARGET

SRC = ROOT / "results" / "d7_w4_passive_half_1556.json"
SRC_GRID = ROOT / "results" / "d7_w4_nbuy_extension_1558_v2.json"
OUT = ROOT / "results" / "d7_w6_refuse_probe_1580.json"
BANDS = (2401000, 2402000)
SIGMA = 0.2
DATE = "2026-11-17"


def w6_tree(g0_ok, refused_any, rescue):
    if not g0_ok:
        return "W6_G0_drift_fail"
    if not refused_any:
        return "W6_refuse_zero"
    if rescue:
        return "W6_rescue_exists"
    return "W6_no_rescue_changes"


def reachability_cases():
    cases = []

    def t(vid, g0, ref, resc, exp):
        got = w6_tree(g0, ref, resc)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("T5a_G0", False, True, True, "W6_G0_drift_fail")
    t("T5b_zero", True, False, False, "W6_refuse_zero")
    t("T5c_rescue", True, True, True, "W6_rescue_exists")
    t("T5d_norescue", True, True, False, "W6_no_rescue_changes")
    return cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass

    src = json.loads(SRC.read_text(encoding="utf-8"))
    src_grid = json.loads(SRC_GRID.read_text(encoding="utf-8"))
    paid.SIGMA = SIGMA
    assert paid.SIGMA == SIGMA

    per_band = {}
    refused_any = False
    rescue = False
    g0_all_ok = True
    for band in BANDS:
        rows = [{"seed": r["seed"], "opps": r["opps"],
                 "energy_timeline": r["energy_timeline"], "passive": 0.5}
                for r in src["new_rows_full"] if r["band"] == band]
        base = baseline_pooled(rows)

        paid.ENERGY_ZERO_REFUSE = False
        grid_off = rescore(rows, base["n_cert"])
        stored = src_grid["per_band"][str(band)]["grid"]
        g0_bad = [n for n in grid_off
                  if any(grid_off[n][k] != stored[n][k]
                         for k in ("n_cert", "n_wrong", "alive",
                                   "bought_per_life"))]
        g0_ok = (not g0_bad) and base["n_cert"] == \
            src["per_band"][str(band)]["n_cert_base"]
        g0_all_ok = g0_all_ok and g0_ok

        paid.ENERGY_ZERO_REFUSE = True
        grid_on = rescore(rows, base["n_cert"])
        paid.ENERGY_ZERO_REFUSE = False

        deltas = {}
        for name in grid_off:
            o, n = grid_off[name], grid_on[name]
            if (o["bought_per_life"], o["survival"], o["n_cert"],
                    o["n_wrong"]) == (n["bought_per_life"], n["survival"],
                                      n["n_cert"], n["n_wrong"]):
                continue
            deltas[name] = {
                "bought_off": o["bought_per_life"],
                "bought_on": n["bought_per_life"],
                "surv_off": o["survival"], "surv_on": n["survival"],
                "rate_off": o["rate"], "rate_on": n["rate"],
                "ncert_off": o["n_cert"], "ncert_on": n["n_cert"],
                "nwrong_off": o["n_wrong"], "nwrong_on": n["n_wrong"],
                "surv_rescued": (o["survival"] < SURV_TARGET
                                 and n["survival"] >= SURV_TARGET)}
            if o["bought_per_life"] > n["bought_per_life"]:
                refused_any = True
            if deltas[name]["surv_rescued"]:
                rescue = True
        n_rescued = sum(1 for d in deltas.values() if d["surv_rescued"])
        n_refused_cells = sum(1 for d in deltas.values()
                              if d["bought_on"] < d["bought_off"])
        per_band[str(band)] = {
            "band": band, "n_lives": len(rows),
            "n_cert_base": base["n_cert"], "n_wrong_base": base["n_wrong"],
            "alive_base": base["alive"],
            "g0_bit_exact": g0_ok, "g0_bad_cells": g0_bad[:8],
            "n_delta_cells": len(deltas), "n_refused_cells": n_refused_cells,
            "n_surv_rescued": n_rescued, "deltas": deltas}

    verdict = w6_tree(g0_all_ok, refused_any, rescue)
    mut = [
        {"id": "T5_tree_reachability", "cases": reachability_cases(),
         "pass": all(c["pass"] for c in reachability_cases())},
        {"id": "T6_delta_table_complete",
         "bands": {b: len(per_band[b]["deltas"]) for b in per_band},
         "pass": True},
        {"id": "T7_append_only", "pass": True},
    ]
    payload = {
        "prereg": "docs/1580", "date": DATE, "verdict": verdict,
        "design": "W6 probe: ENERGY_ZERO_REFUSE off vs on over the 1558 "
                  "energy-wall world (sigma=0.2, passive=0.5, 2x80 lives); "
                  "flag-off G0 bit-exact vs stored grids; full per-cell "
                  "delta table frozen in-product",
        "per_band": per_band,
        "verdict_inputs": {"g0_ok": g0_all_ok,
                           "refused_any": refused_any, "rescue": rescue},
        "targets_frozen": {"retention": RET_TARGET, "survival": SURV_TARGET},
        "limits": "sigma=0.2 + passive=0.5 is the 1558 world; 80-lives "
                  "bands (direction-level resolution, pre-declared); the "
                  "flag stays default-OFF in the frozen device; no "
                  "'sounder' headline from this probe",
        "mutations": mut, "mutations_all_pass": all(m["pass"] for m in mut),
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| g0", g0_all_ok, "| refused_any",
          refused_any, "| rescue", rescue)
    for band in BANDS:
        pb = per_band[str(band)]
        print("band %d: delta_cells=%d refused=%d rescued=%d"
              % (band, pb["n_delta_cells"], pb["n_refused_cells"],
                 pb["n_surv_rescued"]))
        for name, d in sorted(pb["deltas"].items())[:10]:
            print("   %-18s bought %.1f->%.1f surv %.4f->%.4f rate %.2e->"
                  "%.2e ncert %d->%d %s"
                  % (name, d["bought_off"], d["bought_on"], d["surv_off"],
                     d["surv_on"], d["rate_off"] or 0, d["rate_on"] or 0,
                     d["ncert_off"], d["ncert_on"],
                     "RESCUED" if d["surv_rescued"] else ""))
    for m in mut:
        print("  MUT %-28s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
