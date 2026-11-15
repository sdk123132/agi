"""Is the shipped v0.3 chain a partition? If no two live edges of one action overlap
without being carved out of each other, leave-one-out cannot redirect a query at all,
and D1-new = 0 is a property of the data structure rather than of the evidence.

Read-only on results/. Writes one probe artifact.
"""
from __future__ import annotations

import glob
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from viability_agi.chain import predicates  # noqa: E402
from viability_agi.chain.chain import CausalChain  # noqa: E402
from viability_agi.chain.types import Claim, Effect  # noqa: E402

SILENT = "answered_without_the_edge"


def chain_from(data: dict) -> CausalChain:
    claims = []
    for b in data["chain"]["claims"]:
        t = b["then"]
        claims.append(Claim(
            id=b["id"], when=tuple(b["when"]), do=__import__(
                "viability_agi.environment", fromlist=["ActionType"]).ActionType(b["do"]),
            then=Effect(t["energy_lo"], t["energy_hi"], t["integrity_lo"], t["integrity_hi"]),
            support=list(b.get("support", [])), refutations=list(b.get("refutations", [])),
            origin=b.get("origin", "x"), retired_by=b.get("retired_by"),
            exceptions=tuple(tuple(r) for r in b.get("exceptions", ())),
        ))
    return CausalChain(claims)


def report(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    chain = chain_from(data)
    live = sorted(chain.active(), key=lambda c: c.id)

    pairs = []
    for a in live:
        for b in live:
            if a.id >= b.id or a.do is not b.do:
                continue
            if not predicates.consistent(tuple(a.when) + tuple(b.when)):
                continue
            pairs.append({
                "a": a.id, "b": b.id,
                "a_when": list(a.when), "b_when": list(b.when),
                "a_carved_at_b": any(predicates.region_contains(b.when, r) for r in a.exceptions),
                "b_carved_at_a": any(predicates.region_contains(a.when, r) for r in b.exceptions),
                "b_covers_a_interval": b.then.contains(a.then),
                "a_covers_b_interval": a.then.contains(b.then),
            })
    both_ways = [p for p in pairs if p["a_carved_at_b"] and p["b_carved_at_a"]]
    one_way = [p for p in pairs if p["a_carved_at_b"] != p["b_carved_at_a"]]
    open_pair = [p for p in pairs if not p["a_carved_at_b"] and not p["b_carved_at_a"]]

    # every region the carved-away side went silent on: is anyone left to answer it?
    orphaned = []
    for p in pairs:
        for region_owner, other, key in ((p["a"], p["b"], "a_carved_at_b"),
                                         (p["b"], p["a"], "b_carved_at_a")):
            if not p[key]:
                continue
            pass
    return {
        "artifact": os.path.basename(str(path)),
        "device": data.get("device"),
        "verdict": data.get("verdict"),
        "active_edges": len(live),
        "exceptions_stored": sum(len(c.exceptions) for c in live),
        "overlapping_live_pairs": len(pairs),
        "carved_both_ways": len(both_ways),
        "carved_one_way": len(one_way),
        "uncarved_open_overlap": len(open_pair),
        "printed_loo_answered_without_the_edge": data.get("C3", {}).get(SILENT),
        "printed_D1_new": data.get("D1_new"),
    }


def main():
    out = {}
    for name in sorted(os.path.basename(p) for p in glob.glob(str(ROOT / "results" / "chain_certify_*v030*.json"))):
        r = report(ROOT / "results" / name)
        out[name] = r
        print(f"=== {name}")
        print(f"  活边 {r['active_edges']}  挖空总数 {r['exceptions_stored']}")
        print(f"  同动作区域重叠的活边对 {r['overlapping_live_pairs']}："
              f"双向挖 {r['carved_both_ways']} 单向 {r['carved_one_way']} "
              f"未挖 {r['uncarved_open_overlap']}")
        print(f"  落盘 删边后仍答 {r['printed_loo_answered_without_the_edge']}  "
              f"D1_new {json.dumps(r['printed_D1_new'], ensure_ascii=False)}")
        if r["uncarved_open_overlap"]:
            for p in [x for x in [] ]:
                pass
    dest = ROOT / "results" / "chain_v030_partition_check_20261112.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest)


if __name__ == "__main__":
    main()
