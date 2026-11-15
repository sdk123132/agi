"""DIAGNOSTIC PROBE — the cross-config "fresh" arm never learned. Not a judgment.

scripts/_mechanism_cross_config_transfer.py builds its fresh arm as:
    for t in all_transitions: fresh.observe_fit(t)
    fresh.revise()
with no observe_validation call. MechLearner.revise() opens with
    if not self.validation or not self._pending: return []
so the fresh arm returns immediately and keeps its EMPTY initial forms. Its 63.5%
is an unlearned baseline, not re-learning, and the 154.6% ratio compares a learned
model against a no-op.

This probe re-runs the comparison offline on the SAME logged worlds, with a real
fit/validation split, and reports both. No world is run, no src file is changed,
and no verdict is published from this file.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechLearner, transitions_from_log  # noqa: E402
from viability_agi.chain.mechanism import holds, width  # noqa: E402

LOGS = ROOT / "logs/cross_config_test"
SEEDS = list(range(2200000, 2200020))
FIT_SEEDS = SEEDS[:12]
VAL_SEEDS = SEEDS[12:]
TOL = 1e-9


def score(learner, transitions):
    errors = coverage = points = 0
    total = 0.0
    per_action = {}
    for t in transitions:
        b = learner.predict(t.pre, t.action)
        if b is None:
            continue
        coverage += 1
        w = width(b)
        total += w
        points += (w <= TOL)
        ok = holds(b, t.post)
        errors += (not ok)
        d = per_action.setdefault(t.action.kind.value, {"n": 0, "wrong": 0})
        d["n"] += 1
        d["wrong"] += (not ok)
    return {"coverage": coverage, "correct": coverage - errors, "errors": errors,
            "mean_width": round(total / max(1, coverage), 6),
            "point_fraction": round(points / max(1, coverage), 6),
            "per_action": per_action}


def forms(learner):
    return {m.id: {"op": m.op, "terms": m.terms, "gate": m.gate}
            for m in learner.mechanisms()}


def main() -> None:
    if not LOGS.exists():
        raise SystemExit(f"missing {LOGS}")
    fit, val, allts = [], [], []
    for seed in SEEDS:
        p = LOGS / f"life_{seed}.jsonl"
        if not p.exists():
            print("missing log", p.name)
            continue
        ts = transitions_from_log(p)
        allts.extend(ts)
        (fit if seed in FIT_SEEDS else val).extend(ts)
    print(f"worlds {len(SEEDS)}  all {len(allts)}  fit {len(fit)}  val {len(val)}")

    src = ROOT / "results/chain_mech_2193000_v040_20261112_backup.json"
    carried = MechLearner.from_dict(json.loads(src.read_text(encoding="utf-8"))["learner"])

    # Arm A: reproduce the published fresh arm exactly (fit only, no validation).
    noop = MechLearner()
    for t in allts:
        noop.observe_fit(t)
    entries = noop.revise()
    a = {"revise_entries": len(entries), "accepts": noop.accepts, "rollbacks": noop.rollbacks,
         "forms": forms(noop), "score_on_all": score(noop, allts)}
    print("\nA reproduce published fresh arm: revise entries", len(entries),
          "accepts", noop.accepts)
    print("  forms", json.dumps(a["forms"], ensure_ascii=False))
    print("  score", json.dumps({k: v for k, v in a["score_on_all"].items()
                                 if k != "per_action"}, ensure_ascii=False))

    # Arm B: fresh with a real fit/validation split, scored on held-out worlds.
    fresh = MechLearner()
    for t in fit:
        fresh.observe_fit(t)
    for t in val:
        fresh.observe_validation(t)
    entries_b = fresh.revise()
    b = {"revise_entries": len(entries_b), "accepts": fresh.accepts,
         "rollbacks": fresh.rollbacks, "forms": forms(fresh),
         "score_on_val": score(fresh, val)}
    print("\nB fresh with real split: revise entries", len(entries_b),
          "accepts", fresh.accepts, "rollbacks", fresh.rollbacks)
    print("  forms", json.dumps(b["forms"], ensure_ascii=False))
    print("  score", json.dumps(b["score_on_val"], ensure_ascii=False))

    c = {"score_on_val": score(carried, val)}
    print("\nC carried on the SAME held-out worlds:")
    print("  score", json.dumps(c["score_on_val"], ensure_ascii=False))

    ratio = (c["score_on_val"]["correct"] / b["score_on_val"]["correct"]
             if b["score_on_val"]["correct"] else None)
    print("\ncarried/fresh on identical held-out transitions:", ratio)
    print("pinned params fresh:", json.dumps(
        {p.name: [p.lo, p.hi] for p in sorted(fresh.params.all(), key=lambda x: x.name)
         if p.pinned}, ensure_ascii=False))

    out = ROOT / "results/chain_mech_cross_config_diagnostic_20261112.json"
    out.write_text(json.dumps({
        "note": "DIAGNOSTIC PROBE, not a judgment. Offline on logs/cross_config_test. "
                "No src changed, no world run.",
        "defect": "published fresh arm calls revise() with no observe_validation; "
                  "revise() returns [] so no form is ever grown",
        "fit_seeds": FIT_SEEDS, "val_seeds": VAL_SEEDS,
        "n_fit_transitions": len(fit), "n_val_transitions": len(val),
        "A_published_fresh_reproduced": a,
        "B_fresh_real_split": b,
        "C_carried_same_val": c,
        "carried_over_fresh_on_identical_val": ratio,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out.name)


if __name__ == "__main__":
    main()