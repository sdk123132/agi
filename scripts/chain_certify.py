"""Run the causal-chain framework and certify the device.

This round judges the DEVICE, not survival. Nothing here reports a survival advantage.

Checks:
  C1  every claim anchor resolves in a hash-chained log, and every episode replays
  C2  judgment is by counted concrete counterexamples (no interval estimate anywhere)
  C3  leave-one-out raw counts, split into NEW vs INHERITED errors (docs/930 §1.3)
  C4  the revision loop produced both an accept and a rollback
  C5  a chain induced from shuffled condition/outcome pairings must NOT predict as well

docs/930 criteria:
  D1-new     leave-one-out NEW errors == 0        (929 baseline 91 / 29)  <- main judgment
  D1-strict  leave-one-out wrong total, reported  (929 baseline 135 / 64)
  D2         full-chain validation correct >= 929 (4250 / 3875), same transitions
  D3         new errors in all three leak classes == 0
  D4         uncarved conflicts == 0 and duplicate live regions == 0
  D5         C1, C2, C4, C5 all still pass
  D6         the judgment recomputes offline from the logs + chain JSON alone

Usage:
  .venv/Scripts/python.exe scripts/chain_certify.py --band-start 2190000 \
      --vocabulary full --baseline-correct 4250 --baseline-wrong 135 --baseline-new 91 \
      --log-dir logs/chain_2190000_v030_full --out results/x.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import statistics
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import (  # noqa: E402
    CausalChain, ChainAgent, ChainLearner, ChainObserver, Transition, score_chain,
    transitions_from_log,
)
from viability_agi.chain import predicates as chain_predicates  # noqa: E402
from viability_agi.environment import ActionType, ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.replay import replay  # noqa: E402


def run_world(seed, learner, log_dir, role, horizon, mode="probe"):
    log_path = log_dir / f"life_{seed}.jsonl"
    log = JsonlEventLog(log_path)
    agent = ChainAgent(learner, mode=mode, seed=seed)
    observer = ChainObserver(learner, log_path, role=role)
    result = run_episode(
        ViabilityEnv(make_world(seed)), agent, horizon=horizon, log=log,
        transition_observer=observer,
    )
    return log_path, log, result


def shuffled_transitions(transitions, seed):
    """Destroy the condition->outcome link, keep the action and the marginals."""
    rng = random.Random(seed)
    by_action = {}
    for transition in transitions:
        by_action.setdefault(transition.action.kind, []).append(transition)
    out = []
    for kind in sorted(by_action, key=lambda k: k.value):
        group = by_action[kind]
        deltas = [(t.d_energy, t.d_integrity) for t in group]
        rng.shuffle(deltas)
        for transition, (de, di) in zip(group, deltas):
            post = replace(
                transition.pre,
                energy=max(0.0, transition.pre.energy + de),
                integrity=max(0.0, transition.pre.integrity + di),
            )
            out.append(Transition(transition.pre, transition.action, post,
                                  dict(transition.info), transition.anchor))
    return out


def leave_one_out(chain, validation, min_support=3):
    """Remove one edge at a time; can the chain still answer, and is it still right?

    A wrong fallback is only an inheritance defect if the chain was RIGHT before the
    deletion. If it was already wrong there, the fallback repeats an error the chain
    owns, and no carve-out rule can remove it without abolishing subsumption itself
    (docs/930 §1.3).
    """
    removable = [c for c in chain.active() if len(c.support) >= min_support]
    answered, correct, orphaned, tested = 0, 0, 0, 0
    per_claim = []
    wrong_cases = []
    for claim in sorted(removable, key=lambda c: c.id):
        reduced = chain.copy()
        del reduced.claims[claim.id]
        hits = 0
        still_answered = 0
        still_correct = 0
        for transition in validation:
            full = chain.predict(transition.pre, transition.action.kind)
            if full is None or full.claim_id != claim.id:
                continue
            hits += 1
            fallback = reduced.predict(transition.pre, transition.action.kind)
            if fallback is None:
                continue
            still_answered += 1
            if fallback.effect.holds(transition.d_energy, transition.d_integrity):
                still_correct += 1
                continue
            other = chain.claims[fallback.claim_id]
            if claim.same_region(other):
                relation = "same_region"
            elif other.subsumes(claim):
                relation = "entailment_parent"
            elif claim.subsumes(other):
                relation = "fallback_more_specific"
            else:
                relation = "sibling_overlap"
            wrong_cases.append({
                "removed": claim.id, "fell_back_to": fallback.claim_id,
                "removed_when": list(claim.when), "fallback_when": list(other.when),
                "relation": relation,
                "kind": (
                    "new_error"
                    if full.effect.holds(transition.d_energy, transition.d_integrity)
                    else "inherited_error"
                ),
                "claimed": fallback.effect.show(),
                "observed_energy": transition.d_energy,
                "observed_integrity": transition.d_integrity,
                "anchor": transition.anchor.short() if transition.anchor else None,
            })
        if hits == 0:
            continue
        tested += 1
        answered += still_answered
        correct += still_correct
        orphaned += hits - still_answered
        per_claim.append({
            "claim_id": claim.id, "queries": hits,
            "answered_without_it": still_answered, "correct_without_it": still_correct,
        })
    by_kind, by_relation, cross = {}, {}, {}
    for case in wrong_cases:
        by_kind[case["kind"]] = by_kind.get(case["kind"], 0) + 1
        by_relation[case["relation"]] = by_relation.get(case["relation"], 0) + 1
        key = f'{case["kind"]}|{case["relation"]}'
        cross[key] = cross.get(key, 0) + 1
    return {
        "claims_tested": tested, "queries": answered + orphaned,
        "answered_without_the_edge": answered, "correct_without_the_edge": correct,
        "wrong_without_the_edge": answered - correct,
        "abstained_without_the_edge": orphaned,
        "new_errors": by_kind.get("new_error", 0),
        "inherited_errors": by_kind.get("inherited_error", 0),
        "by_relation": by_relation, "cross": cross,
        "table_would_answer": 0, "per_claim": per_claim, "wrong_cases": wrong_cases,
    }


def forage_edges(chain, evidence):
    """What the FORAGE edges' support events actually saw: nearest resource remaining.

    Same measure as scripts/_chain_proxy_probe.py, so docs/928 D3 is checkable against
    the 927 baseline table without re-reading the logs.
    """
    out = {}
    for claim in sorted(chain.active(), key=lambda c: c.id):
        if claim.do is not ActionType.FORAGE:
            continue
        remaining = []
        energies = []
        for a in claim.support:
            transition = evidence.get(a)
            if transition is None:
                continue
            energies.append(transition.pre.energy)
            if not transition.pre.visible_resources:
                continue
            pos = transition.pre.position
            near = min(
                transition.pre.visible_resources,
                key=lambda r: math.hypot(r.x - pos[0], r.y - pos[1]),
            )
            if near.remaining_energy is not None:
                remaining.append(near.remaining_energy)
        out[claim.id] = {
            "when": list(claim.when),
            "exceptions": [list(region) for region in claim.exceptions],
            "then": claim.then.to_dict(),
            "support_total": len(claim.support),
            "support_with_resource_visible": len(remaining),
            "remaining_min": min(remaining) if remaining else None,
            "remaining_median": statistics.median(remaining) if remaining else None,
            "remaining_max": max(remaining) if remaining else None,
            "energy_min": min(energies) if energies else None,
            "energy_median": statistics.median(energies) if energies else None,
            "energy_max": max(energies) if energies else None,
        }
    return out


def offline_rejudge(payload, lives):
    """D6: recompute the judgment from the written artifact and the logs, nothing else.

    A reader who does not trust this runner can do the same thing: load the chain JSON,
    rebuild the transitions from the hash-chained logs, and count. If the numbers do not
    match, the judgment is not auditable and the device fails.
    """
    chain = CausalChain.from_dict(payload["chain"])
    rebuilt = []
    for life in lives:
        if life["role"] == "validation":
            rebuilt.extend(transitions_from_log(Path(life["log"])))
    score = score_chain(chain, rebuilt)
    loo = leave_one_out(chain, rebuilt)
    live = payload["C5"]["real"]
    checks = {
        "validation_transitions": [len(rebuilt), payload["counts"]["validation_transitions"]],
        "errors": [score.errors, live["errors"]],
        "coverage": [score.coverage, live["coverage"]],
        "correct": [score.correct, live["correct"]],
        "width": [round(score.width, 6), live["width"]],
        "wrong_without_the_edge": [
            loo["wrong_without_the_edge"], payload["C3"]["wrong_without_the_edge"]
        ],
        "new_errors": [loo["new_errors"], payload["C3"]["new_errors"]],
    }
    bad = {k: v for k, v in checks.items() if v[0] != v[1]}
    return {"recomputed": checks, "mismatches": bad, "pass": not bad}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--band-start", type=int, required=True)
    parser.add_argument("--fit-worlds", type=int, default=12)
    parser.add_argument("--val-worlds", type=int, default=8)
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--control-seed", type=int, default=97)
    parser.add_argument("--baseline-correct", type=int, required=True,
                        help="docs/929 full-chain validation correct count for this band")
    parser.add_argument("--baseline-wrong", type=int, required=True,
                        help="docs/929 leave-one-out wrong answer count for this band")
    parser.add_argument("--baseline-new", type=int, required=True,
                        help="docs/929 leave-one-out NEW error count for this band")
    parser.add_argument("--vocabulary", type=str, default="full",
                        choices=sorted(chain_predicates.VOCABULARIES))
    parser.add_argument("--out", type=str, required=True)
    parser.add_argument("--log-dir", type=str, default=None)
    args = parser.parse_args()

    started = time.time()
    band = args.band_start
    fit_seeds = list(range(band, band + args.fit_worlds))
    val_seeds = list(range(band + args.fit_worlds, band + args.fit_worlds + args.val_worlds))
    log_dir = Path(args.log_dir or (ROOT / "logs" / f"chain_{band}"))
    log_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted(log_dir.glob("life_*.jsonl"))
    if existing:
        raise SystemExit(
            f"refusing to reuse {log_dir}: {len(existing)} episode logs already there. "
            "JsonlEventLog appends, so a second run would put a second reset in each log "
            "and break replay. Use a fresh band or --log-dir."
        )

    learner = ChainLearner(vocabulary=args.vocabulary)
    lives = []

    # Held-out worlds are collected FIRST so a held-out set already exists when the
    # first refutation proposes a candidate. Independence is about which worlds a
    # transition came from, not about collection order: these never enter induction.
    for seed in val_seeds:
        log_path, log, result = run_world(seed, learner, log_dir, "validation", args.horizon)
        lives.append({
            "seed": seed, "role": "validation", "steps": result.steps,
            "survived": bool(result.survived), "log": str(log_path),
        })

    for seed in fit_seeds:
        before = len(learner.evidence)
        log_path, log, result = run_world(seed, learner, log_dir, "fit", args.horizon)
        entries = learner.revise()
        lives.append({
            "seed": seed, "role": "fit", "steps": result.steps,
            "survived": bool(result.survived), "log": str(log_path),
            "new_evidence": len(learner.evidence) - before,
            "revisions": len(entries),
        })

    fit_transitions = list(learner.evidence._store.values())

    validation = learner.validation
    real_score = score_chain(learner.chain, validation)

    control = ChainLearner(vocabulary=args.vocabulary)
    for transition in shuffled_transitions(fit_transitions, args.control_seed):
        control.observe_fit(transition)
    control.validation = list(validation)
    control.revise()
    control_score = score_chain(control.chain, validation)

    # C1: every anchor resolves, every log verifies, every episode replays.
    anchor_total, anchor_bad, replay_bad, verify_bad = 0, [], [], []
    for life in lives:
        path = Path(life["log"])
        log = JsonlEventLog(path)
        if not log.verify():
            verify_bad.append(life["seed"])
        report = replay(path)
        if not report["replayed"]:
            replay_bad.append({"seed": life["seed"], "mismatches": report["mismatches"][:3]})
        by_step = {r["step"]: r for r in log.read()}
        life["anchors_checked"] = 0
        for claim in learner.chain.claims.values():
            for a in claim.support + claim.refutations:
                if Path(a.log).name != path.name:
                    continue
                anchor_total += 1
                life["anchors_checked"] += 1
                record = by_step.get(a.step)
                if record is None or record["record_hash"] != a.record_hash:
                    anchor_bad.append({"claim": claim.id, "anchor": a.short()})

    journal = learner.journal
    accepts = sum(1 for e in journal if e["kind"] == "accept")
    rollbacks = sum(1 for e in journal if e["kind"] == "rollback")

    payload = {
        "device": "causal_chain_v0.3",
        "vocabulary": args.vocabulary,
        "vocabulary_size": len(learner.vocabulary),
        "band": [band, band + args.fit_worlds + args.val_worlds - 1],
        "world": "make_world (phase-0 frozen world, not an axisA family)",
        "horizon": args.horizon,
        "fit_worlds": args.fit_worlds,
        "val_worlds": args.val_worlds,
        "elapsed_s": round(time.time() - started, 2),
        "lives": lives,
        "chain": learner.chain.to_dict(),
        "chain_text": learner.chain.explain(),
        "journal": journal,
        "refutations": [r.show() for r in learner.refutations],
        "counts": {
            "claims_active": len(learner.chain.active()),
            "claims_total": len(learner.chain.claims),
            "fit_transitions": len(fit_transitions),
            "validation_transitions": len(validation),
            "refutations": len(learner.refutations),
            "accepts": accepts,
            "rollbacks": rollbacks,
            "seal_carves": len(learner.sealed),
            "exceptions_in_final_chain": sum(
                len(c.exceptions) for c in learner.chain.claims.values()
            ),
        },
        "C1": {
            "anchors_checked": anchor_total, "anchors_bad": anchor_bad,
            "logs_failed_verify": verify_bad, "episodes_failed_replay": replay_bad,
            "pass": not anchor_bad and not verify_bad and not replay_bad and anchor_total > 0,
        },
        "C2": {
            "journal_fields": sorted({k for e in journal for k in e}),
            "refutations_with_anchor": sum(1 for r in learner.refutations if r.anchor),
            "pass": bool(journal) and all(r.anchor is not None for r in learner.refutations),
        },
        "C3": leave_one_out(learner.chain, validation),
        "C4": {"accepts": accepts, "rollbacks": rollbacks,
               "pass": accepts > 0 and rollbacks > 0},
        "C5": {
            "real": real_score.to_dict(), "shuffled_control": control_score.to_dict(),
            "control_claims": len(control.chain.active()),
            "pass": real_score.rank < control_score.rank,
        },
    }
    edges = forage_edges(learner.chain, learner.evidence)
    conflicts = learner.chain.contradictions()
    payload["forage_edges"] = edges
    payload["contradictions"] = conflicts

    # docs/930: the main judgment is NEW errors, not the wrong total. The wrong total
    # also counts errors the chain already owned before the edge was deleted.
    c3 = payload["C3"]
    c3["pass"] = c3["claims_tested"] > 0 and c3["new_errors"] == 0

    leak_classes = ("entailment_parent", "sibling_overlap", "same_region")
    new_by_class = {
        rel: c3["cross"].get(f"new_error|{rel}", 0) for rel in leak_classes
    }
    live_keys = [c.key for c in learner.chain.active()]
    duplicate_regions = len(live_keys) - len(set(live_keys))
    payload["D1_new"] = {
        "new_errors": c3["new_errors"],
        "baseline_new": args.baseline_new,
        "abstained_without_the_edge": c3["abstained_without_the_edge"],
        "pass": c3["new_errors"] == 0 and c3["claims_tested"] > 0,
    }
    payload["D1_strict"] = {
        "wrong_without_the_edge": c3["wrong_without_the_edge"],
        "inherited_errors": c3["inherited_errors"],
        "baseline_wrong": args.baseline_wrong,
        "note": "继承错在保留 subsumption 的前提下不可消除，故本项只报告不作主判",
        "pass": c3["new_errors"] == 0,
    }
    payload["D2"] = {
        "correct": real_score.correct, "coverage": real_score.coverage,
        "baseline_correct": args.baseline_correct,
        "delta": real_score.correct - args.baseline_correct,
        "pass": real_score.correct >= args.baseline_correct,
    }
    payload["D3"] = {
        "new_errors_by_leak_class": new_by_class,
        "cross": c3["cross"],
        "pass": all(v == 0 for v in new_by_class.values()),
    }
    payload["D4"] = {
        "uncarved_conflicts": len(conflicts),
        "duplicate_live_regions": duplicate_regions,
        "pass": not conflicts and duplicate_regions == 0,
    }
    payload["D5"] = {
        "C1": payload["C1"]["pass"], "C2": payload["C2"]["pass"],
        "C4": payload["C4"]["pass"], "C5": payload["C5"]["pass"],
        "pass": all(payload[k]["pass"] for k in ("C1", "C2", "C4", "C5")),
    }
    payload["D6"] = offline_rejudge(payload, lives)
    payload["verdict"] = (
        "inheritance_sound"
        if all(payload[k]["pass"] for k in ("D1_new", "D2", "D3", "D4", "D5", "D6"))
        else "refuted"
    )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"band {band}  vocab {args.vocabulary}  fit {args.fit_worlds}  "
          f"val {args.val_worlds}  {payload['elapsed_s']}s")
    print("counts:", json.dumps(payload["counts"], ensure_ascii=False))
    for key in ("C1", "C2", "C3", "C4", "C5",
                "D1_new", "D1_strict", "D2", "D3", "D4", "D5", "D6"):
        print(f"{key} pass={payload[key]['pass']}")
    print("C3:", {k: v for k, v in c3.items()
                  if k not in ("per_claim", "wrong_cases", "pass")})
    print("D2:", payload["D2"])
    print("D3:", json.dumps(payload["D3"], ensure_ascii=False))
    print("D6 mismatches:", payload["D6"]["mismatches"])
    print("verdict:", payload["verdict"])
    print("C5 real:", real_score.to_dict(), " control:", control_score.to_dict())
    print("verdict:", payload["verdict"])
    print("out:", out)


if __name__ == "__main__":
    main()