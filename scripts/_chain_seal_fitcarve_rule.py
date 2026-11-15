"""Would carving on *observed* fit-world error keep the coverage seal() throws away?

docs/930 §2.3 decides a carve-out from the intervals alone: B loses A's region whenever
`not B.then.contains(A.then)`. Measured on docs/929's archived chains (results/
chain_seal_overcarve_20261112.json), that removes 194 / 39 queries of which 132 / 18 were
answered *correctly* by the edge being carved -- 68% / 46% over-carve.

The chain already contains what is needed to do better, and it is the Popperian thing to
ask: B's region should be carved from A only where B has actually been *refuted* there.
So for each candidate carve-out, count the fit-world transitions inside A's region whose
observed delta falls outside B's interval, and keep the carve-out only when that count is
positive. Validation transitions are never consulted, so nothing is tuned on the scored set.

Three chains are scored on the same validation transitions: the archived chain as-is, the
same chain under 930's interval-only seal, and the same chain under the fit-refuted seal.
The quantities that matter for docs/930's criteria are full-chain correct (D2) and the
leave-one-out new-error count (D1-new).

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
from _chain_seal_forecast import loo  # noqa: E402
from viability_agi.chain import CausalChain, predicates, score_chain  # noqa: E402


def load_both(path: Path):
    payload = json.loads(path.read_text(encoding="utf-8"))
    chain = CausalChain.from_dict(payload["chain"])
    validation, fit = [], []
    for life in payload["lives"]:
        target = validation if life["role"] == "validation" else fit
        target.extend(step for _, step in steps_from(Path(life["log"])))
    return chain, validation, fit, payload


def fit_refutations(edge, region: tuple[str, ...], fit: list) -> int:
    """How many fit-world steps inside `region` fall outside `edge`'s interval."""
    hits = 0
    for transition in fit:
        if transition.action.kind is not edge.do:
            continue
        if not all(predicates.holds(p, transition.pre) for p in region):
            continue
        if not edge.then.holds(transition.d_energy, transition.d_integrity):
            hits += 1
    return hits


def main():
    report = {"seal_rule_930": "chain.py:121 -- interval containment only, no event counted",
              "proposed_rule": "keep the carve-out iff the carved edge is refuted by >=1 "
                               "FIT-world step inside the region (validation never read)",
              "bands": {}}
    for path in sorted(ROOT.glob("results/chain_certify_*_v021_20261112.json")):
        chain, validation, fit, payload = load_both(path)
        plain_score = score_chain(chain, validation)
        plain_loo = loo(chain, validation)

        candidates = [(b_id, tuple(region)) for b_id, region in chain.seal()]
        counts = {
            (b_id, region): fit_refutations(chain.claims[b_id], region, fit)
            for b_id, region in candidates
        }
        kept = [(b_id, region) for b_id, region in candidates if counts[(b_id, region)] > 0]

        refuted_chain = CausalChain.from_dict(payload["chain"])
        for b_id, region in kept:
            edge = refuted_chain.claims[b_id]
            if not any(predicates.region_contains(region, existing)
                       for existing in edge.exceptions):
                edge.exceptions = tuple(sorted(set(edge.exceptions) | {region}))

        refuted_score = score_chain(refuted_chain, validation)
        refuted_loo = loo(refuted_chain, validation)

        block = {
            "carveouts_candidate": len(candidates),
            "carveouts_kept_by_fit_rule": len(kept),
            "carveouts_rejected_as_unobserved": len(candidates) - len(kept),
            "fit_refutation_counts": {f"{b}@{list(r)}": c for (b, r), c in counts.items()},
            "as_archived": {"full": plain_score.to_dict(), "loo": plain_loo},
            "seal_930_interval_only": {"full": score_chain(chain, validation).to_dict(),
                                       "loo": loo(chain, validation)},
            "seal_fit_refuted": {"full": refuted_score.to_dict(), "loo": refuted_loo},
            "against_pre_registered_D2": {
                "threshold": payload["D2"]["correct"],
                "interval_only_reachable": score_chain(chain, validation).correct
                >= payload["D2"]["correct"],
                "fit_rule_reachable": refuted_score.correct >= payload["D2"]["correct"],
            },
        }
        report["bands"][path.name] = block
        print(f"=== {path.name}  (930 D2 阈值 >= {payload['D2']['correct']})")
        print(f"  存档链      对 {plain_score.correct} 覆盖 {plain_score.coverage}"
              f" 错 {plain_score.errors} | 留一新错 {plain_loo['new_errors']}"
              f" 继承 {plain_loo['inherited_errors']}")
        print(f"  930 区间规则 对 {block['seal_930_interval_only']['full']['correct']}"
              f" 覆盖 {block['seal_930_interval_only']['full']['coverage']}"
              f" 留一新错 {block['seal_930_interval_only']['loo']['new_errors']}"
              f" -> D2 {'可达' if block['against_pre_registered_D2']['interval_only_reachable'] else '不可达'}")
        print(f"  拟合反例规则 对 {refuted_score.correct} 覆盖 {refuted_score.coverage}"
              f" 错 {refuted_score.errors}"
              f" 留一新错 {refuted_loo['new_errors']} 继承 {refuted_loo['inherited_errors']}"
              f" -> D2 {'可达' if block['against_pre_registered_D2']['fit_rule_reachable'] else '不可达'}")
        print(f"  挖空候选 {len(candidates)}，拟合反例规则留 {len(kept)}、"
              f"拒 {len(candidates) - len(kept)} 处（无任何拟合反例）")

    dest = ROOT / "results" / "chain_seal_fitcarve_rule_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest)


if __name__ == "__main__":
    main()
