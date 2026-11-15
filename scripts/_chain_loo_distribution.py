"""Full leave-one-out fallback distribution, and what the LOO floor does not test.

docs/929 §4 explains the residual D1 gap from `C3.wrong_cases`, which the runner caps at
20 entries (`len(wrong_cases) < 20`) out of 135 / 64 actual wrong answers. A cap that
early orders by claim id is a sample, not a distribution, so this script recomputes the
whole thing with its own loop and classifies every pair by WHY the fallback was allowed:

  parent_uncarved  -- the fallback edge's condition set is a strict name-subset, so
                      `subsumes` sees the relation and the carve-out should have fired
                      (this is what D4 is supposed to make impossible);
  nested_bin       -- the two edges differ only in predicates over the SAME variable
                      (粮余低于10 vs 粮余低于20), which is semantically an ordering but
                      invisible to name-subset; 929 §4 cause (1);
  sibling_overlap  -- neither is nested in the other on any shared variable; 929 §4
                      cause (2).

It also measures the two things the printed D1 denominator silently omits:

  * transitions answered by an edge whose support is under `min_support=3`, which are
    never leave-one-out tested at all -- so D1 == 0 would not see them;
  * for each classified pair, the SEMANTIC containment of the removed edge's region in
    the fallback's region, counted from the validation steps rather than from names.

Read-only on results/ and logs/. Writes one probe artifact.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from _chain_loo_recompute import chain_from, steps_from  # noqa: E402
from viability_agi.chain import CausalChain, predicates  # noqa: E402
from viability_agi.environment import ActionType  # noqa: E402

MIN_SUPPORT = 3  # scripts/chain_certify.py:84 leave_one_out(min_support=3)

# which observable variable a predicate talks about, and in which direction
VARIABLE: dict[str, str] = {
    "有粮可见": "粮可见", "无粮可见": "粮可见",
    "有险可见": "险可见", "无险可见": "险可见",
    "粮在1内": "粮距", "粮在2内": "粮距", "粮在4内": "粮距",
    "粮远于1": "粮距", "粮远于2": "粮距",
    "险在1内": "险距", "险在2内": "险距",
    "油低于40": "油", "油低于70": "油", "油低于80": "油",
    "油不低于40": "油", "油不低于70": "油", "油不低于80": "油",
    "粮余低于10": "粮余", "粮余低于20": "粮余",
    "粮余不低于10": "粮余", "粮余不低于20": "粮余",
    "完整性低于30": "完整性",
}


def classify(removed_when: tuple[str, ...], fallback_when: tuple[str, ...]) -> str:
    removed, fallback = set(removed_when), set(fallback_when)
    if fallback < removed:
        return "parent_uncarved"
    only_removed = removed - fallback
    only_fallback = fallback - removed
    if not only_fallback:
        # identical condition sets: two accepted splits of the same region
        return "duplicate_signature"
    shared_variable = {VARIABLE.get(p, p) for p in only_removed} & \
        {VARIABLE.get(p, p) for p in only_fallback}
    return "nested_bin" if shared_variable else "sibling_overlap"


def main():
    report = {"criterion_note": {
        "min_support": MIN_SUPPORT,
        "wrong_cases_cap_in_runner": 20,
        "subsumes_rule": "set(self.when) < set(other.when)  (types.py:165)",
    }, "bands": {}}

    for path in sorted((ROOT / "results").glob("chain_certify_*_v021_20261112.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        chain, refused = chain_from(payload, tolerant=True)
        validation = []
        for life in payload["lives"]:
            if life["role"] == "validation":
                validation.extend(step for _, step in steps_from(Path(life["log"])))

        # which edge each validation transition is attributed to, and whether it is thin
        attribution: Counter[str] = Counter()
        thin_transitions = 0
        active = {c.id: c for c in chain.active()}
        for transition in validation:
            full = chain.predict(transition.pre, transition.action.kind)
            if full is None:
                attribution["abstain"] += 1
                continue
            attribution[full.claim_id] += 1
            if len(active[full.claim_id].support) < MIN_SUPPORT:
                thin_transitions += 1

        pairs: dict[str, dict] = {}
        total_wrong = 0
        for claim in sorted((c for c in chain.active()
                             if len(c.support) >= MIN_SUPPORT), key=lambda c: c.id):
            reduced = CausalChain()
            for other in chain.claims.values():
                if other.id != claim.id:
                    reduced.claims[other.id] = other
            for transition in validation:
                full = chain.predict(transition.pre, transition.action.kind)
                if full is None or full.claim_id != claim.id:
                    continue
                fallback = reduced.predict(transition.pre, transition.action.kind)
                if fallback is None:
                    continue
                if fallback.effect.holds(transition.d_energy, transition.d_integrity):
                    continue
                total_wrong += 1
                fb_claim = active[fallback.claim_id]
                key = f"{claim.id}->{fallback.claim_id}"
                row = pairs.setdefault(key, {
                    "removed": claim.id, "removed_when": list(claim.when),
                    "fallback": fallback.claim_id, "fallback_when": list(fb_claim.when),
                    "removed_effect": claim.then.show(),
                    "fallback_effect": fb_claim.then.show(),
                    "count": 0, "category": classify(claim.when, fb_claim.when),
                })
                row["count"] += 1

        # semantic containment, counted from the validation steps rather than from names
        for key, row in pairs.items():
            removed = active[row["removed"]]
            in_removed = in_both = 0
            for transition in validation:
                if not all(predicates.holds(p, transition.pre) for p in removed.when):
                    continue
                if chain.predict(transition.pre, transition.action.kind) is None:
                    continue
                in_removed += 1
                if all(predicates.holds(p, transition.pre) for p in row["fallback_when"]):
                    in_both += 1
            row["region_steps"] = in_removed
            row["also_in_fallback_region"] = in_both
            row["semantic_containment"] = round(in_both / in_removed, 4) if in_removed else None
            row["name_subset_visible_to_subsumes"] = set(row["fallback_when"]) < set(row["removed_when"])

        printed = payload["C3"]
        # two accepted `split(P->C)` candidates can propose the SAME region; `_rebase`
        # adds a child without checking that an edge with that (do, when) already exists,
        # so both survive and are refined independently -- that is what makes the
        # "other" fallback class, and `subsumes` (strict subset) cannot relate equals.
        signatures: dict[tuple, list[str]] = {}
        for c in chain.active():
            signatures.setdefault((c.do.value, tuple(c.when)), []).append(c.id)
        duplicated = []
        for (action, when), ids in sorted(signatures.items()):
            if len(ids) < 2:
                continue
            duplicated.append({
                "do": action, "when": list(when), "ids": sorted(ids),
                "intervals": {i: active[i].then.show() for i in sorted(ids)},
                "supports": {i: len(active[i].support) for i in sorted(ids)},
                "proposed_twice_in_journal": [
                    e["candidate"] for e in payload["journal"]
                    if e["kind"] == "accept"
                    and any(re.search(rf"split\(C\d+→{i}\)", e["candidate"]) for i in ids)
                ],
            })
        block = {
            "device": payload["device"],
            "chain_reconstructible_by_device_constructor": refused is None,
            "constructor_refusal": refused,
            "validation_transitions": len(validation),
            "D1_printed_wrong": payload["D1"]["wrong_without_the_edge"],
            "recomputed_wrong_total": total_wrong,
            "wrong_cases_shown_in_artifact": len(printed.get("wrong_cases", [])),
            "pairs": sorted(pairs.values(), key=lambda r: -r["count"]),
            "category_totals": dict(Counter(r["category"] for r in pairs.values()
                                            for _ in range(r["count"]))),
            "active_edges_with_a_duplicate_signature": duplicated,
            "edges_below_min_support": sorted(
                ({"id": c.id, "support": len(c.support), "when": list(c.when)}
                 for c in chain.active() if len(c.support) < MIN_SUPPORT),
                key=lambda r: r["id"]),
            "transitions_answered_by_thin_edges_untested_by_loo": thin_transitions,
            "loo_queries_printed": printed["queries"],
            "coverage_gap": len(validation) - printed["queries"],
        }
        report["bands"][path.name] = block
        print(f"=== {path.name}")
        print(f"  重算错答总数 {total_wrong}（落盘 D1 {block['D1_printed_wrong']}，"
              f"产物里只存了 {block['wrong_cases_shown_in_artifact']} 例）")
        print(f"  类别合计（按例数）: {block['category_totals']}")
        for row in block["pairs"][:8]:
            print(f"    {row['removed']}->{row['fallback']:<5} {row['count']:>3} 例 "
                  f"[{row['category']}] 语义包含 {row['semantic_containment']} "
                  f"名子集 {row['name_subset_visible_to_subsumes']}")
        print(f"  支持数 <{MIN_SUPPORT} 的活边 {len(block['edges_below_min_support'])} 条，"
              f"它们吃掉 {thin_transitions} 条验证转移，LOO 完全不测")
        for dup in duplicated:
            print(f"  同签名重复边 do={dup['do']} when={dup['when']} -> "
                  f"{dup['ids']} 区间 {dup['intervals']} 支持 {dup['supports']}")

    dest = ROOT / "results" / "chain_loo_full_distribution_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest)


if __name__ == "__main__":
    main()
