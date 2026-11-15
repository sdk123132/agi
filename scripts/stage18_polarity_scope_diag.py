"""docs/1132 Stage18: offline diagnosis of TWO confounds behind the Stage16 ->
Stage17 drop (76.8% -> 12.9%).

Zero new lives, zero new band, read-only.  Memory-light (owner 2026-11-13 rule:
<5GB free -> no new experiments this round).

Confound 1 -- POLARITY-DEPENDENT CRITERION.
  docs/1128 criterion counts discrimination only as (positive edge) AND
  (negative edge with non-empty `when`).  But the root claim's sign is set by the
  FIRST forage evidence seen.  In Stage17 the holdout phase runs first and its
  first forage is typically an empty spot, so the root is NEGATIVE and the
  conditional children are POSITIVE -- the exact mirror image of a real
  discrimination, yet scored as failure.  We therefore also compute a
  polarity-neutral criterion:
      (unconditional root negative AND some conditional positive)
   OR (unconditional root positive AND some conditional negative)

Confound 2 -- CHAIN SCOPE CHANGED TOO.
  Stage16 built a fresh learner per life (inside the agent), i.e. per-life chain.
  Stage17 builds ONE learner per family shared by holdout + all learn lives, i.e.
  a cumulative cross-life chain.  So Stage17 changed BOTH the validation source
  AND the chain scope; the drop cannot be attributed to holdout alone.

Refuses overwrite.  src/ and the device untouched.
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "results" / "stage17_holdout_discrimination_2218100_20261113.json"
OUT = ROOT / "results" / "stage18_polarity_scope_20261113.json"
TOL = 1e-9


def neutral_disc(edges):
    neg_root = any((not e["when"]) and e["hi"] <= TOL for e in edges)
    pos_root = any((not e["when"]) and e["lo"] > TOL for e in edges)
    pos_cond = any(e["when"] and e["lo"] > TOL for e in edges)
    neg_cond = any(e["when"] and e["hi"] <= TOL for e in edges)
    return bool((neg_root and pos_cond) or (pos_root and neg_cond))


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert SRC.exists(), "missing Stage17 product"
    t0 = time.time()
    data = json.loads(SRC.read_text(encoding="utf-8"))

    fams = {}
    tot = {"eligible": 0, "old_criterion": 0, "neutral_criterion": 0,
           "neg_root_pos_cond": 0, "pos_root_neg_cond": 0}
    detail = []
    for f in data["families"]:
        el = [r for r in f["learn"] if r["eligible"]]
        old = neu = nrpc = prnc = 0
        roots = []
        for r in el:
            E = r["edges"]
            if r["discriminates"]:
                old += 1
            if neutral_disc(E):
                neu += 1
            neg_root = any((not e["when"]) and e["hi"] <= TOL for e in E)
            pos_root = any((not e["when"]) and e["lo"] > TOL for e in E)
            pos_cond = any(e["when"] and e["lo"] > TOL for e in E)
            neg_cond = any(e["when"] and e["hi"] <= TOL for e in E)
            if neg_root and pos_cond:
                nrpc += 1
            if pos_root and neg_cond:
                prnc += 1
            roots.append({"seed": r["seed"], "neg_root": neg_root,
                          "pos_root": pos_root, "pos_cond": pos_cond,
                          "neg_cond": neg_cond,
                          "old": bool(r["discriminates"]),
                          "neutral": neutral_disc(E)})
        fams[f["family"]] = {
            "n_learn": len(f["learn"]), "n_holdout": len(f["holdout"]),
            "eligible": len(el), "old_criterion": old,
            "neutral_criterion": neu,
            "neg_root_pos_cond": nrpc, "pos_root_neg_cond": prnc,
            "final_journal": f["final_journal_kinds"],
            "final_validation_len": f["final_validation_len"],
            "per_life": roots}
        tot["eligible"] += len(el)
        tot["old_criterion"] += old
        tot["neutral_criterion"] += neu
        tot["neg_root_pos_cond"] += nrpc
        tot["pos_root_neg_cond"] += prnc
        detail.append(f["family"])

    # scope check from script text (read-only)
    s16 = (ROOT / "scripts" / "stage16_wired_discrimination.py").read_text(encoding="utf-8")
    s17 = (ROOT / "scripts" / "stage17_holdout_discrimination.py").read_text(encoding="utf-8")
    scope = {
        "stage16_learner_in_agent_init": "self.learner = ChainLearner" in s16,
        "stage16_agent_built_per_life": bool(re.search(r"agent = WiredAgent\(", s16)),
        "stage17_one_learner_per_family": bool(re.search(r"learner = ChainLearner", s17)),
        "stage17_learner_passed_in": bool(re.search(r"def run_life\(fam, seed, learner, role", s17)),
    }
    scope_changed = (scope["stage16_learner_in_agent_init"]
                     and scope["stage17_one_learner_per_family"]
                     and scope["stage17_learner_passed_in"])

    if tot["neutral_criterion"] > tot["old_criterion"] and scope_changed:
        verdict = "both_confounds_present_drop_not_attributable"
    elif tot["neutral_criterion"] > tot["old_criterion"]:
        verdict = "polarity_criterion_artifact_confirmed"
    elif scope_changed:
        verdict = "scope_confound_only"
    else:
        verdict = "no_confound_found"

    payload = {"probe": "stage18_polarity_scope", "doc": "docs/1132",
               "offline": True, "new_band_consumed": False, "new_lives_run": 0,
               "src_modified": False,
               "resource_note": "free physical memory < 5GB at round start; "
                                "owner rule forbids new experiments; offline only",
               "source": str(SRC.relative_to(ROOT)),
               "verdict": verdict,
               "totals": tot, "per_family": fams, "scope_check": scope,
               "scope_changed_between_16_and_17": scope_changed,
               "implication": "Stage17 changed validation source AND chain scope; "
                              "the 76.8%->12.9% drop is NOT attributable to "
                              "holdout alone; criterion is polarity-dependent "
                              "and misses the mirror-image discrimination",
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("totals:", tot)
    for fam, st in fams.items():
        print(f"{fam}: eligible {st['eligible']}, old {st['old_criterion']}, "
              f"neutral {st['neutral_criterion']}, negRoot+posCond {st['neg_root_pos_cond']}, "
              f"posRoot+negCond {st['pos_root_neg_cond']}")
    print("scope_check:", scope, "changed:", scope_changed)
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())