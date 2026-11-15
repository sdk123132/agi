"""docs/1094 Stage7 offline root-cause diagnosis of drift causal-chain overfitting.

ZERO new band/worlds.  Reads the already-verified Stage6 global-arm logs
(logs/stage6_2204700/global/life_*_{fit,validation}.jsonl), rebuilds transitions
via transitions_from_log (no world re-run), re-fits a ChainLearner, reproduces the
global score, then attributes errors by action / phase / claim and inspects claim
structure (when conditions, widths, support counts).  Diagnosis only -- no fix is
proposed or applied here (docs/1094: prove-before-experiment).  Verdict tree frozen
in docs/1094 s3.  src/ read-only.  Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import ChainLearner, score_chain, transitions_from_log  # noqa: E402

PREREG = ROOT / "docs" / ("1094_预注册_Stage7_漂移因果链过拟合根因离线诊断_"
                          "零新带_链结构与错误归因.md")
OUT = ROOT / "results" / "stage7_overfit_diag_20261113.json"
SRC_LOG = ROOT / "logs" / "stage6_2204700" / "global"
BAND = 2_204_700
FIT_N = 60
VAL_N = 40
SP_PHASE = 100


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1094 on disk first"
    if not SRC_LOG.exists():
        print("INPUT MISSING", SRC_LOG)
        return 2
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

    # re-fit chain (same protocol as Stage6 global arm: val first, then fit+revise)
    learner = ChainLearner(vocabulary="full")
    for t in val_trans:
        learner.observe_validation(t)
    # group fit transitions by seed to revise per world (approximate: revise once
    # after all fit, since transitions_from_log loses world boundaries; we revise
    # per fit seed using anchor.log grouping)
    by_log = defaultdict(list)
    for t in fit_trans:
        by_log[t.anchor.log if t.anchor else "?"].append(t)
    for lg, ts in by_log.items():
        for t in ts:
            learner.observe_fit(t)
        learner.revise()

    chain = learner.chain
    score = score_chain(chain, val_trans)

    # ---- error attribution ---------------------------------------------------
    by_action = defaultdict(lambda: {"errors": 0, "coverage": 0})
    by_phase = defaultdict(lambda: {"errors": 0, "coverage": 0})
    by_claim = defaultdict(lambda: {"errors": 0, "coverage": 0})
    for t in val_trans:
        pred = chain.predict(t.pre, t.action.kind)
        if pred is None:
            continue
        act = t.action.kind.value
        phase = t.anchor.step // SP_PHASE if t.anchor else -1
        by_action[act]["coverage"] += 1
        by_phase[phase]["coverage"] += 1
        by_claim[pred.claim_id]["coverage"] += 1
        if not pred.effect.holds(t.d_energy, t.d_integrity):
            by_action[act]["errors"] += 1
            by_phase[phase]["errors"] += 1
            by_claim[pred.claim_id]["errors"] += 1

    # ---- claim structure -----------------------------------------------------
    claims_info = []
    empty_when = 0
    for c in chain.claims.values():
        if not c.when:
            empty_when += 1
        ci = by_claim.get(c.id, {"errors": 0, "coverage": 0})
        claims_info.append({
            "id": c.id, "when": list(c.when), "do": c.do.value,
            "width": round(c.then.width, 3),
            "energy_lo": round(c.then.energy_lo, 3),
            "energy_hi": round(c.then.energy_hi, 3),
            "support": len(c.support), "refutations": len(c.refutations),
            "val_errors": ci["errors"], "val_coverage": ci["coverage"],
            "active": c.active})

    total_errors = score.errors
    forage_errors = by_action.get("forage", {}).get("errors", 0)
    forage_frac = forage_errors / total_errors if total_errors else 0.0
    # phase-switch concentration: phases 1,2 (post-switch) vs phase 0
    post_errors = sum(by_phase[p]["errors"] for p in by_phase if p >= 1)
    post_frac = post_errors / total_errors if total_errors else 0.0
    all_empty_when = (empty_when == len(chain.claims))

    # ---- verdict tree (docs/1094 s3) -----------------------------------------
    rebuilt_ok = (score.coverage > 0)
    if not rebuilt_ok:
        verdict = "diag_rebuild_failed"
    elif forage_frac > 0.60:
        verdict = "overfit_forage_dominated"
    elif post_frac > 0.70:
        verdict = "overfit_phase_switch"
    elif all_empty_when:
        verdict = "overfit_no_condition_split"
    else:
        verdict = "overfit_diffuse"

    payload = {"probe": "stage7_overfit_diag", "prereg": "docs/1094",
               "verdict": verdict, "verdict_tree": "docs/1094 s3 first match frozen",
               "offline": True, "new_band_consumed": 0, "new_worlds": 0,
               "src_modified": False,
               "n_fit_trans": len(fit_trans), "n_val_trans": len(val_trans),
               "reproduced_score": score.to_dict(),
               "stage6_global_score_ref": {"errors": 2200, "coverage": 9399,
                                           "correct": 7199},
               "n_claims": len(chain.claims), "empty_when_claims": empty_when,
               "by_action": dict(by_action), "by_phase": dict(by_phase),
               "forage_error_fraction": round(forage_frac, 4),
               "post_switch_error_fraction": round(post_frac, 4),
               "claims": claims_info,
               "seconds": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("rebuilt score:", score.to_dict(), "(Stage6 ref errors2200/coverage9399)")
    print("n_claims", len(chain.claims), "empty_when", empty_when)
    print("by_action:", dict(by_action))
    print("by_phase:", dict(by_phase))
    print("forage_frac", round(forage_frac, 4), "post_switch_frac", round(post_frac, 4))
    print("\nVERDICT:", verdict)
    print("wrote", OUT.name, f"({payload['seconds']}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())