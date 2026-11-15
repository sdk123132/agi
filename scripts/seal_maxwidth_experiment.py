"""docs/1258: fine-bin + max_width interaction (chain line, zero new band).

Three arms (mw 2.5/5.0/10.0) on fine vocabulary with STANDARD seal, replaying
Stage6/Stage6b logs. Tests whether relaxing the widen cap (max_width) relieves the
coverage collapse (docs/1237/1255) while keeping low errors. src/ untouched;
MAX_CLAIM_WIDTH default (2.5) unchanged, experiment passes max_width explicitly.

Run: .venv/Scripts/python.exe scripts/seal_maxwidth_experiment.py --workers 4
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

MWS = {"mw2.5": 2.5, "mw5.0": 5.0, "mw10.0": 10.0}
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
            "n_claims": len(learner.chain.active()),
            "n_seal_carves": len(learner.sealed)}


def worker(task):
    return run_arm(*task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/seal_maxwidth_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    tasks = [(arm, bk) for arm in MWS for bk in FG.BANDS]
    with Pool(args.workers) as pool:
        results = pool.map(worker, tasks)
    by = {(r["arm"], r["band"]): r for r in results}
    per_band = {}
    for bk in FG.BANDS:
        base = by[("mw2.5", bk)]
        selfcheck = abs(base["forage_errors"] - REF[bk]) / REF[bk] <= 0.10
        arms_out = {}
        best_verdict = None
        for arm in MWS:
            a = by[(arm, bk)]
            cov_ratio = a["forage_coverage"] / base["forage_coverage"] if base["forage_coverage"] else 0.0
            err_ratio = a["forage_errors"] / base["forage_errors"] if base["forage_errors"] else 1.0
            arms_out[arm] = dict(a, cov_ratio=round(cov_ratio, 4), err_ratio=round(err_ratio, 4))
        if not selfcheck:
            verdict = "V5_device_drift"
        else:
            # judge best relaxing arm (mw5.0 / mw10.0)
            vlist = []
            for arm in ("mw5.0", "mw10.0"):
                cr = arms_out[arm]["cov_ratio"]; er = arms_out[arm]["err_ratio"]
                if cr >= 1.1 and er <= 1.1:
                    vlist.append("V1_width_relaxes_coverage")
                elif cr >= 1.1 and er > 1.1:
                    vlist.append("V2_coverage_up_errors_up")
                else:
                    vlist.append("V3_no_effect")
            if "V1_width_relaxes_coverage" in vlist:
                verdict = "V1_width_relaxes_coverage"
            elif "V2_coverage_up_errors_up" in vlist:
                verdict = "V2_coverage_up_errors_up"
            else:
                verdict = "V3_no_effect"
        per_band[bk] = {"baseline_selfcheck": selfcheck, "arms": arms_out, "verdict": verdict}
    overall = ("V1_width_relaxes_coverage"
               if all(p["verdict"] == "V1_width_relaxes_coverage" for p in per_band.values())
               else "mixed_or_other")
    payload = {"mws": MWS, "per_band": per_band, "overall_verdict": overall,
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, p in per_band.items():
        for arm, a in p["arms"].items():
            print("%s %s: f_err=%s f_cov=%s width=%s carves=%s cov_ratio=%s err_ratio=%s" % (
                bk, arm, a['forage_errors'], a['forage_coverage'], a['width'],
                a['n_seal_carves'], a['cov_ratio'], a['err_ratio']))
        print("  -> %s" % p["verdict"])
    print("OVERALL=%s elapsed=%ss -> %s" % (overall, payload['elapsed_s'], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())