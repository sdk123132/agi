"""docs/1266: forage gain structure probe (direction B feasibility, offline).

Reads Stage6/6b fit+val forage transitions, classifies each gained>0 event:
  fixed_meal       : gained == meal (remaining>=meal, headroom>=meal)
  remaining_limited: gained == remaining < meal
  headroom_limited : gained == headroom < meal
Quantifies which factor dominates forage gain => direction B applicability.

Run: .venv/Scripts/python.exe scripts/forage_gain_model_probe.py --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

import fine_grain_bin_experiment as FG  # noqa: E402
from viability_agi.chain import predicates as P  # noqa: E402

MEAL = 25.0
MAX_E = 100.0
EPS = 1e-6


def quant(vals, q):
    if not vals:
        return None
    s = sorted(vals)
    return round(s[min(len(s) - 1, int(q * len(s)))], 3)


def run_band(band_key):
    log_dir, band = FG.BANDS[band_key]
    fit_trans, val_trans = FG.load_trans(log_dir, band)
    cats = {"fixed_meal": 0, "remaining_limited": 0, "headroom_limited": 0, "other": 0}
    gains, rems, heads = [], [], []
    n_forage = 0
    for tr in fit_trans + val_trans:
        if tr.action.kind.value != "forage":
            continue
        gained = tr.d_energy
        if gained <= EPS:
            continue
        n_forage += 1
        rem = P._nearest_resource_remaining(tr.pre)
        head = MAX_E - tr.pre.energy
        gains.append(gained)
        if rem is not None:
            rems.append(rem)
        heads.append(head)
        if abs(gained - MEAL) <= EPS:
            cats["fixed_meal"] += 1
        elif rem is not None and abs(gained - rem) <= EPS and rem < MEAL:
            cats["remaining_limited"] += 1
        elif abs(gained - head) <= EPS and head < MEAL:
            cats["headroom_limited"] += 1
        else:
            cats["other"] += 1
    fracs = {c: round(v / n_forage, 4) if n_forage else None for c, v in cats.items()}
    if n_forage == 0:
        verdict = "G4_device_drift"
    elif fracs["fixed_meal"] >= 0.5:
        verdict = "G1_fixed_meal_dominant"
    elif fracs["remaining_limited"] >= 0.5:
        verdict = "G2_remaining_dominant"
    else:
        verdict = "G3_mixed"
    return {"band": band_key, "n_forage_gained": n_forage, "class_counts": cats,
            "class_fracs": fracs,
            "gain_quantiles": {"p10": quant(gains, 0.1), "p50": quant(gains, 0.5),
                               "p90": quant(gains, 0.9)},
            "remaining_quantiles": {"p10": quant(rems, 0.1), "p50": quant(rems, 0.5),
                                    "p90": quant(rems, 0.9)},
            "headroom_quantiles": {"p10": quant(heads, 0.1), "p50": quant(heads, 0.5),
                                   "p90": quant(heads, 0.9)},
            "verdict": verdict}


def worker(bk):
    return run_band(bk)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/forage_gain_model_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    with Pool(args.workers) as pool:
        results = pool.map(worker, list(FG.BANDS))
    per_band = {r["band"]: r for r in results}
    vs = [r["verdict"] for r in results]
    overall = vs[0] if all(v == vs[0] for v in vs) else "mixed_or_other"
    payload = {"meal": MEAL, "max_energy": MAX_E, "per_band": per_band,
               "overall_verdict": overall, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, r in per_band.items():
        print("%s: n_forage=%s fracs=%s -> %s" % (bk, r["n_forage_gained"], r["class_fracs"], r["verdict"]))
        print("   gain q=%s rem q=%s head q=%s" % (r["gain_quantiles"], r["remaining_quantiles"], r["headroom_quantiles"]))
    print("OVERALL=%s elapsed=%ss -> %s" % (overall, payload["elapsed_s"], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())