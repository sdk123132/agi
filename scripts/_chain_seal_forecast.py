"""Forecast: what do 930's D1-new / D1-strict floor / D2 look like once seal() runs?

docs/930 §1 fixed its criteria from a probe that ran against the 13:28 code -- i.e. before
`CausalChain.seal()` existed. The floor it pre-registered (inherited errors 44 / 35) and the
coverage it requires for D2 (>= 4250 / 3875) are therefore numbers of the OLD judge, while
R1-R5 will be judged by the new one. This script applies `seal()` to the archived 929 chains
and re-derives all three quantities, so the criteria can be checked against the yardstick
that will actually be used.

Two effects only appear under seal() and both bear on 930's verdict:

* bidirectional carving. §2.3 carves A's region out of B *and* B's out of A whenever the
  intervals are incompatible. When A and B have the SAME region (the `same_region` twins
  that dominate the main band), each edge's own `when` is carved out of itself, so the
  live chain stops answering there at all. That converts new errors into lost coverage
  rather than into safe abstention, and lost coverage is what D2 punishes.
* the inherited-error floor. A carve-out that was previously missing now makes the parent
  abstain instead of repeating the child's mistake, so some "inherited" errors are
  eliminable after all -- the floor 930 pre-registered as 44 / 35 is an upper bound.

Caveat kept explicit in the artifact: v0.3 induction routes a refutation to an existing
edge instead of creating a twin, so the twin pairs measured here cannot be produced by the
new code. They are the upper bound on how much bidirectional carving can cost, not a
prediction of R1-R5's chain.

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
from viability_agi.chain import CausalChain, predicates, score_chain  # noqa: E402


def load(path: Path) -> tuple[CausalChain, list, dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    chain = CausalChain.from_dict(payload["chain"])
    validation = []
    for life in payload["lives"]:
        if life["role"] == "validation":
            validation.extend(step for _, step in steps_from(Path(life["log"])))
    return chain, validation, payload


def loo(chain: CausalChain, validation: list, min_support: int = 3) -> dict:
    """Leave one edge out; separate the errors the removal CAUSED from those it inherited."""
    removable = [c for c in chain.active() if len(c.support) >= min_support]
    new_errors = inherited = abstained = answered = queries = 0
    causes: dict[str, int] = {}
    for claim in sorted(removable, key=lambda c: c.id):
        reduced = CausalChain()
        for other in chain.claims.values():
            if other.id != claim.id:
                reduced.claims[other.id] = other
        for transition in validation:
            full = chain.predict(transition.pre, transition.action.kind)
            if full is None or full.claim_id != claim.id:
                continue
            queries += 1
            full_ok = full.effect.holds(transition.d_energy, transition.d_integrity)
            fallback = reduced.predict(transition.pre, transition.action.kind)
            if fallback is None:
                abstained += 1
                continue
            answered += 1
            if fallback.effect.holds(transition.d_energy, transition.d_integrity):
                continue
            if full_ok:
                new_errors += 1
                relation = ("same_region"
                            if predicates.canonical(fallback_claim_when(reduced, fallback))
                            == predicates.canonical(claim.when)
                            else "other")
            else:
                inherited += 1
                relation = "inherited"
            causes[f"{claim.id}->{fallback.claim_id}:{relation}"] = \
                causes.get(f"{claim.id}->{fallback.claim_id}:{relation}", 0) + 1
    return {"claims_tested": len(removable), "queries": queries, "answered": answered,
            "abstained": abstained, "wrong": new_errors + inherited,
            "new_errors": new_errors, "inherited_errors": inherited,
            "full_chain_errors_at_fallback": inherited, "causes": causes}


def count_attribution(chain: CausalChain, validation: list) -> dict[str, int]:
    """How many validation queries each edge actually wins, before or after seal()."""
    out: dict[str, int] = {}
    for transition in validation:
        full = chain.predict(transition.pre, transition.action.kind)
        if full is not None:
            out[full.claim_id] = out.get(full.claim_id, 0) + 1
    return out


def fallback_claim_when(chain: CausalChain, prediction) -> tuple[str, ...]:
    claim = chain.claims.get(prediction.claim_id)
    return claim.when if claim is not None else ()


def main():
    report = {"note": ("same edges, new judge: seal() applied to docs/929's archived chains. "
                       "v0.3 induction will not create the twin edges, so the coverage cost "
                       "here is an upper bound on bidirectional carving, not a prediction."),
              "criteria_930": {"D1_new_baseline": "91 / 29",
                               "D1_strict_floor_claimed": "44 / 35",
                               "D2_required": ">= 4250 / 3875"},
              "bands": {}}
    for path in sorted(ROOT.glob("results/chain_certify_*_v021_20261112.json")):
        chain, validation, payload = load(path)
        before_attribution = count_attribution(chain, validation)
        before_score = score_chain(chain, validation)
        before_loo = loo(chain, validation)

        carved = chain.seal()
        after_attribution = count_attribution(chain, validation)
        after_score = score_chain(chain, validation)
        after_loo = loo(chain, validation)

        attribution = {
            claim_id: (before_attribution.get(claim_id, 0),
                       after_attribution.get(claim_id, 0))
            for claim_id in set(before_attribution) | set(after_attribution)
        }
        silenced = []
        for claim_id, (n_before, n_after) in attribution.items():
            if n_before > 0 and n_after == 0:
                claim = chain.claims[claim_id]
                silenced.append({"id": claim_id, "when": list(claim.when),
                                 "do": claim.do.value,
                                 "support": len(claim.support),
                                 "answers_lost": n_before,
                                 "own_region_fully_carved": any(
                                     predicates.region_contains(claim.when, tuple(region))
                                     for region in claim.exceptions)})

        block = {
            "printed_D1": payload["D1"]["wrong_without_the_edge"],
            "printed_D2_correct": payload["D2"]["correct"],
            "carveouts_added_by_seal": len(carved),
            "edge_attribution_before_after": attribution,
            "edges_silenced_by_their_own_carveout": silenced,
            "before_seal": {"full": before_score.to_dict(), "loo": before_loo},
            "after_seal": {"full": after_score.to_dict(), "loo": after_loo},
            "delta": {
                "full_correct": after_score.correct - before_score.correct,
                "full_errors": after_score.errors - before_score.errors,
                "loo_new_errors": after_loo["new_errors"] - before_loo["new_errors"],
                "loo_inherited": (after_loo["inherited_errors"]
                                  - before_loo["inherited_errors"]),
                "loo_abstained": after_loo["abstained"] - before_loo["abstained"],
            },
        }
        report["bands"][path.name] = block
        print(f"=== {path.name}")
        print(f"  seal 新增挖空 {len(carved)} 处；静音边 {len(silenced)} 条，"
              f"合计丢掉 {sum(s['answers_lost'] for s in silenced)} 个胜 query"
              f"（其中自身区域被整体挖空的：{[s['id'] for s in silenced if s['own_region_fully_carved']]}）")
        for s in silenced:
            print(f"     静音 {s['id']} when={s['when']} 支持{s['support']} "
                  f"丢 {s['answers_lost']} 个 query 整区被挖={s['own_region_fully_carved']}")
        print(f"  全链   前 对 {before_score.correct} 错 {before_score.errors}"
              f" 覆盖 {before_score.coverage}  ->  后 对 {after_score.correct}"
              f" 错 {after_score.errors} 覆盖 {after_score.coverage}"
              f"   (落盘 D2 {payload['D2']['correct']})")
        print(f"  留一   前 新错 {before_loo['new_errors']} 继承错 {before_loo['inherited_errors']}"
              f" 弃权 {before_loo['abstained']}"
              f"  ->  后 新错 {after_loo['new_errors']}"
              f" 继承错 {after_loo['inherited_errors']} 弃权 {after_loo['abstained']}")
        print(f"  对 930 的意义：同尺子下 D1-new 基线 {after_loo['new_errors']}、"
              f"继承错地板 {after_loo['inherited_errors']}；"
              f"而 D2 预注册要求 >= {payload['D2']['correct']}，"
              f"seal 后实测 {after_score.correct} -> "
              f"{'可达' if after_score.correct >= payload['D2']['correct'] else '不可达'}")

    dest = ROOT / "results" / "chain_seal_forecast_20261112.json"
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("out:", dest)


if __name__ == "__main__":
    main()
