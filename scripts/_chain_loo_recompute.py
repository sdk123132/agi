"""Independent recompute and self-consistency gate for the causal-chain certify artifacts.

Two things could quietly make a verdict meaningless, and neither is visible from inside
the runner:

* the *data plumbing* -- which transitions count as a query, and whether the held-out
  logs reconstruct the same pre/post states the runner saw;
* the *judge* -- `predict` semantics moved between v0.1 and v0.2 (carve-outs, exceptions).
  If the yardstick moved, the printed baseline is not a baseline.

This script rebuilds the transitions from the JSONL logs itself, re-derives the
leave-one-out accounting with its own loop, re-implements the specificity rule by hand,
and compares all three against the artifact.

It also checks three invariants that hold iff the learner's accept rule is sound:

    I1  every accepted `split(P->C)` leaves C in the final chain;
    I2  every carve-out region on a claim has a surviving child edge covering it;
    I3  every accepted `widen(X)` still contains the delta of the event that triggered it;
    I4  no accepted `widen(X)` is narrower than an accepted widen on the same X before it.

I1 and I3 are what caught `results/chain_certify_2192000_20261112.json`: that run was
produced before `revise()` was changed to rebase onto the current chain, so accepting a
candidate restored an older snapshot and silently deleted 4 already-accepted children.
Under the current code the invariant cannot fail, so a violation means the artifact and
the code disagree and the band must be re-run.

I4 still fails under the current code: `_rebase` assigns `candidate.new_effect` instead of
uniting it with the interval already in the chain, so a second accepted widening of the
same edge can un-cover the counterexample the first one accounted for -- and since
`Score.rank` breaks ties on width, the narrower candidate is the one that wins.

Read-only on results/ and logs/. Writes one probe artifact.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import CausalChain, predicates  # noqa: E402
from viability_agi.chain.types import Action, Claim, Effect, Transition  # noqa: E402
from viability_agi.environment import ActionType, ObservedEntity, Observation  # noqa: E402

SPLIT_RE = re.compile(r"split\((C\d+)→(C\d+)\)")


def observation_of(payload: dict) -> Observation:
    return Observation(
        position=tuple(payload["position"]),
        energy=payload["energy"],
        integrity=payload["integrity"],
        step=payload["step"],
        alive=payload["alive"],
        visible_resources=tuple(
            ObservedEntity(e["entity_id"], e["kind"], e["x"], e["y"], e["remaining_energy"])
            for e in payload["visible_resources"]
        ),
        visible_hazards=tuple(
            ObservedEntity(e["entity_id"], e["kind"], e["x"], e["y"], None)
            for e in payload["visible_hazards"]
        ),
    )


def steps_from(log_path: Path) -> list[tuple]:
    """(step, Transition) per step event: a transition's pre is the previous record."""
    records = [
        json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()
    ]
    out = []
    for previous, record in zip(records, records[1:]):
        if record["event_type"] != "step":
            continue
        action = record["payload"]["action"]
        out.append((
            int(record["step"]),
            Transition(
                pre=observation_of(previous["payload"]["observation"]),
                action=Action(ActionType(action["kind"]), action["dx"], action["dy"]),
                post=observation_of(record["payload"]["observation"]),
                info={},
                anchor=None,
            ),
        ))
    return out


def chain_from(payload: dict, tolerant: bool = False) -> tuple[CausalChain, str | None]:
    """Rebuild the printed chain. `tolerant` inserts directly when the device's own
    constructor refuses the printed state, and returns the error it raised."""
    claims = []
    for block in payload["chain"]["claims"]:
        then = block["then"]
        claims.append(Claim(
            id=block["id"],
            when=tuple(block["when"]),
            do=ActionType(block["do"]),
            then=Effect(then["energy_lo"], then["energy_hi"],
                        then["integrity_lo"], then["integrity_hi"]),
            support=list(block.get("support", [])),
            refutations=list(block.get("refutations", [])),
            origin=block.get("origin", "reconstructed"),
            retired_by=block.get("retired_by"),
            exceptions=tuple(tuple(r) for r in block.get("exceptions", ())),
        ))
    try:
        return CausalChain(claims), None
    except ValueError as exc:
        if not tolerant:
            raise
        chain = CausalChain()
        for claim in claims:
            chain.claims[claim.id] = claim
        return chain, str(exc)


def own_predict(chain: CausalChain, obs: Observation, kind) -> Claim | None:
    """A second, hand-written specificity rule: match `when`, prefer more conditions."""
    best = None
    for claim in chain.claims.values():
        if claim.retired_by is not None or claim.do is not kind:
            continue
        if not all(predicates.holds(name, obs) for name in claim.when):
            continue
        if any(all(predicates.holds(name, obs) for name in region)
               for region in claim.exceptions):
            continue
        if best is None or len(claim.when) > len(best.when):
            best = claim
    return best


def invariants(payload: dict, by_log: dict) -> dict:
    """Checks the journal against the chain it was supposed to have produced."""
    claims = {c["id"]: c for c in payload["chain"]["claims"]}
    accepted = [e for e in payload["journal"] if e["kind"] == "accept"]

    lost_children = []
    for entry in accepted:
        match = SPLIT_RE.search(entry["candidate"])
        if match and match.group(2) not in claims:
            lost_children.append(entry["candidate"])

    orphans = []
    for claim in claims.values():
        for region in claim.get("exceptions", []):
            covered = any(
                other["id"] != claim["id"] and other["do"] == claim["do"]
                and set(claim["when"]) <= set(other["when"]) and set(region) <= set(other["when"])
                for other in claims.values()
            )
            if not covered:
                orphans.append({"claim": claim["id"], "region": list(region)})

    reverted_widens = []
    accepted_widen_sequence: dict[str, list] = {}
    for entry in accepted:
        match = re.search(r"widen\((C\d+)\)", entry["candidate"])
        if not match:
            continue
        proposed = re.search(r"能量\[([+-]?\d+\.\d+), ?([+-]?\d+\.\d+)\]"
                             r"|能量([+-]?\d+\.\d+)", entry["change"])
        interval = None
        if proposed:
            interval = [float(proposed.group(1) or proposed.group(3)),
                        float(proposed.group(2) or proposed.group(3))]
        accepted_widen_sequence.setdefault(match.group(1), []).append(interval)
        trigger = entry.get("trigger")
        if not match or not trigger:
            continue
        target = match.group(1)
        step = by_log.get(Path(trigger["log"]).name, {}).get(int(trigger["step"]))
        if step is None:
            continue
        claim = claims.get(target)
        if claim is None:
            continue
        then = claim["then"]
        d_energy = step.post.energy - step.pre.energy
        d_integrity = step.post.integrity - step.pre.integrity
        if not (then["energy_lo"] - 1e-9 <= d_energy <= then["energy_hi"] + 1e-9):
            reverted_widens.append({
                "claim": target, "trigger": f'{Path(trigger["log"]).name}@{trigger["step"]}',
                "observed_energy": round(d_energy, 2),
                "final_interval": [then["energy_lo"], then["energy_hi"]],
            })

    shrunk = []
    for target, sequence in accepted_widen_sequence.items():
        steps = [s for s in sequence if s]
        for k in range(1, len(steps)):
            if steps[k][0] > steps[k - 1][0] + 1e-9 or steps[k][1] < steps[k - 1][1] - 1e-9:
                shrunk.append({"claim": target, "accepted_in_order": sequence,
                               "shrink_at": k})

    return {
        "accepted_total": len(accepted),
        "I1_lost_children": lost_children,
        "I2_orphan_carveouts": orphans,
        "I3_reverted_widens": reverted_widens,
        "I4_shrunk_accepts": shrunk,
        "pass": not lost_children and not orphans and not reverted_widens and not shrunk,
    }


def verify(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    chain, refused = chain_from(payload, tolerant=True)

    by_log: dict[str, dict[int, Transition]] = {}
    validation: list[Transition] = []
    # every log is indexed, because a refutation trigger sits in a *fit* world while the
    # scored queries come only from the held-out ones
    for life in payload["lives"]:
        log = Path(life["log"])
        steps = steps_from(log)
        by_log[log.name] = dict(steps)
        if life["role"] == "validation":
            validation.extend(step for _, step in steps)

    coverage = errors = 0
    agree = disagree = 0
    examples = []
    for transition in validation:
        live = chain.predict(transition.pre, transition.action.kind)
        mine = own_predict(chain, transition.pre, transition.action.kind)
        live_id = live.claim_id if live else None
        mine_id = mine.id if mine else None
        if live_id == mine_id:
            agree += 1
        else:
            disagree += 1
            if len(examples) < 5:
                examples.append({"live": live_id, "mine": mine_id})
        if live is None:
            continue
        coverage += 1
        if not live.effect.holds(transition.d_energy, transition.d_integrity):
            errors += 1

    removable = [c for c in chain.active() if len(c.support) >= 3]
    queries = answered = correct = 0
    for claim in sorted(removable, key=lambda c: c.id):
        # direct insertion, not CausalChain(...): the printed state can itself hold two
        # live edges with the same key, which the constructor refuses, and leaving the
        # twin in place is exactly the fallback this loop has to observe
        reduced = CausalChain()
        for other in chain.claims.values():
            if other.id != claim.id:
                reduced.claims[other.id] = other
        for transition in validation:
            full = chain.predict(transition.pre, transition.action.kind)
            if full is None or full.claim_id != claim.id:
                continue
            queries += 1
            fallback = reduced.predict(transition.pre, transition.action.kind)
            if fallback is None:
                continue
            answered += 1
            if fallback.effect.holds(transition.d_energy, transition.d_integrity):
                correct += 1

    printed_c3 = payload["C3"]
    printed_c5 = payload["C5"]["real"]
    block = {
        "device": payload["device"],
        "chain_reconstructible_by_device_constructor": refused is None,
        "constructor_refusal": refused,
        "validation_logs": sum(1 for life in payload["lives"]
                               if life["role"] == "validation"),
        "indexed_logs": len(by_log),
        "validation_transitions_rebuilt": len(validation),
        "recomputed_full": {"coverage": coverage, "errors": errors,
                            "correct": coverage - errors},
        "printed_full_C5": printed_c5,
        "recomputed_loo": {"claims_tested": len(removable), "queries": queries,
                           "answered": answered, "correct": correct,
                           "wrong": answered - correct, "abstained": queries - answered},
        "printed_loo_C3": {k: printed_c3[k] for k in
                           ("claims_tested", "queries", "answered_without_the_edge",
                            "correct_without_the_edge")},
        "attribution": {"agree": agree, "disagree": disagree, "examples": examples},
        "invariants": invariants(payload, by_log),
    }
    block["match"] = {
        "full_correct": block["recomputed_full"]["correct"] == printed_c5["correct"],
        "full_coverage": block["recomputed_full"]["coverage"] == printed_c5["coverage"],
        "loo_queries": block["recomputed_loo"]["queries"] == printed_c3["queries"],
        "loo_answered": block["recomputed_loo"]["answered"]
                        == printed_c3["answered_without_the_edge"],
        "loo_correct": block["recomputed_loo"]["correct"]
                       == printed_c3["correct_without_the_edge"],
    }
    if "D1" in payload:
        block["printed_D1"] = {k: payload["D1"][k] for k in
                               ("wrong_without_the_edge", "abstained_without_the_edge")}
        block["match"]["d1_wrong"] = (payload["D1"]["wrong_without_the_edge"]
                                      == block["recomputed_loo"]["wrong"])
        block["printed_D2_correct"] = payload["D2"]["correct"]
        block["match"]["d2_correct"] = (payload["D2"]["correct"]
                                       == block["recomputed_full"]["correct"])
    block["all_numbers_match"] = all(block["match"].values())
    return block


def main():
    paths = [p for p in sorted((ROOT / "results").glob("chain_certify_*.json"))
             if "independent_check" not in p.name and "full_distribution" not in p.name]
    report = {"artifacts": {}}
    for path in paths:
        block = verify(path)
        report["artifacts"][path.name] = block
        m = block["match"]
        inv = block["invariants"]
        print(f"=== {path.name}  [{block['device']}]")
        if not block["chain_reconstructible_by_device_constructor"]:
            print(f"  产物链态被装置自己的构造函数拒绝（chain.py:84 add）："
                  f"{block['constructor_refusal']}")
        print(f"  重算全链 覆盖 {block['recomputed_full']['coverage']}"
              f" 错 {block['recomputed_full']['errors']}"
              f" 对 {block['recomputed_full']['correct']}"
              f"  | 落盘 对 {block['printed_full_C5']['correct']}"
              f"  | 数字全符 {block['all_numbers_match']}")
        print(f"  重算留一 问 {block['recomputed_loo']['queries']}"
              f" 仍答 {block['recomputed_loo']['answered']}"
              f" 对 {block['recomputed_loo']['correct']}"
              f" 错 {block['recomputed_loo']['wrong']}"
              f" 弃权 {block['recomputed_loo']['abstained']}")
        print(f"  归因一致 {block['attribution']['agree']}"
              f" / 不一致 {block['attribution']['disagree']}")
        print(f"  不变量 接受 {inv['accepted_total']} 条："
              f"I1 丢子边 {len(inv['I1_lost_children'])}"
              f"  I2 空挖空 {len(inv['I2_orphan_carveouts'])}"
              f"  I3 回退放宽 {len(inv['I3_reverted_widens'])}"
              f"  I4 接受序里变窄 {len(inv['I4_shrunk_accepts'])}"
              f"  -> {'合格' if inv['pass'] else '不合格'}")
        for bad in inv["I4_shrunk_accepts"][:4]:
            print(f"     I4 {bad['claim']} 第{bad['shrink_at']} 次接受比前一次窄："
                  f"{bad['accepted_in_order']}")
        for lost in inv["I1_lost_children"]:
            print(f"     I1 已接受但不在链中: {lost}")
        for bad in inv["I3_reverted_widens"][:4]:
            print(f"     I3 接受过的放宽被回退: {bad['claim']} 实测 "
                  f"{bad['observed_energy']:+.2f} 不在 {bad['final_interval']}")
        if not all(m.values()):
            print(f"     数字不符项: {[k for k, v in m.items() if not v]}")

    dest = ROOT / "results" / "chain_certify_independent_check_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest)


if __name__ == "__main__":
    main()
