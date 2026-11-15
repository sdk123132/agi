"""docs/1240: stage6 coverage-collapse diagnosis (pure offline, zero new world).

Replays the SAME Stage6/Stage6b logs as fine_grain_bin_experiment (imported, not
rewritten). For each forage transition that coarse predicts but fine returns None,
classifies WHY fine has no applicable claim:
  C1 liang out of all fine bins / None
  C2 seal-carve blocked (when satisfied but carved by exceptions)
  C3 other condition missing (no claim when fully satisfied, not carved)
  C4 anomaly (when satisfied yet predict None)

Run: .venv/Scripts/python.exe scripts/stage6_coverage_diag.py --workers 2
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

import fine_grain_bin_experiment as FG  # noqa: E402  (injects fine predicates on import)
from viability_agi.chain import ChainLearner, transitions_from_log, predicates as P  # noqa: E402
from viability_agi.environment import ActionType  # noqa: E402

FINE_LIANG = tuple(FG.FINE_NAMES)  # 10 finer 粮余 predicates
REF = {"stage6": 2164, "stage6b": 1203}  # 1237 coarse forage_errors


def build_learner(arm, band_key):
    log_dir, band = FG.BANDS[band_key]
    fit_trans, val_trans = FG.load_trans(log_dir, band)
    vocab = "full" if arm == "coarse" else FG.FINE_VOCAB
    learner = ChainLearner(vocabulary=vocab)
    for t in val_trans:
        learner.observe_validation(t)
    by_log = defaultdict(list)
    for t in fit_trans:
        by_log[t.anchor.log if t.anchor else "?"].append(t)
    for lg, ts in by_log.items():
        for t in ts:
            learner.observe_fit(t)
        learner.revise()
    return learner, val_trans


def classify_none(tr, fine_chain):
    """Mutually exclusive class for a forage transition fine predicts None."""
    obs = tr.pre
    forage_claims = [c for c in fine_chain.active() if c.do is ActionType.FORAGE]
    when_sat = 0
    carve_blocked = 0
    for c in forage_claims:
        when_ok = all(P.holds(n, obs) for n in c.when)
        if not when_ok:
            continue
        carved = any(all(P.holds(n, obs) for n in region) for region in c.exceptions)
        if carved:
            carve_blocked += 1
        else:
            when_sat += 1
    liang = P._nearest_resource_remaining(obs)
    liang_pred_sat = sum(1 for n in FINE_LIANG if P.holds(n, obs))
    if liang is None or liang_pred_sat == 0:
        cls = "C1_liang_out_of_bin"
    elif when_sat == 0 and carve_blocked > 0:
        cls = "C2_seal_carve"
    elif when_sat == 0 and carve_blocked == 0:
        cls = "C3_other_cond_missing"
    else:
        cls = "C4_other"
    return cls, liang, liang_pred_sat, when_sat, carve_blocked


def run_band(band_key):
    coarse, val_trans = build_learner("coarse", band_key)
    fine, _ = build_learner("fine", band_key)
    forage = [tr for tr in val_trans if tr.action.kind.value == "forage"]
    coarse_ferr = 0
    lost = []
    for tr in forage:
        cp = coarse.chain.predict(tr.pre, tr.action.kind)
        if cp is not None and not cp.effect.holds(tr.d_energy, tr.d_integrity):
            coarse_ferr += 1
        fp = fine.chain.predict(tr.pre, tr.action.kind)
        if cp is not None and fp is None:
            cls, liang, lps, ws, cb = classify_none(tr, fine.chain)
            lost.append({"cls": cls, "liang": liang, "liang_pred_sat": lps,
                         "when_sat": ws, "carve_blocked": cb,
                         "d_energy": round(tr.d_energy, 3),
                         "energy": round(tr.pre.energy, 2),
                         "n_visible": len(tr.pre.visible_resources)})
    counts = defaultdict(int)
    for r in lost:
        counts[r["cls"]] += 1
    n = len(lost)
    fracs = {c: round(counts[c] / n, 4) if n else None for c in
             ("C1_liang_out_of_bin", "C2_seal_carve", "C3_other_cond_missing", "C4_other")}
    liangs = sorted(r["liang"] for r in lost if r["liang"] is not None)
    def quant(q):
        if not liangs:
            return None
        i = min(len(liangs) - 1, int(q * len(liangs)))
        return round(liangs[i], 3)
    selfcheck = abs(coarse_ferr - REF[band_key]) / REF[band_key] <= 0.10
    if not selfcheck:
        verdict = "V5_device_drift"
    elif n == 0:
        verdict = "V0_no_collapse"
    elif fracs["C1_liang_out_of_bin"] >= 0.5:
        verdict = "V1_liang_boundary_dominant"
    elif fracs["C3_other_cond_missing"] >= 0.5:
        verdict = "V2_other_cond_dominant"
    elif fracs["C2_seal_carve"] >= 0.5:
        verdict = "V3_seal_carve_dominant"
    else:
        verdict = "V4_mixed"
    return {"band": band_key, "coarse_forage_errors": coarse_ferr,
            "coarse_selfcheck": selfcheck, "n_lost": n,
            "class_counts": dict(counts), "class_fracs": fracs,
            "liang_quantiles": {"p10": quant(0.1), "p25": quant(0.25),
                                "p50": quant(0.5), "p75": quant(0.75), "p90": quant(0.9)},
            "liang_none_count": sum(1 for r in lost if r["liang"] is None),
            "when_sat_dist": dict(sorted(Counter(str(r["when_sat"]) for r in lost).items())),
            "carve_blocked_gt0": sum(1 for r in lost if r["carve_blocked"] > 0),
            "verdict": verdict, "lost_sample": lost[:30]}


def worker(bk):
    return run_band(bk)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    dst = ROOT / "results/stage6_coverage_diag_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    with Pool(args.workers) as pool:
        results = pool.map(worker, list(FG.BANDS))
    per_band = {r["band"]: r for r in results}
    payload = {"per_band": per_band, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, r in per_band.items():
        print(f"{bk}: coarse_ferr={r['coarse_forage_errors']} selfcheck={r['coarse_selfcheck']} "
              f"n_lost={r['n_lost']} fracs={r['class_fracs']} -> {r['verdict']}")
        print(f"   liang_quantiles={r['liang_quantiles']} liang_none={r['liang_none_count']} "
              f"carve_blocked_gt0={r['carve_blocked_gt0']}")
    print(f"elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())