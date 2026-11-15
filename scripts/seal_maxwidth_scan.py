"""docs/1262: max_width intermediate scan (chain line, zero new band).

Five arms (mw 2.5/4.0/6.0/8.0/10.0) on fine vocabulary, standard seal, Stage6/6b.
Pareto analysis: errors_ratio & width_ratio vs mw2.5; knee = errors halved while
width increase <= 3x. src/ untouched, MAX_CLAIM_WIDTH default unchanged.

Run: .venv/Scripts/python.exe scripts/seal_maxwidth_scan.py --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import sys
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

import fine_grain_bin_experiment as FG  # noqa: E402
from viability_agi.chain import ChainLearner, score_chain  # noqa: E402

MWS = {"mw2.5": 2.5, "mw4.0": 4.0, "mw6.0": 6.0, "mw8.0": 8.0, "mw10.0": 10.0}
REF = {"stage6": 457, "stage6b": 523}


def run_arm(arm, band_key):
    log_dir, band = FG.BANDS[band_key]
    fit_trans, val_trans = FG.load_trans(log_dir, band)
    learner = ChainLearner(vocabulary=FG.FINE_VOCAB, max_width=MWS[arm])
    for t in val_trans:
        learner.observe_validation(t)
    by_log = defaultdict(list)
    for t in fit_trans:
        by_log[t.anchor.log if t.anchor else "?"].append(t)
    for lg, ts in by_log.items():
        for t in ts:
            learner.observe_fit(t)
        learner.revise()
    score = score_chain(learner.chain, val_trans)
    f_err = f_cov = 0
    for tr in val_trans:
        if tr.action.kind.value != "forage":
            continue
        pred = learner.chain.predict(tr.pre, tr.action.kind)
        if pred is None:
            continue
        f_cov += 1
        if not pred.effect.holds(tr.d_energy, tr.d_integrity):
            f_err += 1
    return {"arm": arm, "band": band_key, "max_width": MWS[arm], "errors": score.errors,
            "coverage": score.coverage, "width": round(score.width, 2),
            "forage_errors": f_err, "forage_coverage": f_cov,
            "n_claims": len(learner.chain.active()), "n_seal_carves": len(learner.sealed)}


def worker(task):
    return run_arm(*task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/seal_maxwidth_scan_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    tasks = [(arm, bk) for arm in MWS for bk in FG.BANDS]
    with Pool(args.workers) as pool:
        results = pool.map(worker, tasks)
    by = {(r["arm"], r["band"]): r for r in results}
    per_band = {}
    knees = []
    for bk in FG.BANDS:
        base = by[("mw2.5", bk)]
        selfcheck = abs(base["forage_errors"] - REF[bk]) / REF[bk] <= 0.10
        arms_out = {}
        band_knees = []
        for arm in MWS:
            a = by[(arm, bk)]
            er = a["forage_errors"] / base["forage_errors"] if base["forage_errors"] else 1.0
            wr = a["width"] / base["width"] if base["width"] else 1.0
            arms_out[arm] = dict(a, errors_ratio=round(er, 4), width_ratio=round(wr, 4))
            if arm != "mw2.5" and er <= 0.5 and wr <= 3.0:
                band_knees.append(arm)
        if not selfcheck:
            verdict = "P5_device_drift"
        elif band_knees:
            verdict = "P1_knee_found"
            knees.append((bk, band_knees))
        elif all(arms_out[a]["errors_ratio"] > 0.5 for a in MWS if a != "mw2.5"):
            verdict = "P3_no_errors_gain"
        else:
            verdict = "P2_tradeoff_monotone"
        per_band[bk] = {"baseline_selfcheck": selfcheck, "arms": arms_out,
                        "knees": band_knees, "verdict": verdict}
    vs = [p["verdict"] for p in per_band.values()]
    if "P5_device_drift" in vs:
        overall = "P5_device_drift"
    elif all(v == "P1_knee_found" for v in vs):
        overall = "P1_knee_found"
    elif any(v == "P1_knee_found" for v in vs):
        overall = "P4_mixed"
    elif all(v == "P3_no_errors_gain" for v in vs):
        overall = "P3_no_errors_gain"
    else:
        overall = "P2_tradeoff_monotone"
    payload = {"mws": MWS, "per_band": per_band, "overall_verdict": overall,
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, p in per_band.items():
        for arm, a in p["arms"].items():
            print("%s %s: f_err=%s f_cov=%s width=%s err_ratio=%s width_ratio=%s" % (
                bk, arm, a['forage_errors'], a['forage_coverage'], a['width'],
                a['errors_ratio'], a['width_ratio']))
        print("  knees=%s -> %s" % (p["knees"], p["verdict"]))
    print("OVERALL=%s elapsed=%ss -> %s" % (overall, payload['elapsed_s'], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())