"""Why does v0.3 answer 0 leave-one-out fallbacks where v0.2.1 answered 179 / 158?

For every query that an edge X wins, delete X and ask each surviving edge of the same
action: does its `when` hold, and if not, is it silenced by a carve-out? The split of
those two outcomes says whether D1-new = 0 came from carving (the route working as
designed) or from the region simply having no other claimant (nothing left to inherit).

Read-only on results/ and logs/. Writes one probe artifact.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from viability_agi.chain import predicates  # noqa: E402
from viability_agi.chain.types import ActionType, Claim, Effect  # noqa: E402
from viability_agi.chain.chain import CausalChain  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from _chain_loo_recompute import observation_of  # noqa: E402


def build(data: dict) -> tuple[CausalChain, str | None]:
    """Insert directly instead of via `add()`: a v0.2.1 chain can hold two live edges
    with the same region, which the v0.3 constructor refuses — that refusal is reported
    as a datum, not worked around silently."""
    claims = []
    for b in data["chain"]["claims"]:
        t = b["then"]
        claims.append(Claim(
            id=b["id"], when=tuple(b["when"]), do=ActionType(b["do"]),
            then=Effect(t["energy_lo"], t["energy_hi"], t["integrity_lo"], t["integrity_hi"]),
            support=list(b.get("support", [])), refutations=list(b.get("refutations", [])),
            origin=b.get("origin", "x"), retired_by=b.get("retired_by"),
            exceptions=tuple(tuple(r) for r in b.get("exceptions", ())),
        ))
    try:
        return CausalChain(claims), None
    except ValueError as exc:
        chain = CausalChain.__new__(CausalChain)
        chain.claims = {c.id: c for c in claims}
        return chain, str(exc)


def main():
    out_block: dict[str, dict] = {}
    for name in ("chain_certify_2190000_v030_full_20261112.json",
                 "chain_certify_2190000_v021_20261112.json",
                 "chain_certify_2191000_v030_full_20261112.json",
                 "chain_certify_2191000_v021_20261112.json"):
        path = ROOT / "results" / name
        data = json.loads(path.read_text(encoding="utf-8"))
        chain, refusal = build(data)
        live = {c.id: c for c in chain.active()}

        validation = []
        for life in data["lives"]:
            if life["role"] != "validation":
                continue
            log = ROOT / life["log"]
            records = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines()]
            for prev, rec in zip(records, records[1:]):
                if rec["event_type"] != "step":
                    continue
                validation.append((observation_of(prev["payload"]["observation"]),
                                   ActionType(rec["payload"]["action"]["kind"])))

        removable = [c for c in chain.active() if len(c.support) >= 3]
        reasons: Counter[str] = Counter()
        examples: dict[str, dict] = {}
        for x in sorted(removable, key=lambda c: c.id):
            others = [c for c in live.values() if c.id != x.id and c.do is x.do]
            for obs, kind in validation:
                win = chain.predict(obs, kind)
                if win is None or win.claim_id != x.id:
                    continue
                matching = [c for c in others if all(predicates.holds(p, obs) for p in c.when)]
                if not matching:
                    key = "no_other_claimant"
                else:
                    silenced = [c for c in matching
                                if any(all(predicates.holds(p, obs) for p in r) for r in c.exceptions)]
                    key = "all_claimants_carved" if len(silenced) == len(matching) else "unsilenced_claimant_exists"
                reasons[key] += 1
                if key not in examples:
                    examples[key] = {"removed": x.id, "removed_when": list(x.when),
                                     "claimants": [[c.id, list(c.when), len(c.exceptions)] for c in matching]}
        print(f"=== {name}  [{data.get('device')}]  verdict={data.get('verdict')}")
        total = sum(reasons.values())
        for key in ("no_other_claimant", "all_claimants_carved", "unsilenced_claimant_exists"):
            n = reasons[key]
            print(f"   {key:28s} {n:5d}  ({0.0 if not total else 100.0*n/total:.1f}%)")
        for key, ex in examples.items():
            print(f"     eg {key}: 删 {ex['removed']} {ex['removed_when']} -> 候补 {ex['claimants'][:3]}")
        out_block[f"{name}"] = {"device": data.get("device"), "reasons": dict(reasons),
                                "constructor_refusal": refusal,
                                "total_queries": sum(reasons.values()), "examples": examples}
    dest = ROOT / "results" / "chain_v030_silence_reason_same_judge_20261112.json"
    dest.write_text(json.dumps(out_block, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest.name)


if __name__ == "__main__":
    main()
