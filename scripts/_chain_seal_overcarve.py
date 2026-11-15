"""Is the coverage seal() costs necessary, or does it carve answers that were right?

docs/930 §2.3 carves A's region out of B whenever `not B.then.contains(A.then)` and the two
regions overlap -- a judgement made from the *intervals alone*, never from what actually
happened on those steps. If B's interval in fact held on most of the region it gets carved,
seal is over-carving: it buys D1-new at the price of D2, and the price is avoidable.

For every carve-out seal() adds to docs/929's archived chains, this counts the validation
queries B used to win inside that region and how many of them B answered correctly.

Read-only on results/ and logs/. Writes one probe artifact.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from _chain_loo_recompute import steps_from  # noqa: E402
from _chain_seal_forecast import load  # noqa: E402
from viability_agi.chain import CausalChain, predicates  # noqa: E402


def main():
    report = {"rule_tested": "chain.py:121 `if b.then.contains(a.then) or a.subsumes(b): continue`",
              "bands": {}}
    for path in sorted(ROOT.glob("results/chain_certify_*_v021_20261112.json")):
        chain, validation, payload = load(path)
        # who won each query before seal, so a lost query can be attributed to a carve-out
        winners = []
        for transition in validation:
            full = chain.predict(transition.pre, transition.action.kind)
            winners.append(full.claim_id if full else None)

        added = [(b_id, region) for b_id, region in chain.seal()]

        rows = []
        for b_id, region in added:
            b = chain.claims[b_id]
            won = inside = right = 0
            for transition, winner in zip(validation, winners):
                if winner != b_id:
                    continue
                won += 1
                if not all(predicates.holds(p, transition.pre) for p in region):
                    continue
                inside += 1
                if b.then.holds(transition.d_energy, transition.d_integrity):
                    right += 1
            if inside:
                rows.append({"carved_from": b_id, "region": list(region),
                             "queries_this_edge_won": won,
                             "queries_inside_the_carved_region": inside,
                             "of_which_the_edge_was_right": right,
                             "edge_interval": b.then.show()})

        inside_total = sum(r["queries_inside_the_carved_region"] for r in rows)
        right_total = sum(r["of_which_the_edge_was_right"] for r in rows)
        block = {
            "carveouts_added": len(added),
            "queries_lost_to_carveouts": inside_total,
            "of_lost_queries_answered_correctly_by_the_carved_edge": right_total,
            "over_carve_share": round(right_total / max(1, inside_total), 4),
            "rows": sorted(rows, key=lambda r: -r["queries_inside_the_carved_region"]),
        }
        report["bands"][path.name] = block
        print(f"=== {path.name}")
        print(f"  seal 加了 {block['carveouts_added']} 处挖空，夺走 "
              f"{block['queries_lost_to_carveouts']} 个 query，其中被挖边本来答对的 "
              f"{block['of_lost_queries_answered_correctly_by_the_carved_edge']} 个"
              f"（超挖比例 {block['over_carve_share']:.1%}）")
        for row in block["rows"][:6]:
            print(f"    从 {row['carved_from']} 挖走 {row['region']} "
                  f"夺 {row['queries_inside_the_carved_region']} query"
                  f"，本来对 {row['of_which_the_edge_was_right']} 个 "
                  f"（该边区间 {row['edge_interval']}）")

    dest = ROOT / "results" / "chain_seal_overcarve_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest)


if __name__ == "__main__":
    main()
