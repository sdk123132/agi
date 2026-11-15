"""docs/1232: why high-error claims (C05/C109) never split a 粮余 child.

ZERO new band/worlds. Replays Stage6 global-arm fit logs, intercepts _propose
to record candidates (widen vs split, separator cut values, 粮余 predicate
competition), and checks whether _nearest_resource_remaining matches the
actually-consumed resource. Diagnosis only, src/ read-only.

Run: .venv/Scripts/python.exe scripts/stage7_split_diag.py
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import ChainLearner, score_chain, transitions_from_log, predicates as P  # noqa: E402

SRC_LOG = ROOT / "logs" / "stage6_2204700" / "global"
BAND = 2_204_700
FIT_N = 60
VAL_N = 40
LIANG = ["粮余低于10", "粮余低于20", "粮余不低于10", "粮余不低于20"]


class DiagLearner(ChainLearner):
    """ChainLearner + _propose interception (no behavior change)."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.propose_log = []   # one record per _propose call on a forage claim

    def _propose(self, claim, transition):
        cands = super()._propose(claim, transition)
        if claim.do.value == "forage":
            kinds = [c.kind for c in cands]
            # separator cut values for this counterexample
            seps = self._separators(claim, transition)
            support_obs = []
            for anchor in claim.support:
                stored = self.evidence.get(anchor)
                if stored is not None:
                    support_obs.append(stored.pre)
            cut_by = {}
            for name in self.vocabulary:
                if name in P.closure(claim.when):
                    continue
                if not P.consistent(tuple(claim.when) + (name,)):
                    continue
                if not P.holds(name, transition.pre):
                    continue
                cut = sum(1 for obs in support_obs if not P.holds(name, obs))
                if cut > 0:
                    cut_by[name] = cut
            # nearest vs consumed resource remaining
            nearest_rem = P._nearest_resource_remaining(transition.pre)
            consumed_id = transition.info.get("consumed_resource_id")
            consumed_rem = None
            for e in transition.pre.visible_resources:
                if e.entity_id == consumed_id:
                    consumed_rem = e.remaining_energy
            self.propose_log.append({
                "claim_id": claim.id, "when": list(claim.when),
                "n_support": len(claim.support),
                "cand_kinds": kinds,
                "has_widen": "widen" in kinds, "has_split": "split" in kinds,
                "separators": seps, "cut_by": cut_by,
                "liang_in_seps": any(n in seps for n in LIANG),
                "liang_cuts": {n: cut_by.get(n, 0) for n in LIANG},
                "max_cut": max(cut_by.values()) if cut_by else 0,
                "nearest_rem": nearest_rem, "consumed_rem": consumed_rem,
                "rem_mismatch": (nearest_rem is not None and consumed_rem is not None
                                 and abs(nearest_rem - consumed_rem) > 1e-6),
            })
        return cands


def main():
    dst = ROOT / "results/stage7_split_diag_20261114_v2.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    if not SRC_LOG.exists():
        print("INPUT MISSING", SRC_LOG); return 2
    t0 = time.time()
    fit_seeds = list(range(BAND, BAND + FIT_N))
    val_seeds = list(range(BAND + FIT_N, BAND + FIT_N + VAL_N))
    fit_trans, val_trans = [], []
    for s in fit_seeds:
        p = SRC_LOG / f"life_{s}_fit.jsonl"
        if p.exists():
            fit_trans.extend(transitions_from_log(p))
    for s in val_seeds:
        p = SRC_LOG / f"life_{s}_validation.jsonl"
        if p.exists():
            val_trans.extend(transitions_from_log(p))

    learner = DiagLearner(vocabulary="full")
    for t in val_trans:
        learner.observe_validation(t)
    by_log = defaultdict(list)
    for t in fit_trans:
        by_log[t.anchor.log if t.anchor else "?"].append(t)
    for lg, ts in by_log.items():
        for t in ts:
            learner.observe_fit(t)
        learner.revise()

    # analyze propose_log for high-error claims C05/C109 (and all forage)
    plog = learner.propose_log
    # identify high-error claims by final val errors
    chain = learner.chain
    val_err_by_claim = defaultdict(int)
    for tr in val_trans:
        pred = chain.predict(tr.pre, tr.action.kind)
        if pred is not None and not pred.effect.holds(tr.d_energy, tr.d_integrity):
            val_err_by_claim[pred.claim_id] += 1
    high_err = {cid for cid, e in val_err_by_claim.items() if e >= 100}

    def stats(records):
        n = len(records)
        if n == 0:
            return {"n": 0}
        widen_only = sum(1 for r in records if r["has_widen"] and not r["has_split"])
        split = sum(1 for r in records if r["has_split"])
        liang_sep = sum(1 for r in records if r["liang_in_seps"])
        liang_lost = sum(1 for r in records if r["liang_in_seps"] and
                         max(r["liang_cuts"].values()) < r["max_cut"])
        rem_mis = sum(1 for r in records if r["rem_mismatch"])
        return {"n": n, "widen_only": widen_only, "split": split,
                "liang_in_seps": liang_sep, "liang_cut_lost": liang_lost,
                "rem_mismatch": rem_mis,
                "widen_only_frac": round(widen_only / n, 4),
                "liang_lost_frac": round(liang_lost / n, 4),
                "rem_mismatch_frac": round(rem_mis / n, 4)}

    all_forage = stats(plog)
    high_err_recs = [r for r in plog if r["claim_id"] in high_err]
    high_stats = stats(high_err_recs)
    # no-candidate counterexamples: neither widen nor split
    no_cand = [r for r in high_err_recs if not r["has_widen"] and not r["has_split"]]
    # among no-cand, how many have max_cut==0 (no separator at all)
    no_cand_zero_cut = sum(1 for r in no_cand if r["max_cut"] == 0)
    # 粮余 cut distribution on high-error counterexamples
    liang_cut_zero = sum(1 for r in high_err_recs if max(r["liang_cuts"].values()) == 0)
    high_stats["no_candidate"] = len(no_cand)
    high_stats["no_candidate_frac"] = round(len(no_cand) / high_stats["n"], 4) if high_stats["n"] else 0
    high_stats["no_cand_zero_cut"] = no_cand_zero_cut
    high_stats["liang_cut_zero"] = liang_cut_zero
    high_stats["liang_cut_zero_frac"] = round(liang_cut_zero / high_stats["n"], 4) if high_stats["n"] else 0
    high_stats["no_cand_sample"] = no_cand[:10]

    # verdict on high-error claims
    if high_stats["n"] == 0:
        verdict = "V5_floor_no_counterexample"
    else:
        w = high_stats["widen_only_frac"]
        ll = high_stats["liang_lost_frac"]
        rm = high_stats["rem_mismatch_frac"]
        if w >= 0.5:
            verdict = "V2_widen_absorbs"
        elif ll >= 0.5:
            verdict = "V1_cut_competition"
        elif rm >= 0.5:
            verdict = "V3_nearest_consumed_mismatch"
        else:
            verdict = "V4_mixed"
    payload = {"band": BAND, "high_err_claims": sorted(high_err),
               "val_err_by_claim": dict(val_err_by_claim),
               "all_forage_propose": all_forage,
               "high_err_propose": high_stats,
               "verdict": verdict,
               "propose_log_sample": plog[:30],
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"high_err_claims={sorted(high_err)}")
    print(f"all_forage: {all_forage}")
    print(f"high_err: {high_stats}")
    print(f"VERDICT={verdict} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())