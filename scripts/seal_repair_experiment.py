"""docs/1244: seal-strategy repair experiment (chain line, zero new band).

Three arms on fine vocabulary, replaying Stage6/Stage6b logs (imported from
fine_grain_bin_experiment). Subclasses override ONLY CausalChain.seal:
  fine_baseline    : standard seal (1237/1241 device)
  fine_no_seal     : seal -> [] (diagnostic: no carve)
  fine_guarded_seal: carve b only when child a's when entails b's when
                     (region_contains(a.when, b.when)) => child covers parent's
                     whole region, fallback safe; otherwise keep parent fallback.

Run: .venv/Scripts/python.exe scripts/seal_repair_experiment.py --workers 2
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

import fine_grain_bin_experiment as FG  # noqa: E402  (injects fine predicates)
from viability_agi.chain import ChainLearner, score_chain, predicates as P  # noqa: E402
from viability_agi.chain.chain import CausalChain  # noqa: E402

REF = {"stage6": 457, "stage6b": 523}  # 1237 fine forage_errors


def _copy_as(chain, cls):
    """copy() preserving subclass (CausalChain.copy hardcodes CausalChain, which
    would silently drop the seal override when _propose/_rebase copy the chain)."""
    from viability_agi.chain.types import Claim
    clone = cls()
    clone.claims = {
        key: Claim(id=c.id, when=c.when, do=c.do, then=c.then,
                   support=list(c.support), refutations=list(c.refutations),
                   origin=c.origin, retired_by=c.retired_by, exceptions=c.exceptions)
        for key, c in chain.claims.items()
    }
    return clone


class NoSealChain(CausalChain):
    def seal(self):
        return []

    def copy(self):
        return _copy_as(self, NoSealChain)


class GuardedSealChain(CausalChain):
    """Carve parent b by child a only when a's region covers b's whole region."""
    def copy(self):
        return _copy_as(self, GuardedSealChain)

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
                # GUARD: child a must cover parent b's entire region for safe fallback
                if not P.region_contains(a.when, b.when):
                    continue
                b.exceptions = tuple(sorted(set(b.exceptions) | {a.when}))
                added.append((b.id, a.when))
        return added


CHAIN_CLS = {"fine_baseline": CausalChain, "fine_no_seal": NoSealChain,
             "fine_guarded_seal": GuardedSealChain}


def run_arm(arm, band_key):
    log_dir, band = FG.BANDS[band_key]
    fit_trans, val_trans = FG.load_trans(log_dir, band)
    learner = ChainLearner(vocabulary=FG.FINE_VOCAB)
    learner.chain = CHAIN_CLS[arm]()  # replace chain with subclass (seal override only)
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
    dst = ROOT / "results/seal_repair_20261114_v2.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    arms = ("fine_baseline", "fine_no_seal", "fine_guarded_seal")
    tasks = [(arm, bk) for arm in arms for bk in FG.BANDS]
    with Pool(args.workers) as pool:
        results = pool.map(worker, tasks)
    by = {(r["arm"], r["band"]): r for r in results}
    per_band = {}
    for bk in FG.BANDS:
        base = by[("fine_baseline", bk)]
        guard = by[("fine_guarded_seal", bk)]
        noseal = by[("fine_no_seal", bk)]
        cov_ratio = guard["forage_coverage"] / base["forage_coverage"] if base["forage_coverage"] else 0.0
        err_ratio = guard["forage_errors"] / base["forage_errors"] if base["forage_errors"] else 1.0
        selfcheck = abs(base["forage_errors"] - REF[bk]) / REF[bk] <= 0.10
        if not selfcheck:
            verdict = "V5_device_drift"
        elif cov_ratio >= 0.95 and err_ratio <= 1.1:
            verdict = "V1_guarded_repairs"
        elif cov_ratio >= 0.95 and err_ratio > 1.1:
            verdict = "V2_coverage_recovers_errors_rise"
        elif cov_ratio < 0.95:
            verdict = "V3_guarded_no_effect"
        else:
            verdict = "V4_mixed"
        per_band[bk] = {"baseline": base, "no_seal": noseal, "guarded_seal": guard,
                        "guarded_cov_ratio": round(cov_ratio, 4),
                        "guarded_err_ratio": round(err_ratio, 4),
                        "baseline_selfcheck": selfcheck, "verdict": verdict}
    overall = ("V1_guarded_repairs"
               if all(p["verdict"] == "V1_guarded_repairs" for p in per_band.values())
               else "mixed_or_other")
    payload = {"arms": list(arms), "per_band": per_band,
               "overall_verdict": overall, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for bk, p in per_band.items():
        b = p["baseline"]; g = p["guarded_seal"]; n = p["no_seal"]
        print(f"{bk}: base f_err={b['forage_errors']} f_cov={b['forage_coverage']} | "
              f"guarded f_err={g['forage_errors']} f_cov={g['forage_coverage']} "
              f"cov_ratio={p['guarded_cov_ratio']} err_ratio={p['guarded_err_ratio']} | "
              f"no_seal f_err={n['forage_errors']} f_cov={n['forage_coverage']} -> {p['verdict']}")
    print(f"OVERALL={overall} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())