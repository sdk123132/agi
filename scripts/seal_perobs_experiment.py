"""docs/1254: per-obs dynamic seal fallback (chain line, zero new band).

SafeFallbackChain keeps the STANDARD seal (carve unchanged) but overrides predict:
when matching() is empty (obs lands in a carved region), dynamically fall back to a
carved parent whose when holds, ONLY IF the fallback is safe at this obs (parent's
effect interval contains some applicable child's interval). This is the per-obs
dynamic repair that docs/1249 showed static claim-pair guards cannot achieve.

Run: .venv/Scripts/python.exe scripts/seal_perobs_experiment.py --workers 4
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
import seal_repair_experiment as SR  # noqa: E402  (_copy_as, NoSealChain)
from viability_agi.chain import ChainLearner, score_chain, predicates as P  # noqa: E402
from viability_agi.chain.chain import CausalChain, Prediction  # noqa: E402


class SafeFallbackChain(CausalChain):
    """Standard seal + per-obs safe fallback to carved parents in predict."""
    def copy(self):
        return SR._copy_as(self, SafeFallbackChain)

    def predict(self, obs, action):
        found = self.matching(obs, action)
        if found:
            best = found[0]
            return Prediction(best.id, best.then, len(best.when))
        # matching empty: obs in a carved region. Find carved parents (when holds,
        # but an exception region also holds), then fall back only if safe.
        live = [c for c in self.active() if c.do is action]
        carved_parents = []
        for c in live:
            if not all(P.holds(n, obs) for n in c.when):
                continue
            if any(all(P.holds(n, obs) for n in region) for region in c.exceptions):
                carved_parents.append(c)
        if not carved_parents:
            return None
        # applicable children (when fully holds, not carved) as safety reference
        applicable = [c for c in live
                      if all(P.holds(n, obs) for n in c.when)
                      and not any(all(P.holds(n, obs) for n in r) for r in c.exceptions)]
        safe = []
        for p in carved_parents:
            if any(p.then.contains(c.then) for c in applicable):
                safe.append(p)
        if not safe:
            return None
        safe.sort(key=lambda c: (-len(P.closure(c.when)), c.id))
        best = safe[0]
        return Prediction(best.id, best.then, len(best.when))


CHAIN_CLS = {"fine_baseline": CausalChain, "fine_no_seal": SR.NoSealChain,
             "fine_perobs_fallback": SafeFallbackChain}
REF = {"stage6": 457, "stage6b": 523}


def run_arm(arm, band_key):
    log_dir, band = FG.BANDS[band_key]
    fit_trans, val_trans = FG.load_trans(log_dir, band)
    learner = ChainLearner(vocabulary=FG.FINE_VOCAB)
    learner.chain = CHAIN_CLS[arm]()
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
            "n_claims": len(learner.chain.active()),
            "n_seal_carves": len(learner.sealed)}


def worker(task):
    return run_arm(*task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/seal_perobs_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    arms = ("fine_baseline", "fine_no_seal", "fine_perobs_fallback")
    tasks = [(arm, bk) for arm in arms for bk in FG.BANDS]
    with Pool(args.workers) as pool:
        results = pool.map(worker, tasks)
    by = {(r["arm"], r["band"]): r for r in results}
    per_band = {}
    for bk in FG.BANDS:
        base = by[("fine_baseline", bk)]
        guard = by[("fine_perobs_fallback", bk)]
        noseal = by[("fine_no_seal", bk)]
        cov_ratio = guard["forage_coverage"] / base["forage_coverage"] if base["forage_coverage"] else 0.0
        err_ratio = guard["forage_errors"] / base["forage_errors"] if base["forage_errors"] else 1.0
        selfcheck = abs(base["forage_errors"] - REF[bk]) / REF[bk] <= 0.10
        if not selfcheck:
            verdict = "V5_device_drift"
        elif cov_ratio >= 0.95 and err_ratio <= 1.1:
            verdict = "V1_perobs_repairs"
        elif cov_ratio >= 0.95 and err_ratio > 1.1:
            verdict = "V2_coverage_recovers_errors_rise"
        elif cov_ratio < 0.95:
            verdict = "V3_perobs_no_effect"
        else:
            verdict = "V4_mixed"
        per_band[bk] = {"baseline": base, "no_seal": noseal, "perobs_fallback": guard,
                        "guarded_cov_ratio": round(cov_ratio, 4),
                        "guarded_err_ratio": round(err_ratio, 4),
                        "baseline_selfcheck": selfcheck, "verdict": verdict}
    overall = ("V1_perobs_repairs"
               if all(p["verdict"] == "V1_perobs_repairs" for p in per_band.values())
               else "mixed_or_other")
    payload = {"arms": list(arms), "per_band": per_band,
               "overall_verdict": overall, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, p in per_band.items():
        b = p["baseline"]; g = p["perobs_fallback"]; n = p["no_seal"]
        print("%s: base f_err=%s f_cov=%s | perobs f_err=%s f_cov=%s cov_ratio=%s err_ratio=%s | no_seal f_err=%s f_cov=%s -> %s" % (
            bk, b['forage_errors'], b['forage_coverage'], g['forage_errors'], g['forage_coverage'],
            p['guarded_cov_ratio'], p['guarded_err_ratio'], n['forage_errors'], n['forage_coverage'], p['verdict']))
    print("OVERALL=%s elapsed=%ss -> %s" % (overall, payload['elapsed_s'], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())