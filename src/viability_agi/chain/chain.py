"""The chain: a set of claims that can be walked, queried about actions never taken,
and printed as sentences with their receipts.

Two things make this causal rather than a lookup table:

* **subsumption** — a specific claim inherits from more general ones, so removing a
  specific edge does not erase the answer, it degrades it to a coarser one;
* **forward derivation** — effects change the body state, which changes which claims
  apply next, so a multi-step consequence is composed rather than remembered.

Disclosed limit: derivation evolves the body (energy, integrity) and holds the visible
scene fixed. It is a body-state forward model, not a spatial world model.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Iterable

from ..environment import Action, ActionType, Observation
from . import predicates
from .types import Claim, Effect


@dataclass(frozen=True)
class Prediction:
    claim_id: str
    effect: Effect
    specificity: int

    @property
    def energy_mid(self) -> float:
        return (self.effect.energy_lo + self.effect.energy_hi) / 2.0


@dataclass(frozen=True)
class DerivationStep:
    index: int
    action: ActionType
    claim_id: str | None
    energy_after: float
    integrity_after: float
    alive: bool

    def show(self) -> str:
        if self.claim_id is None:
            return f"  第{self.index}步 {self.action.value.upper():6s} → 未知（链上没有边覆盖）"
        flag = "" if self.alive else "  ← 预测死亡"
        return (
            f"  第{self.index}步 {self.action.value.upper():6s} → 能量 {self.energy_after:6.2f}"
            f" 完整性 {self.integrity_after:6.2f}  依据 {self.claim_id}{flag}"
        )


@dataclass(frozen=True)
class Derivation:
    steps: tuple[DerivationStep, ...]
    scene_held_fixed: bool = True

    @property
    def fully_known(self) -> bool:
        return all(step.claim_id is not None for step in self.steps)

    @property
    def survives(self) -> bool:
        return all(step.alive for step in self.steps)

    @property
    def final_energy(self) -> float:
        return self.steps[-1].energy_after if self.steps else 0.0

    def show(self) -> str:
        head = "沿链推演（可见场景保持不变，只推演身体状态）："
        return "\n".join([head] + [step.show() for step in self.steps])


class CausalChain:
    def __init__(self, claims: Iterable[Claim] = ()) -> None:
        self.claims: dict[str, Claim] = {}
        for claim in claims:
            self.add(claim)

    # -- construction ----------------------------------------------------
    def add(self, claim: Claim) -> None:
        if not predicates.consistent(claim.when):
            raise ValueError(f"claim {claim.id} has a contradictory condition")
        clash = next(
            (c for c in self.active() if c.id != claim.id and c.key == claim.key), None
        )
        if clash is not None:
            raise ValueError(
                f"claim {claim.id} asserts {claim.then.show()} on a region that "
                f"{clash.id} already answers with {clash.then.show()}; "
                "one region may hold at most one live edge per action"
            )
        self.claims[claim.id] = claim

    def seal(self) -> list[tuple[str, tuple[str, ...]]]:
        """Carve every region where falling back to another edge would be unsafe.

        For each ordered pair of live edges (A, B) about the same action: if B's interval
        does not contain A's, and their regions overlap, then A's region is carved out of
        B. This covers parent/child and overlapping siblings with one rule, because
        containment is just a special case of overlap.

        It carves only where the fallback is unsafe. When B's interval does contain A's,
        deleting A degrades to a coarser but still correct answer, and that graceful
        degradation is the point of having a chain — so nothing is carved. Nor is anything
        carved when A is strictly more general than B: there B is the edge that answers,
        so deleting A changes nothing and carving A's wider region would erase B outright.

        Idempotent and monotone: carve-outs are stored facts, never recomputed from the
        current edge set, so deleting the edge that caused one does not undo it.
        """
        added: list[tuple[str, tuple[str, ...]]] = []
        live = sorted(self.active(), key=lambda c: c.id)
        for a in live:
            for b in live:
                if a.id == b.id or a.do is not b.do:
                    continue
                if b.then.contains(a.then) or a.subsumes(b):
                    continue
                if not predicates.consistent(tuple(a.when) + tuple(b.when)):
                    continue
                if any(
                    predicates.region_contains(a.when, region) for region in b.exceptions
                ):
                    continue
                b.exceptions = tuple(sorted(set(b.exceptions) | {a.when}))
                added.append((b.id, a.when))
        return added

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "CausalChain":
        """Read a chain back from an artifact, so a third party can rejudge it offline."""
        from .types import Anchor

        chain = CausalChain()
        for c in data["claims"]:
            chain.claims[c["id"]] = Claim(
                id=c["id"], when=tuple(c["when"]), do=ActionType(c["do"]),
                then=Effect(**c["then"]),
                support=[Anchor(**a) for a in c["support"]],
                refutations=[Anchor(**a) for a in c["refutations"]],
                origin=c["origin"], retired_by=c["retired_by"],
                exceptions=tuple(tuple(r) for r in c.get("exceptions", ())),
            )
        return chain

    def active(self) -> list[Claim]:
        return [c for c in self.claims.values() if c.active]

    def copy(self) -> "CausalChain":
        clone = CausalChain()
        clone.claims = {
            key: Claim(
                id=c.id, when=c.when, do=c.do, then=c.then,
                support=list(c.support), refutations=list(c.refutations),
                origin=c.origin, retired_by=c.retired_by, exceptions=c.exceptions,
            )
            for key, c in self.claims.items()
        }
        return clone

    # -- querying --------------------------------------------------------
    def matching(self, obs: Observation, action: ActionType) -> list[Claim]:
        """Active claims about this action that apply here, most specific first.

        Specificity is the size of the condition's entailment closure, not the number of
        names in it: if A's region is strictly inside B's then closure(A) is strictly
        larger than closure(B), so this order extends containment rather than spelling.
        """
        found = [c for c in self.active() if c.do is action and c.applies(obs)]
        return sorted(found, key=lambda c: (-len(predicates.closure(c.when)), c.id))

    def predict(self, obs: Observation, action: ActionType) -> Prediction | None:
        found = self.matching(obs, action)
        if not found:
            return None
        best = found[0]
        return Prediction(best.id, best.then, len(best.when))

    def do(self, obs: Observation, actions: Iterable[ActionType]) -> Derivation:
        """Walk the chain forward over a hypothetical action sequence."""
        current = obs
        steps: list[DerivationStep] = []
        for index, action in enumerate(actions, start=1):
            prediction = self.predict(current, action)
            if prediction is None:
                steps.append(DerivationStep(
                    index, action, None, current.energy, current.integrity, current.alive,
                ))
                break
            energy = max(0.0, current.energy + prediction.energy_mid)
            integrity = max(0.0, current.integrity + (
                prediction.effect.integrity_lo + prediction.effect.integrity_hi
            ) / 2.0)
            alive = energy > 0.0 and integrity > 0.0
            steps.append(DerivationStep(
                index, action, prediction.claim_id, energy, integrity, alive,
            ))
            current = replace(current, energy=energy, integrity=integrity, alive=alive)
            if not alive:
                break
        return Derivation(tuple(steps))

    def parents(self, claim: Claim) -> list[Claim]:
        """More general claims this one inherits from — the visible chain structure."""
        return sorted(
            (c for c in self.active() if c.subsumes(claim)),
            key=lambda c: (-len(predicates.closure(c.when)), c.id),
        )

    def contradictions(self) -> list[dict[str, Any]]:
        """Pairs of live edges that disagree on a shared region and are not carved out.

        docs/929 §4 measured a coverage gap in the old version of this check: it only
        looked at pairs recognised as parent/child by strict set-subset, so entailment
        containment, overlapping siblings and duplicate regions all escaped it. This
        version asks the same question of every same-action pair.
        """
        out: list[dict[str, Any]] = []
        live = sorted(self.active(), key=lambda c: c.id)
        for a in live:
            for b in live:
                if a.id == b.id or a.do is not b.do:
                    continue
                if b.then.contains(a.then) or a.subsumes(b):
                    continue
                if not predicates.consistent(tuple(a.when) + tuple(b.when)):
                    continue
                if any(
                    predicates.region_contains(a.when, region) for region in b.exceptions
                ):
                    continue
                if a.same_region(b):
                    relation = "same_region"
                elif b.subsumes(a):
                    relation = "entailment_parent"
                else:
                    relation = "sibling_overlap"
                out.append({
                    "answers_for": a.id, "unsafe_fallback": b.id, "relation": relation,
                    "region": list(a.when),
                    "claimed": a.then.show(), "fallback_claims": b.then.show(),
                })
        return out

    # -- reading ---------------------------------------------------------
    def explain(self, max_support: int = 2, max_refutations: int = 2) -> str:
        lines: list[str] = []
        ordered = sorted(self.active(), key=lambda c: (c.do.value, len(c.when), c.id))
        lines.append(f"因果链：{len(ordered)} 条活边，{len(self.claims) - len(ordered)} 条已退役")
        for claim in ordered:
            lines.append("")
            lines.append(f"{claim.id}  {claim.sentence()}")
            parents = self.parents(claim)
            if parents:
                lines.append("    继承自: " + ", ".join(p.id for p in parents))
            if claim.support:
                shown = ", ".join(a.short() for a in claim.support[:max_support])
                more = f" …共{len(claim.support)}条" if len(claim.support) > max_support else ""
                lines.append(f"    支持: {shown}{more}")
            if claim.refutations:
                shown = ", ".join(a.short() for a in claim.refutations[:max_refutations])
                more = (
                    f" …共{len(claim.refutations)}条"
                    if len(claim.refutations) > max_refutations else ""
                )
                lines.append(f"    反例: {shown}{more}")
            if claim.origin != "induced":
                lines.append(f"    来历: {claim.origin}")
        retired = [c for c in self.claims.values() if not c.active]
        if retired:
            lines.append("")
            lines.append("已退役的边（保留原文，不涂改）：")
            for claim in sorted(retired, key=lambda c: c.id):
                lines.append(f"  {claim.id}  {claim.sentence()}  → 被 {claim.retired_by} 取代")
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "claims": [c.to_dict() for c in sorted(self.claims.values(), key=lambda c: c.id)],
            "active_count": len(self.active()),
        }