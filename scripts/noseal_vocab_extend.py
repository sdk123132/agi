"""1312: no_seal vocabulary extension (chain, scripts layer, zero new band, new threshold 1309).

Tests whether fine_liang alone makes no_seal viable, and whether joint fine+headroom is best.
Five arms: fine_noseal / fine_headroom_noseal / headroom_noseal / fine_seal / full_noseal.
New threshold (1309): err_ok_cross = noseal errors <= full_noseal errors (cross-arm).
Reuse Stage6/6b consumed bands. src/ untouched, results/ append-only.
"""
from __future__ import annotations
import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)
import argparse, json, sys, time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
import headroom_bin_experiment as HB
import fine_grain_bin_experiment as FG
import seal_repair_experiment as SR
import viability_agi.chain.predicates as P
from viability_agi.chain import ChainLearner, score_chain
from viability_agi.chain.chain import CausalChain

OUT = ROOT / "results" / "noseal_vocab_extend_20261115.json"
JOINT_VOCAB = tuple(sorted(set(P.VOCABULARIES["full"]) | set(HB.HEAD_NAMES) | set(FG.FINE_NAMES)))
ARMS = {"fine_noseal": (FG.FINE_VOCAB, SR.NoSealChain),
        "fine_headroom_noseal": (JOINT_VOCAB, SR.NoSealChain),
        "headroom_noseal": (HB.HEAD_VOCAB, SR.NoSealChain),
        "fine_seal": (FG.FINE_VOCAB, CausalChain),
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
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if OUT.exists():
        print("REFUSING to overwrite", OUT); return 2
    t0 = time.time()
    tasks = [(arm, bk) for arm in ARMS for bk in FG.BANDS]
    with Pool(args.workers) as pool:
        results = pool.map(worker, tasks)
    by = {(r["arm"], r["band"]): r for r in results}
    per_band = {}
    for bk in FG.BANDS:
        fine_ns = by[("fine_noseal", bk)]; joint_ns = by[("fine_headroom_noseal", bk)]
        head_ns = by[("headroom_noseal", bk)]; fine_seal = by[("fine_seal", bk)]
        full_ns = by[("full_noseal", bk)]
        # new threshold 1309: err_ok_cross noseal <= full_noseal; cov_ok noseal >= corresponding seal
        fine_cov_ok = fine_ns["forage_coverage"] >= fine_seal["forage_coverage"]
        fine_err_cross = fine_ns["forage_errors"] <= full_ns["forage_errors"]
        fine_no_effect = (fine_ns["forage_errors"] == full_ns["forage_errors"]
                          and fine_ns["forage_coverage"] == full_ns["forage_coverage"])
        joint_err_cross = joint_ns["forage_errors"] <= full_ns["forage_errors"]
        head_err_cross = head_ns["forage_errors"] <= full_ns["forage_errors"]
        # joint best: lowest errors among noseal arms
        noseal_errs = {"fine_noseal": fine_ns["forage_errors"],
                       "fine_headroom_noseal": joint_ns["forage_errors"],
                       "headroom_noseal": head_ns["forage_errors"]}
        best_arm = min(noseal_errs, key=noseal_errs.get)
        per_band[bk] = {"fine_noseal": fine_ns, "fine_headroom_noseal": joint_ns,
                        "headroom_noseal": head_ns, "fine_seal": fine_seal, "full_noseal": full_ns,
                        "fine_cov_ok": fine_cov_ok, "fine_err_cross": fine_err_cross,
                        "fine_no_effect": fine_no_effect,
                        "joint_err_cross": joint_err_cross, "head_err_cross": head_err_cross,
                        "best_noseal_arm": best_arm}
    # verdicts
    fine_viable = all(per_band[bk]["fine_cov_ok"] and per_band[bk]["fine_err_cross"]
                      and not per_band[bk]["fine_no_effect"] for bk in FG.BANDS)
    fine_fails = all(not per_band[bk]["fine_cov_ok"] or not per_band[bk]["fine_err_cross"]
                     for bk in FG.BANDS)
    joint_best = all(per_band[bk]["best_noseal_arm"] == "fine_headroom_noseal" for bk in FG.BANDS)
    if fine_viable and joint_best:
        overall = "V2_joint_best"
    elif fine_viable:
        overall = "V1_fine_noseal_viable"
    elif fine_fails:
        overall = "V3_fine_noseal_fails"
    else:
        overall = "V4_mixed"
    payload = {"probe": "noseal_vocab_extend", "date": "2026-11-15", "docs": "1312/1313",
               "joint_vocab_size": len(JOINT_VOCAB), "threshold": "1309 err_ok_cross (noseal<=full_noseal)",
               "per_band": per_band, "overall_verdict": overall,
               "fine_viable_both_bands": fine_viable, "joint_best_both_bands": joint_best,
               "elapsed_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("overall", overall, "fine_viable", fine_viable, "joint_best", joint_best, flush=True)
    for bk, p in per_band.items():
        print(bk, "fine_ns err/cov", p["fine_noseal"]["forage_errors"], p["fine_noseal"]["forage_coverage"],
              "joint err", p["fine_headroom_noseal"]["forage_errors"],
              "head err", p["headroom_noseal"]["forage_errors"],
              "full_ns err", p["full_noseal"]["forage_errors"],
              "fine_cov_ok", p["fine_cov_ok"], "fine_err_cross", p["fine_err_cross"],
              "best", p["best_noseal_arm"], flush=True)
    print("wrote", OUT, "elapsed", payload["elapsed_s"], flush=True)


if __name__ == "__main__":
    main()