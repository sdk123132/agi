"""docs/1248: precise guarded seal via effect containment (chain line, zero new band).

EffectGuardedSealChain: carve parent b by child a only when a.then.contains(b.then)
(child's effect interval covers parent's => fallback to parent is safe inside child's
region). This is the TRUE fallback-safety condition, vs docs/1245's when-entailment
guard which failed (degenerated to no_seal). Reuses docs/1245 device (_copy_as, FG).

Run: .venv/Scripts/python.exe scripts/seal_guard_effect_experiment.py --workers 2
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
import seal_repair_experiment as SR  # noqa: E402  (_copy_as, NoSealChain, REF)
from viability_agi.chain import ChainLearner, score_chain, predicates as P  # noqa: E402
from viability_agi.chain.chain import CausalChain  # noqa: E402


class EffectGuardedSealChain(CausalChain):
    """Carve parent b by child a only when child's effect contains parent's effect."""
    def copy(self):
        return SR._copy_as(self, EffectGuardedSealChain)

    def seal(self):
        added = []
        live = sorted(self.active(), key=lambda c: c.id)
        for a in live:
            for b in live:
                if a.id == b.id or a.do is not b.do:
                    continue
                if b.then.contains(a.then) or a.subsumes(b):
                    continue
                if not P.consistent(tuple(a.when) + tuple(b.when)):
                    continue
                if any(P.region_contains(a.when, region) for region in b.exceptions):
                    continue
                # GUARD: child a's effect must contain parent b's effect (safe fallback)
                if not a.then.contains(b.then):
                    continue
                b.exceptions = tuple(sorted(set(b.exceptions) | {a.when}))
                added.append((b.id, a.when))
        return added


CHAIN_CLS = {"fine_baseline": CausalChain, "fine_no_seal": SR.NoSealChain,
             "fine_effect_guarded": EffectGuardedSealChain}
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
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    dst = ROOT / "results/seal_guard_effect_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    arms = ("fine_baseline", "fine_no_seal", "fine_effect_guarded")
    tasks = [(arm, bk) for arm in arms for bk in FG.BANDS]
    with Pool(args.workers) as pool:
        results = pool.map(worker, tasks)
    by = {(r["arm"], r["band"]): r for r in results}
    per_band = {}
    for bk in FG.BANDS:
        base = by[("fine_baseline", bk)]
        guard = by[("fine_effect_guarded", bk)]
        noseal = by[("fine_no_seal", bk)]
        cov_ratio = guard["forage_coverage"] / base["forage_coverage"] if base["forage_coverage"] else 0.0
        err_ratio = guard["forage_errors"] / base["forage_errors"] if base["forage_errors"] else 1.0
        selfcheck = abs(base["forage_errors"] - REF[bk]) / REF[bk] <= 0.10
        if not selfcheck:
            verdict = "V5_device_drift"
        elif cov_ratio >= 0.95 and err_ratio <= 1.1:
            verdict = "V1_effect_guarded_repairs"
        elif cov_ratio >= 0.95 and err_ratio > 1.1:
            verdict = "V2_coverage_recovers_errors_rise"
        elif cov_ratio < 0.95:
            verdict = "V3_effect_guarded_no_effect"
        else:
            verdict = "V4_mixed"
        per_band[bk] = {"baseline": base, "no_seal": noseal, "effect_guarded": guard,
                        "guarded_cov_ratio": round(cov_ratio, 4),
                        "guarded_err_ratio": round(err_ratio, 4),
                        "baseline_selfcheck": selfcheck, "verdict": verdict}
    overall = ("V1_effect_guarded_repairs"
               if all(p["verdict"] == "V1_effect_guarded_repairs" for p in per_band.values())
               else "mixed_or_other")
    payload = {"arms": list(arms), "per_band": per_band,
               "overall_verdict": overall, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, p in per_band.items():
        b = p["baseline"]; g = p["effect_guarded"]; n = p["no_seal"]
        print(f"{bk}: base f_err={b['forage_errors']} f_cov={b['forage_coverage']} | "
              f"effect_guarded f_err={g['forage_errors']} f_cov={g['forage_coverage']} "
              f"carves={g['n_seal_carves']} cov_ratio={p['guarded_cov_ratio']} err_ratio={p['guarded_err_ratio']} | "
              f"no_seal f_err={n['forage_errors']} f_cov={n['forage_coverage']} -> {p['verdict']}")
    print(f"OVERALL={overall} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())