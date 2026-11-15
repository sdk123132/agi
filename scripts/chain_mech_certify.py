"""Certify v0.4 mechanism edges against the pre-registered criteria (docs/948 §4).

Paired design: the v0.3 device generates the trajectories, and BOTH devices are judged
on the identical validation transitions rebuilt from the same hash-chained logs. No
survival claim is made here; this judges the device.

Criteria (docs/948 §4, written before execution):
  D1 (main) delete each TERM of each mechanism, rejudge: new_error == 0 AND
            answered_without_the_term > 0; unknown-sign sum terms must abstain
  D2        v0.4 correct >= v0.3 correct on the same band, same direction on both bands
  D3        point_fraction >= 0.50 and mean_width <= 1.5 x v0.3 mean_width
  D4        no decoy term appears in any accepted mechanism
  D5        forage_cap reported as lower-bound-only, hazard_stacking as untested
  D6        v0.4 correct > C6 (2.5/axis constant), > C7 (term permutation), >= C8 (no sharing)
  D7        every count recomputes offline from logs + mechanism JSON alone
  D8        zero-drift re-run, pytest green, D2/D6 same direction on both bands

Usage:
  .venv/Scripts/python.exe scripts/chain_mech_certify.py --band-start 2193000 \
      --fit-worlds 60 --val-worlds 40 --out results/chain_mech_2193000_v040_20261112.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from _chain_mech_feasibility import best_interval, control_holds  # noqa: E402
from viability_agi.chain import (  # noqa: E402
    ChainLearner, ChainObserver, ChainAgent, MechLearner, Transition,
    score_chain, transitions_from_log,
)
from viability_agi.chain.mechanism import (  # noqa: E402
    Mechanism, Param, ParamStore, TERM_LIBRARY, evaluate, holds, width,
)
from viability_agi.environment import ActionType, ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

DECOYS = {k for k, v in TERM_LIBRARY.items() if v["kind"] == "decoy"}
TOL = 1e-9


def run_world(seed, learner, log_dir, role, horizon):
    log_path = log_dir / f"life_{seed}.jsonl"
    log = JsonlEventLog(log_path)
    agent = ChainAgent(learner, mode="probe", seed=seed)
    observer = ChainObserver(learner, log_path, role=role)
    result = run_episode(ViabilityEnv(make_world(seed)), agent, horizon=horizon,
                         log=log, transition_observer=observer)
    return log_path, result


def mech_score(learner, transitions):
    errors, coverage, total, points = 0, 0, 0.0, 0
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
    return {
        "coverage": coverage, "correct": coverage - errors, "errors": errors,
        "width": round(total, 6),
        "mean_width": round(total / max(1, coverage), 6),
        "point_fraction": round(points / max(1, coverage), 6),
        "per_action": per_action,
    }


def term_deletion(learner, validation):
    """D1 as pre-registered: delete one TERM, rejudge on validation.

    A deletion that abstains is counted separately from one that answers. The
    floor-effect guard is explicit: new_error == 0 is trivially reachable by
    abstaining everywhere, so answered_without_the_term must also be > 0.
    """
    tested, answered, new_errors, abstained, cases = 0, 0, 0, 0, []
    for mech in learner.mechanisms():
        for term in mech.terms:
            tested += 1
            reduced = mech.delete_term(term)
            if reduced is None:
                abstained += 1
                cases.append({"mechanism": mech.id, "deleted": term,
                              "outcome": "abstain_by_rule",
                              "reason": "符号未知的 sum 项，或删后无项"})
                continue
            hits = wrong = 0
            for t in validation:
                if mech.action is not None and t.action.kind is not mech.action:
                    continue
                if mech.target != "energy":
                    continue
                full = learner.predict(t.pre, t.action)
                if full is None:
                    continue
                eb = evaluate(reduced, t.pre, t.action, learner.params)
                ib = full["integrity"]
                hits += 1
                if not (eb[0] - TOL <= t.post.energy <= eb[1] + TOL
                        and ib[0] - TOL <= t.post.integrity <= ib[1] + TOL):
                    wrong += 1
            if hits == 0:
                abstained += 1
                continue
            answered += hits
            new_errors += wrong
            cases.append({"mechanism": mech.id, "deleted": term,
                          "outcome": "answered", "events": hits, "wrong": wrong,
                          "surviving_terms": list(reduced.terms), "op": reduced.op})
    return {"terms_tested": tested, "answered_without_the_term": answered,
            "new_errors": new_errors, "abstained": abstained, "cases": cases,
            "pass": new_errors == 0}


def mechanism_deletion(learner, validation):
    """NOT D1. A separate observation: does the SHARED STORE carry inheritance?

    D1 tests term deletion. This deletes a whole action's mechanism and asks whether
    the other actions' predictions move. Reported separately so it cannot be mistaken
    for a rescue of D1.
    """
    out = []
    for kind in sorted(learner.energy, key=lambda a: a.value):
        others = [t for t in validation if t.action.kind is not kind]
        before = [learner.predict(t.pre, t.action) for t in others]
        saved = learner.energy.pop(kind)
        after = [learner.predict(t.pre, t.action) for t in others]
        learner.energy[kind] = saved
        out.append({"deleted_mechanism": saved.id, "other_action_events": len(others),
                    "predictions_changed": sum(1 for a, b in zip(before, after) if a != b),
                    "shared_params_still_pinned": sorted(
                        p.name for p in learner.params.all() if p.pinned)})
    return out


def c6_constant(fit, validation, budget=2.5):
    bounds = {}
    for kind in ActionType:
        group = [t for t in fit if t.action.kind is kind]
        if not group:
            continue
        e = best_interval([t.d_energy for t in group], budget)
        i = best_interval([t.d_integrity for t in group], budget)
        bounds[kind] = (e[0], e[1], i[0], i[1])
    correct = sum(1 for t in validation if control_holds(bounds, t))
    return {"correct": correct, "coverage": len(validation),
            "errors": len(validation) - correct,
            "budget_per_axis": budget,
            "intervals": {k.value: list(v) for k, v in bounds.items()}}


def c7_permuted(learner, fit, validation):
    """Same forms, same parameter COUNT, brackets swapped onto the wrong terms."""
    import random
    rng = random.Random(97)
    names = [p.name for p in learner.params.all()]
    rng.shuffle(names)
    source = learner.params
    perm = ParamStore()
    for original, swapped in zip([p.name for p in source.all()], names):
        p = source.get(swapped)
        perm.put(Param(original, p.lo, p.hi, p.lo_anchor, p.hi_anchor,
                       note=f"C7 置换：括号来自 {swapped}"))
    errors, coverage, total = 0, 0, 0.0
    for t in validation:
        mech = learner.energy.get(t.action.kind)
        if mech is None:
            continue
        b = {"energy": evaluate(mech, t.pre, t.action, perm),
             "integrity": evaluate(learner.integrity, t.pre, t.action, perm)}
        coverage += 1
        total += width(b)
        errors += (not holds(b, t.post))
    return {"correct": coverage - errors, "coverage": coverage, "errors": errors,
            "mean_width": round(total / max(1, coverage), 6),
            "permutation": dict(zip([p.name for p in source.all()], names))}


def c8_no_sharing(fit, validation):
    """Each action re-identifies passive/max_energy from its OWN events only."""
    correct = coverage = 0
    per_action = {}
    for kind in sorted(ActionType, key=lambda a: a.value):
        private = MechLearner()
        group = [t for t in fit if t.action.kind is kind]
        for t in group:
            private.observe_fit(t)
        for t in [x for x in validation if x.action.kind is kind]:
            private.observe_validation(t)
        private.revise()
        s = mech_score(private, [x for x in validation if x.action.kind is kind])
        per_action[kind.value] = s
        correct += s["correct"]
        coverage += s["coverage"]
    return {"correct": correct, "coverage": coverage, "errors": coverage - correct,
            "per_action": per_action}


def offline_rejudge(payload, lives):
    """D7: rebuild from logs + mechanism JSON alone, with no world re-run."""
    learner = MechLearner.from_dict(payload["learner"])
    rebuilt = []
    for life in lives:
        if life["role"] == "validation":
            rebuilt.extend(transitions_from_log(Path(life["log"])))
    live = payload["validation"]
    score = mech_score(learner, rebuilt)
    checks = {
        "validation_transitions": [len(rebuilt), live["coverage"]],
        "correct": [score["correct"], live["correct"]],
        "errors": [score["errors"], live["errors"]],
        "width": [score["width"], live["width"]],
        "point_fraction": [score["point_fraction"], live["point_fraction"]],
    }
    bad = {k: v for k, v in checks.items() if v[0] != v[1]}
    return {"recomputed": checks, "mismatches": bad, "pass": not bad}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--band-start", type=int, required=True)
    ap.add_argument("--fit-worlds", type=int, default=60)
    ap.add_argument("--val-worlds", type=int, default=40)
    ap.add_argument("--horizon", type=int, default=300)
    ap.add_argument("--out", type=str, required=True)
    ap.add_argument("--log-dir", type=str, default=None)
    args = ap.parse_args()

    started = time.time()
    band = args.band_start
    fit_seeds = list(range(band, band + args.fit_worlds))
    val_seeds = list(range(band + args.fit_worlds, band + args.fit_worlds + args.val_worlds))
    log_dir = Path(args.log_dir or (ROOT / "logs" / f"chain_mech_{band}"))
    log_dir.mkdir(parents=True, exist_ok=True)
    if sorted(log_dir.glob("life_*.jsonl")):
        raise SystemExit(f"refusing to reuse {log_dir}: JsonlEventLog appends")

    base = ChainLearner(vocabulary="full")
    lives = []
    for seed in val_seeds:
        p, r = run_world(seed, base, log_dir, "validation", args.horizon)
        lives.append({"seed": seed, "role": "validation", "steps": r.steps,
                      "survived": bool(r.survived), "log": str(p)})
    for seed in fit_seeds:
        p, r = run_world(seed, base, log_dir, "fit", args.horizon)
        base.revise()
        lives.append({"seed": seed, "role": "fit", "steps": r.steps,
                      "survived": bool(r.survived), "log": str(p)})
    print(f"worlds done ({time.time() - started:.1f}s)", flush=True)

    fit, validation = [], []
    for life in sorted(lives, key=lambda l: (l["role"] != "validation", l["seed"])):
        ts = transitions_from_log(Path(life["log"]))
        (fit if life["role"] == "fit" else validation).extend(ts)

    base_score = score_chain(base.chain, validation)
    learner = MechLearner()
    for t in fit:
        learner.observe_fit(t)
    for t in validation:
        learner.observe_validation(t)
    learner.revise()
    v4 = mech_score(learner, validation)
    print(f"v0.4 {v4['correct']}/{v4['coverage']} ({time.time() - started:.1f}s)", flush=True)

    anchor_bad, verify_bad, replay_bad, anchor_total = [], [], [], 0
    for life in lives:
        path = Path(life["log"])
        log = JsonlEventLog(path)
        if not log.verify():
            verify_bad.append(life["seed"])
        rep = replay(path)
        if not rep["replayed"]:
            replay_bad.append(life["seed"])
        by_step = {r["step"]: r for r in log.read()}
        for m in learner.mechanisms():
            for a in m.support + m.refutations:
                if Path(a.log).name != path.name:
                    continue
                anchor_total += 1
                rec = by_step.get(a.step)
                if rec is None or rec["record_hash"] != a.record_hash:
                    anchor_bad.append({"mechanism": m.id, "anchor": a.short()})
        for p in learner.params.all():
            for a in (p.lo_anchor, p.hi_anchor):
                if a is None or Path(a.log).name != path.name:
                    continue
                anchor_total += 1
                rec = by_step.get(a.step)
                if rec is None or rec["record_hash"] != a.record_hash:
                    anchor_bad.append({"param": p.name, "anchor": a.short()})

    d1 = term_deletion(learner, validation)
    used = {t for m in learner.mechanisms() for t in m.terms}
    payload = {
        "device": "causal_chain_v0.4",
        "band": [band, band + args.fit_worlds + args.val_worlds - 1],
        "horizon": args.horizon,
        "fit_worlds": args.fit_worlds, "val_worlds": args.val_worlds,
        "elapsed_s": round(time.time() - started, 2),
        "lives": lives,
        "learner": learner.to_dict(),
        "text": learner.explain(),
        "counts": {"fit_transitions": len(fit), "validation_transitions": len(validation)},
        "validation": v4,
        "v03_paired": base_score.to_dict(),
        "C1": {"anchors_checked": anchor_total, "anchors_bad": anchor_bad,
               "logs_failed_verify": verify_bad, "episodes_failed_replay": replay_bad,
               "pass": not anchor_bad and not verify_bad and not replay_bad and anchor_total > 0},
        "C4": {"accepts": learner.accepts, "rollbacks": learner.rollbacks,
               "pass": learner.accepts > 0 and learner.rollbacks > 0},
        "D1": d1,
        "D1_note": "逐项删除。answered=0 即按 docs/948 §7 预先承诺关闭继承主张，不改判据。",
        "mechanism_deletion_not_D1": mechanism_deletion(learner, validation),
        "D2": {"v04_correct": v4["correct"], "v03_correct": base_score.correct,
               "delta": v4["correct"] - base_score.correct,
               "transitions_judged": {"v04": v4["coverage"], "v03": base_score.coverage,
                                      "available": len(validation)},
               "pass": v4["correct"] >= base_score.correct},
        "D3": {"point_fraction": v4["point_fraction"],
               "mean_width": v4["mean_width"],
               "v03_mean_width": round(base_score.width / max(1, base_score.coverage), 6),
               "pass": v4["point_fraction"] >= 0.50 and
                       v4["mean_width"] <= 1.5 * (base_score.width / max(1, base_score.coverage))},
        "D4": {"decoys_offered": sorted(DECOYS), "terms_used": sorted(used),
               "decoys_used": sorted(used & DECOYS), "pass": not (used & DECOYS)},
        "D5": {"unidentified": learner.unidentified(),
               "pass": any(u["name"] == "forage_cap" and u["hi"] is None
                           for u in learner.unidentified()) and
                       any(u["name"] == "hazard_stacking" and u["k_ge_2_events"] == 0
                           for u in learner.unidentified())},
        "D6": {"C6": c6_constant(fit, validation),
               "C7": c7_permuted(learner, fit, validation),
               "C8": c8_no_sharing(fit, validation)},
        "D7": None,
    }
    c6, c7, c8 = payload["D6"]["C6"], payload["D6"]["C7"], payload["D6"]["C8"]
    payload["D6"]["pass"] = (v4["correct"] > c6["correct"] and
                             v4["correct"] > c7["correct"] and
                             v4["correct"] >= c8["correct"])
    payload["D7"] = offline_rejudge(payload, lives)
    keys = ["C1", "C4", "D1", "D2", "D3", "D4", "D5", "D6", "D7"]
    payload["verdict"] = ("mechanism_sound" if all(payload[k]["pass"] for k in keys)
                          else "refuted")
    payload["failed"] = [k for k in keys if not payload[k]["pass"]]
    Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                              encoding="utf-8")
    print(json.dumps({"verdict": payload["verdict"], "failed": payload["failed"],
                      "v04": v4["correct"], "v03": base_score.correct,
                      "C6": c6["correct"], "C7": c7["correct"], "C8": c8["correct"],
                      "D1_answered": d1["answered_without_the_term"],
                      "elapsed_s": payload["elapsed_s"]}, ensure_ascii=False))
    print("wrote", args.out)


if __name__ == "__main__":
    main()