"""Feasibility probe for docs/930, run on docs/929 artifacts only. No new worlds.

Two questions that must be answered BEFORE a criterion is written:

  Q1  Of the leave-one-out wrong answers, how many are NEW errors (the chain was right
      before the edge was deleted) versus INHERITED errors (the chain was already wrong
      there, and the fallback repeats the same wrong interval)? Only the first kind is
      an inheritance defect. "wrong == 0" therefore also demands zero base errors.

  Q2  For each wrong fallback, what is the semantic relation between the deleted edge
      and the fallback -- containment that strict set-subset cannot see (929 §4 (1)),
      or sibling overlap (929 §4 (2))?

Transitions are reconstructed offline from the hash-chained logs: the reset record holds
the first pre-state and every step record holds its post-state, so pre = the previous
record's observation. Reconstruction is checked against the artifact's own counts and
against every stored wrong_case anchor.

Usage:
  .venv/Scripts/python.exe scripts/_chain_loo_decompose.py --out results/x.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import CausalChain, score_chain  # noqa: E402
from viability_agi.chain.types import Anchor, Claim, Effect, Transition  # noqa: E402
from viability_agi.environment import (  # noqa: E402
    Action, ActionType, Observation, ObservedEntity,
)

ARTIFACTS = {
    "main_2190000": ROOT / "results/chain_certify_2190000_v021_20261112.json",
    "conf_2191000": ROOT / "results/chain_certify_2191000_v021_20261112.json",
}

# The nested-bin entailments that 930 proposes to write into the vocabulary. Declared
# here first so the probe measures the size of the gap they would close.
DIRECT_ENTAILS = {
    "粮在1内": ("粮在2内",),
    "粮在2内": ("粮在4内",),
    "粮在4内": ("有粮可见",),
    "粮远于2": ("粮远于1",),
    "粮远于1": ("有粮可见",),
    "粮余低于10": ("粮余低于20",),
    "粮余低于20": ("有粮可见",),
    "粮余不低于10": ("有粮可见",),
    "粮余不低于20": ("粮余不低于10",),
    "油低于40": ("油低于70",),
    "油低于70": ("油低于80",),
    "油不低于80": ("油不低于70",),
    "油不低于70": ("油不低于40",),
    "险在1内": ("险在2内",),
    "险在2内": ("有险可见",),
}


def closure(names):
    seen = set(names)
    stack = list(names)
    while stack:
        for nxt in DIRECT_ENTAILS.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def region_contains(inner, outer):
    """inner's region is a subset of outer's region."""
    return set(outer) <= closure(inner)


def obs_from_dict(d):
    def entities(rows):
        return tuple(
            ObservedEntity(r["entity_id"], r["kind"], r["x"], r["y"], r.get("remaining_energy"))
            for r in rows
        )

    return Observation(
        position=tuple(d["position"]), energy=d["energy"], integrity=d["integrity"],
        step=d["step"], alive=d["alive"],
        visible_resources=entities(d["visible_resources"]),
        visible_hazards=entities(d["visible_hazards"]),
    )


def transitions_from_log(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    out = []
    previous = None
    for row in rows:
        if row["event_type"] == "reset":
            previous = obs_from_dict(row["payload"]["observation"])
            continue
        if row["event_type"] != "step":
            continue
        payload = row["payload"]
        current = obs_from_dict(payload["observation"])
        a = payload["action"]
        out.append(Transition(
            pre=previous, action=Action(ActionType(a["kind"]), a["dx"], a["dy"]),
            post=current, info=dict(payload["info"]),
            anchor=Anchor(str(path), int(row["step"]), str(row["record_hash"])),
        ))
        previous = current
    return out


def chain_from_dict(d):
    chain = CausalChain()
    for c in d["claims"]:
        chain.claims[c["id"]] = Claim(
            id=c["id"], when=tuple(c["when"]), do=ActionType(c["do"]),
            then=Effect(**c["then"]),
            support=[Anchor(**a) for a in c["support"]],
            refutations=[Anchor(**a) for a in c["refutations"]],
            origin=c["origin"], retired_by=c["retired_by"],
            exceptions=tuple(tuple(r) for r in c.get("exceptions", ())),
        )
    return chain


def relation(removed, fallback):
    if removed.do is not fallback.do:
        return "different_action"
    a, b = removed.when, fallback.when
    a_in_b, b_in_a = region_contains(a, b), region_contains(b, a)
    if a_in_b and not b_in_a:
        return "entailment_parent"
    if b_in_a and not a_in_b:
        return "fallback_more_specific"
    if a_in_b and b_in_a:
        return "same_region"
    return "sibling_overlap"


def decompose(chain, validation, min_support=3):
    base = score_chain(chain, validation)
    removable = [c for c in chain.active() if len(c.support) >= min_support]
    rows = []
    for claim in sorted(removable, key=lambda c: c.id):
        reduced = chain.copy()
        del reduced.claims[claim.id]
        for t in validation:
            full = chain.predict(t.pre, t.action.kind)
            if full is None or full.claim_id != claim.id:
                continue
            fallback = reduced.predict(t.pre, t.action.kind)
            if fallback is None:
                continue
            if fallback.effect.holds(t.d_energy, t.d_integrity):
                continue
            full_right = full.effect.holds(t.d_energy, t.d_integrity)
            rows.append({
                "removed": claim.id,
                "removed_when": list(claim.when),
                "fell_back_to": fallback.claim_id,
                "fallback_when": list(chain.claims[fallback.claim_id].when),
                "relation": relation(claim, chain.claims[fallback.claim_id]),
                "kind": "inherited_error" if not full_right else "new_error",
                "fallback_contains_removed_interval": fallback.effect.contains(claim.then),
                "observed_energy": t.d_energy,
                "anchor": t.anchor.short() if t.anchor else None,
            })
    return base, rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    report = {}
    for name, path in ARTIFACTS.items():
        d = json.loads(path.read_text(encoding="utf-8"))
        chain = chain_from_dict(d["chain"])
        validation = []
        for life in d["lives"]:
            if life["role"] == "validation":
                validation.extend(transitions_from_log(Path(life["log"])))
        base, rows = decompose(chain, validation)

        by_kind, by_relation, cross = {}, {}, {}
        for r in rows:
            by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1
            by_relation[r["relation"]] = by_relation.get(r["relation"], 0) + 1
            key = f'{r["kind"]}|{r["relation"]}'
            cross[key] = cross.get(key, 0) + 1

        # reconstruction checks
        stored = d["C3"]["wrong_cases"]
        index = {(r["removed"], r["anchor"]): r for r in rows}
        matched, mismatched = 0, []
        for case in stored:
            got = index.get((case["removed"], case["anchor"]))
            if got is None:
                mismatched.append({"case": case, "why": "not reproduced"})
            elif abs(got["observed_energy"] - case["observed_energy"]) > 1e-9:
                mismatched.append({"case": case, "why": "delta differs"})
            else:
                matched += 1

        report[name] = {
            "artifact": str(path.relative_to(ROOT)),
            "validation_transitions_reconstructed": len(validation),
            "validation_transitions_in_artifact": d["counts"]["validation_transitions"],
            "score_recomputed": base.to_dict(),
            "score_in_artifact": d["C5"]["real"],
            "wrong_total_recomputed": len(rows),
            "wrong_total_in_artifact": d["C3"]["wrong_without_the_edge"],
            "stored_wrong_cases_matched": matched,
            "stored_wrong_cases_mismatched": mismatched,
            "by_kind": by_kind,
            "by_relation": by_relation,
            "cross": cross,
            "cases": rows,
        }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    for name, r in report.items():
        print(f"== {name}")
        print("  validation:", r["validation_transitions_reconstructed"],
              "vs artifact", r["validation_transitions_in_artifact"])
        print("  score:", r["score_recomputed"], "vs artifact", r["score_in_artifact"])
        print("  wrong:", r["wrong_total_recomputed"], "vs artifact", r["wrong_total_in_artifact"])
        print("  stored cases matched:", r["stored_wrong_cases_matched"],
              "mismatched:", len(r["stored_wrong_cases_mismatched"]))
        print("  by_kind:", json.dumps(r["by_kind"], ensure_ascii=False))
        print("  by_relation:", json.dumps(r["by_relation"], ensure_ascii=False))
        print("  cross:", json.dumps(r["cross"], ensure_ascii=False))
    print("out:", out)


if __name__ == "__main__":
    main()