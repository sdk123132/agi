"""docs/1236: fine-grained 粮余 bin experiment (1095 direction A,对症 1233).

scripts-layer, src/ read-only. Injects finer 粮余 predicates into P.REGISTRY at
runtime; two arms (coarse=full vocab, fine=full+10 finer bins) replayed on the
SAME Stage6/Stage6b global-arm logs (zero new world). Endpoint: forage errors.

Run: .venv/Scripts/python.exe scripts/fine_grain_bin_experiment.py --workers 4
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

from viability_agi.chain import ChainLearner, score_chain, transitions_from_log, predicates as P  # noqa: E402

BANDS = {"stage6": (ROOT / "logs/stage6_2204700/global", 2_204_700),
         "stage6b": (ROOT / "logs/stage6b_2204900/global", 2_204_900)}
FIT_N = 60
VAL_N = 40
FINE_CUTS = [5.0, 15.0, 30.0, 45.0, 60.0]

# ---- runtime injection of finer 粮余 predicates (src/ untouched) -------------
FINE_NAMES = []
for cut in FINE_CUTS:
    nb = f"粮余低于{int(cut)}"
    na = f"粮余不低于{int(cut)}"
    P.REGISTRY[nb] = P._remaining_below(cut)
    P.REGISTRY[na] = P._remaining_at_least(cut)
    FINE_NAMES.extend([nb, na])
FINE_VOCAB = tuple(sorted(set(P.VOCABULARIES["full"]) | set(FINE_NAMES)))


def load_trans(log_dir, band):
    fit_seeds = list(range(band, band + FIT_N))
    val_seeds = list(range(band + FIT_N, band + FIT_N + VAL_N))
    fit_trans, val_trans = [], []
    for s in fit_seeds:
        p = log_dir / f"life_{s}_fit.jsonl"
        if p.exists():
            fit_trans.extend(transitions_from_log(p))
    for s in val_seeds:
        p = log_dir / f"life_{s}_validation.jsonl"
        if p.exists():
            val_trans.extend(transitions_from_log(p))
    return fit_trans, val_trans


def run_arm(arm, band_key):
    log_dir, band = BANDS[band_key]
    fit_trans, val_trans = load_trans(log_dir, band)
    vocab = "full" if arm == "coarse" else FINE_VOCAB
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
    n_liang_claims = sum(1 for c in learner.chain.active()
                         if any("粮余" in w for w in c.when))
    return {"arm": arm, "band": band_key, "errors": score.errors,
            "coverage": score.coverage, "width": round(score.width, 2),
            "forage_errors": f_err, "forage_coverage": f_cov,
            "n_claims": len(learner.chain.active()),
            "n_liang_claims": n_liang_claims}


def worker(task):
    return run_arm(*task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/fine_grain_bin_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    tasks = [(arm, bk) for arm in ("coarse", "fine") for bk in BANDS]
    with Pool(args.workers) as pool:
        results = pool.map(worker, tasks)
    by = {(r["arm"], r["band"]): r for r in results}

    per_band = {}
    for bk in BANDS:
        c = by[("coarse", bk)]; f = by[("fine", bk)]
        ratio = f["forage_errors"] / c["forage_errors"] if c["forage_errors"] else 1.0
        cov_ratio = f["forage_coverage"] / c["forage_coverage"] if c["forage_coverage"] else 0.0
        # coarse self-check vs stage6 ~2164
        if bk == "stage6":
            selfcheck = abs(c["forage_errors"] - 2164) / 2164 <= 0.10
        else:
            selfcheck = True
        if not selfcheck:
            verdict = "V5_device_replay_drift"
        elif ratio < 0.8 and cov_ratio >= 0.8:
            verdict = "V1_fine_effective"
        elif ratio >= 0.95:
            verdict = "V2_fine_no_effect"
        elif ratio < 0.8 and cov_ratio < 0.8:
            verdict = "V3_collapse"
        else:
            verdict = "V4_intermediate"
        per_band[bk] = {"coarse": c, "fine": f,
                        "forage_errors_ratio": round(ratio, 4),
                        "forage_cov_ratio": round(cov_ratio, 4),
                        "coarse_selfcheck": selfcheck, "verdict": verdict}
    overall = ("V1_fine_effective"
               if all(p["verdict"] == "V1_fine_effective" for p in per_band.values())
               else "mixed_or_other")
    payload = {"fine_cuts": FINE_CUTS, "n_fine_predicates": len(FINE_NAMES),
               "per_band": per_band, "overall_verdict": overall,
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, p in per_band.items():
        c = p["coarse"]; f = p["fine"]
        print(f"{bk}: coarse forage_err={c['forage_errors']} fine forage_err={f['forage_errors']} "
              f"ratio={p['forage_errors_ratio']} cov_ratio={p['forage_cov_ratio']} "
              f"liang_claims c={c['n_liang_claims']}/f={f['n_liang_claims']} -> {p['verdict']}")
    print(f"OVERALL={overall} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())