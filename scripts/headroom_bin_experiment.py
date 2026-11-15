"""docs/1270: headroom bin experiment (chain line, zero new band).

Injects high-energy predicates (油不低于/低于 90/95/99) into P.REGISTRY at runtime
(src/ untouched). Three arms: baseline_full / headroom_bin / fine_liang (1237 control).
Tests whether headroom bins reduce forage errors (validates docs/1267 finding that
forage gain is headroom-dominated, not resource-remaining).

Run: .venv/Scripts/python.exe scripts/headroom_bin_experiment.py --workers 4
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

import fine_grain_bin_experiment as FG  # noqa: E402  (injects fine 粮余, exposes FINE_VOCAB)
from viability_agi.chain import ChainLearner, score_chain, predicates as P  # noqa: E402

# ---- runtime injection of headroom (high-energy) predicates -----------------
HEAD_CUTS = [90.0, 95.0, 99.0]
HEAD_NAMES = []
for cut in HEAD_CUTS:
    na = f"油不低于{int(cut)}"
    nb = f"油低于{int(cut)}"
    P.REGISTRY[na] = (lambda c: (lambda obs: obs.energy >= c))(cut)
    P.REGISTRY[nb] = (lambda c: (lambda obs: obs.energy < c))(cut)
    HEAD_NAMES.extend([na, nb])
HEAD_VOCAB = tuple(sorted(set(P.VOCABULARIES["full"]) | set(HEAD_NAMES)))

REF = {"stage6": 2164, "stage6b": 1203}  # 1237 coarse forage_errors
VOCAB = {"baseline_full": "full", "headroom_bin": HEAD_VOCAB, "fine_liang": FG.FINE_VOCAB}


def run_arm(arm, band_key):
    log_dir, band = FG.BANDS[band_key]
    fit_trans, val_trans = FG.load_trans(log_dir, band)
    learner = ChainLearner(vocabulary=VOCAB[arm])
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
    n_head_claims = sum(1 for c in learner.chain.active()
                        if any("油不低于9" in w or "油低于9" in w for w in c.when))
    return {"arm": arm, "band": band_key, "errors": score.errors,
            "coverage": score.coverage, "width": round(score.width, 2),
            "forage_errors": f_err, "forage_coverage": f_cov,
            "n_claims": len(learner.chain.active()), "n_headroom_claims": n_head_claims}


def worker(task):
    return run_arm(*task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/headroom_bin_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    arms = ("baseline_full", "headroom_bin", "fine_liang")
    tasks = [(arm, bk) for arm in arms for bk in FG.BANDS]
    with Pool(args.workers) as pool:
        results = pool.map(worker, tasks)
    by = {(r["arm"], r["band"]): r for r in results}
    per_band = {}
    for bk in FG.BANDS:
        base = by[("baseline_full", bk)]
        head = by[("headroom_bin", bk)]
        fine = by[("fine_liang", bk)]
        err_ratio = head["forage_errors"] / base["forage_errors"] if base["forage_errors"] else 1.0
        cov_ratio = head["forage_coverage"] / base["forage_coverage"] if base["forage_coverage"] else 0.0
        fine_err_ratio = fine["forage_errors"] / base["forage_errors"] if base["forage_errors"] else 1.0
        selfcheck = abs(base["forage_errors"] - REF[bk]) / REF[bk] <= 0.10
        if not selfcheck:
            verdict = "H5_device_drift"
        elif err_ratio <= 0.5 and cov_ratio >= 0.8:
            verdict = "H1_headroom_effective"
        elif err_ratio <= 0.8:
            verdict = "H2_headroom_partial"
        else:
            verdict = "H3_headroom_no_effect"
        per_band[bk] = {"baseline": base, "headroom_bin": head, "fine_liang": fine,
                        "headroom_err_ratio": round(err_ratio, 4),
                        "headroom_cov_ratio": round(cov_ratio, 4),
                        "fine_liang_err_ratio": round(fine_err_ratio, 4),
                        "baseline_selfcheck": selfcheck, "verdict": verdict}
    vs = [p["verdict"] for p in per_band.values()]
    overall = vs[0] if all(v == vs[0] for v in vs) else "H4_mixed"
    payload = {"head_cuts": HEAD_CUTS, "per_band": per_band,
               "overall_verdict": overall, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, p in per_band.items():
        b = p["baseline"]; h = p["headroom_bin"]; f = p["fine_liang"]
        print("%s: base f_err=%s | headroom f_err=%s (ratio=%s cov=%s head_claims=%s) | fine_liang f_err=%s (ratio=%s) -> %s" % (
            bk, b['forage_errors'], h['forage_errors'], p['headroom_err_ratio'],
            p['headroom_cov_ratio'], h['n_headroom_claims'], f['forage_errors'],
            p['fine_liang_err_ratio'], p['verdict']))
    print("OVERALL=%s elapsed=%ss -> %s" % (overall, payload['elapsed_s'], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())