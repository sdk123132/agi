"""docs/1281: headroom bin + no_seal coverage-hole repair (chain, zero new band).

Three arms: headroom_seal (1271 baseline) / headroom_noseal (repair: drop carve) /
full_noseal (control). Tests whether dropping seal carve restores coverage while
headroom predicates keep errors low (no_seal viable with headroom). src/ untouched.

Run: .venv/Scripts/python.exe scripts/headroom_noseal_experiment.py --workers 4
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

import headroom_bin_experiment as HB  # noqa: E402  (HEAD_VOCAB)
import fine_grain_bin_experiment as FG  # noqa: E402
import seal_repair_experiment as SR  # noqa: E402  (NoSealChain)
from viability_agi.chain import ChainLearner, score_chain  # noqa: E402
from viability_agi.chain.chain import CausalChain  # noqa: E402

REF = {"stage6": 117, "stage6b": 74}  # 1271 headroom_seal forage_errors
ARMS = {"headroom_seal": (HB.HEAD_VOCAB, CausalChain),
        "headroom_noseal": (HB.HEAD_VOCAB, SR.NoSealChain),
        "full_noseal": ("full", SR.NoSealChain)}


def run_arm(arm, band_key):
    vocab, cls = ARMS[arm]
    log_dir, band = FG.BANDS[band_key]
    fit_trans, val_trans = FG.load_trans(log_dir, band)
    learner = ChainLearner(vocabulary=vocab)
    learner.chain = cls()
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
    return {"arm": arm, "band": band_key, "errors": score.errors,
            "coverage": score.coverage, "width": round(score.width, 2),
            "forage_errors": f_err, "forage_coverage": f_cov,
            "n_claims": len(learner.chain.active()), "n_seal_carves": len(learner.sealed)}


def worker(task):
    return run_arm(*task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/headroom_noseal_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    tasks = [(arm, bk) for arm in ARMS for bk in FG.BANDS]
    with Pool(args.workers) as pool:
        results = pool.map(worker, tasks)
    by = {(r["arm"], r["band"]): r for r in results}
    per_band = {}
    for bk in FG.BANDS:
        seal = by[("headroom_seal", bk)]
        noseal = by[("headroom_noseal", bk)]
        fullns = by[("full_noseal", bk)]
        cov_ratio = noseal["forage_coverage"] / seal["forage_coverage"] if seal["forage_coverage"] else 0.0
        err_ratio = noseal["forage_errors"] / seal["forage_errors"] if seal["forage_errors"] else 1.0
        selfcheck = abs(seal["forage_errors"] - REF[bk]) / REF[bk] <= 0.10
        if not selfcheck:
            verdict = "R5_device_drift"
        elif cov_ratio >= 1.2 and err_ratio <= 1.5:
            verdict = "R1_noseal_repairs"
        elif cov_ratio >= 1.2 and err_ratio > 1.5:
            verdict = "R2_coverage_up_errors_up"
        elif cov_ratio < 1.2:
            verdict = "R3_noseal_no_coverage_gain"
        else:
            verdict = "R4_mixed"
        per_band[bk] = {"headroom_seal": seal, "headroom_noseal": noseal, "full_noseal": fullns,
                        "noseal_cov_ratio": round(cov_ratio, 4), "noseal_err_ratio": round(err_ratio, 4),
                        "selfcheck": selfcheck, "verdict": verdict}
    vs = [p["verdict"] for p in per_band.values()]
    overall = vs[0] if all(v == vs[0] for v in vs) else "R4_mixed"
    payload = {"per_band": per_band, "overall_verdict": overall,
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, p in per_band.items():
        s = p["headroom_seal"]; n = p["headroom_noseal"]; f = p["full_noseal"]
        print("%s: seal err=%s cov=%s | noseal err=%s cov=%s (cov_r=%s err_r=%s) | full_noseal err=%s cov=%s -> %s" % (
            bk, s["forage_errors"], s["forage_coverage"], n["forage_errors"], n["forage_coverage"],
            p["noseal_cov_ratio"], p["noseal_err_ratio"], f["forage_errors"], f["forage_coverage"], p["verdict"]))
    print("OVERALL=%s elapsed=%ss -> %s" % (overall, payload["elapsed_s"], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())