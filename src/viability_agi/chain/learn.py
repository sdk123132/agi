"""Induction and revision. The writable object is the chain, so self-improvement is a
readable diff to a sentence, not a gradient step.

Judgment here is Popperian, not statistical: an error is a *counted concrete event*
that fell outside a claimed interval, and every one of them is replayable. There is no
interval estimate, no p-value and no probability anywhere in the accept/rollback rule.

The loop:
    observe a step -> either it supports the most specific matching claim,
                      or it refutes it and names itself as the counterexample
    a refutation proposes two candidates: widen the interval, or grow a more specific
    child claim whose condition separates the counterexample from the support
    candidates are scored on worlds that never entered induction, and either accepted
    or rolled back; both outcomes are journalled
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from ..environment import ActionType, Observation
from . import predicates
from .chain import CausalChain
from .types import Anchor, Claim, Effect, Transition


def _key(anchor: Anchor) -> tuple[str, int]:
    return (anchor.log, anchor.step)


# A claim wider than one MOVE step's total cost (passive 1.0 + move 1.5) can no longer
# distinguish moving from resting, so it has stopped saying anything about the action.
# Widening past this is refused: the chain must refine its condition instead. Chosen
# from the world's action costs, not from any observed result.
MAX_CLAIM_WIDTH = 2.5


class Evidence:
    """Keeps the pre-state of every anchored step so conditions can be re-tested."""

    def __init__(self) -> None:
        self._store: dict[tuple[str, int], Transition] = {}

    def put(self, transition: Transition) -> None:
        if transition.anchor is not None:
            self._store[_key(transition.anchor)] = transition

    def get(self, anchor: Anchor) -> Transition | None:
        return self._store.get(_key(anchor))

    def __len__(self) -> int:
        return len(self._store)


@dataclass(frozen=True)
class Score:
    """Lower rank is better: more questions answered correctly, then fewer refuted
    events, then tighter intervals.

    ``correct`` leads deliberately. Ranking on raw error count first rewards silence:
    a chain that abstains on almost everything has almost no errors. Leading with the
    number of questions it both answers and gets right makes abstention cost something.
    Every component is a count or a total width — no rate is estimated, no interval is
    inferred.
    """

    errors: int
    coverage: int
    width: float

    @property
    def correct(self) -> int:
        return self.coverage - self.errors

    @property
    def rank(self) -> tuple[int, int, float]:
        return (-self.correct, self.errors, round(self.width, 6))

    def to_dict(self) -> dict[str, Any]:
        return {
            "errors": self.errors, "coverage": self.coverage,
            "correct": self.correct, "width": round(self.width, 6),
        }


@dataclass
class Candidate:
    kind: str
    chain: CausalChain
    reason: str
    trigger: Anchor | None
    target_id: str
    new_id: str | None = None
    new_claim: Claim | None = None
    new_effect: Effect | None = None
    seal_added: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)

    def describe(self) -> str:
        return f"{self.kind}({self.target_id}" + (f"→{self.new_id}" if self.new_id else "") + ")"


@dataclass
class Refutation:
    claim_id: str
    anchor: Anchor | None
    claimed: Effect
    observed_energy: float
    observed_integrity: float

    def show(self) -> str:
        where = self.anchor.short() if self.anchor else "无锚点"
        return (
            f"{self.claim_id} 断言 {self.claimed.show()}，实测 能量{self.observed_energy:+.2f}"
            f" 完整性{self.observed_integrity:+.2f}  反例 {where}"
        )


def score_chain(chain: CausalChain, transitions: Iterable[Transition]) -> Score:
    errors, coverage, width = 0, 0, 0.0
    for transition in transitions:
        prediction = chain.predict(transition.pre, transition.action.kind)
        if prediction is None:
            continue
        coverage += 1
        width += prediction.effect.width
        if not prediction.effect.holds(transition.d_energy, transition.d_integrity):
            errors += 1
    return Score(errors, coverage, width)


class ChainLearner:
    def __init__(
        self,
        chain: CausalChain | None = None,
        max_condition: int = 3,
        max_width: float = MAX_CLAIM_WIDTH,
        vocabulary: str | Iterable[str] = "full",
        rebase_merge: bool = False,
    ) -> None:
        self.chain = chain if chain is not None else CausalChain()
        self.evidence = Evidence()
        self.validation: list[Transition] = []
        self.journal: list[dict[str, Any]] = []
        self.refutations: list[Refutation] = []
        self.max_condition = max_condition
        self.max_width = max_width
        # docs/1350 F1: a widen candidate carries the interval computed when it was
        # PROPOSED. Two widens of the same edge in one round make the later one overwrite
        # the earlier accept with a narrower interval (stale-rebase ratchet). Off by
        # default: the default branch keeps the historical overwrite byte for byte.
        self.rebase_merge = rebase_merge
        self.vocabulary_name = vocabulary if isinstance(vocabulary, str) else "custom"
        self.vocabulary = tuple(sorted(
            predicates.VOCABULARIES[vocabulary] if isinstance(vocabulary, str) else vocabulary
        ))
        self.sealed: list[tuple[str, tuple[str, ...]]] = []
        self._next_id = 1
        self._pending: list[Candidate] = []

    # -- naming ----------------------------------------------------------
    def _fresh_id(self, extra: Iterable[str] = ()) -> str:
        used = (
            set(self.chain.claims)
            | {c.new_id for c in self._pending if c.new_id}
            | set(extra)
        )
        while f"C{self._next_id:02d}" in used:
            self._next_id += 1
        name = f"C{self._next_id:02d}"
        self._next_id += 1
        return name

    # -- observation -----------------------------------------------------
    def observe_fit(self, transition: Transition) -> Refutation | None:
        self.evidence.put(transition)
        action = transition.action.kind
        found = self.chain.matching(transition.pre, action)
        if not found:
            root = next((c for c in self.chain.active() if c.key == ((), action)), None)
            if root is None:
                claim = Claim(
                    id=self._fresh_id(), when=(), do=action,
                    then=Effect.exact(transition.d_energy, transition.d_integrity),
                    support=[transition.anchor] if transition.anchor else [],
                    origin="induced:首见该动作（单例外推，非普遍律）",
                )
                self.chain.add(claim)
                self.sealed.extend(self.chain.seal())
                return None
            # Nothing applies here, but the region is not unowned: some edge about it has
            # been carved out (refined away, or contested with a sibling). The event is
            # evidence about THAT edge, not licence to write a second edge for the region.
            about = [
                c for c in self.chain.active()
                if c.do is action
                and all(predicates.holds(name, transition.pre) for name in c.when)
            ]
            found = sorted(about, key=lambda c: (-len(predicates.closure(c.when)), c.id))
        best = found[0]
        if best.then.holds(transition.d_energy, transition.d_integrity):
            if transition.anchor is not None:
                best.support.append(transition.anchor)
            return None
        if transition.anchor is not None:
            best.refutations.append(transition.anchor)
        refutation = Refutation(
            best.id, transition.anchor, best.then,
            transition.d_energy, transition.d_integrity,
        )
        self.refutations.append(refutation)
        self._pending.extend(self._propose(best, transition))
        return refutation

    def observe_validation(self, transition: Transition) -> None:
        self.validation.append(transition)

    # -- candidate proposal ----------------------------------------------
    def _propose(self, claim: Claim, transition: Transition) -> list[Candidate]:
        out: list[Candidate] = []

        widened_effect = claim.then.widen_to(transition.d_energy, transition.d_integrity)
        if widened_effect.width <= self.max_width:
            widened = self.chain.copy()
            widened.claims[claim.id].then = widened_effect
            out.append(Candidate(
                kind="widen", chain=widened, target_id=claim.id, trigger=transition.anchor,
                new_effect=widened_effect,
                reason=f"把区间放宽到容纳反例（{widened_effect.show()}）",
            ))

        separators = self._separators(claim, transition)
        allocated: set[str] = set()
        for separator in separators:
            if len(claim.when) >= self.max_condition:
                break
            child_when = predicates.canonical(tuple(claim.when) + (separator,))
            if any(c.key == (child_when, claim.do) for c in self.chain.active()):
                # One region, one live edge. The counterexample belongs to the edge that
                # already answers there; it will be refuted in its own right next time an
                # observation lands in that region.
                continue
            grown = self.chain.copy()
            child_id = self._fresh_id(allocated)
            allocated.add(child_id)
            child = Claim(
                id=child_id,
                when=child_when,
                do=claim.do,
                then=Effect.exact(transition.d_energy, transition.d_integrity),
                support=[transition.anchor] if transition.anchor else [],
                origin=f"refine:{claim.id} 由反例驱动加条件「{separator}」",
            )
            grown.add(child)
            grown.seal()
            out.append(Candidate(
                kind="split", chain=grown, target_id=claim.id, new_id=child_id,
                trigger=transition.anchor, new_claim=child,
                reason=f"加条件「{separator}」长出更具体的子边，并把该区域从不安全的回落边上挖空",
            ))
        return out

    def _separators(self, claim: Claim, transition: Transition) -> list[str]:
        """Every predicate that maximally separates the counterexample from the support.

        One counterexample underdetermines its cause: several predicates can exclude the
        same support events. docs/928 §0.1 showed two bands picking *different* body-energy
        proxies for the same true cause because ties were broken alphabetically. So all
        maximal-cut separators are proposed and the held-out worlds decide between them.

        Still no probability: ``cut`` counts excluded support events.
        """
        support_obs: list[Observation] = []
        for anchor in claim.support:
            stored = self.evidence.get(anchor)
            if stored is not None:
                support_obs.append(stored.pre)
        implied = predicates.closure(claim.when)
        scored: list[tuple[int, str]] = []
        for name in self.vocabulary:
            if name in implied:
                continue
            if not predicates.consistent(tuple(claim.when) + (name,)):
                continue
            if not predicates.holds(name, transition.pre):
                continue
            cut = sum(1 for obs in support_obs if not predicates.holds(name, obs))
            if cut > 0:
                scored.append((cut, name))
        if not scored:
            return []
        best_cut = max(cut for cut, _ in scored)
        return [name for cut, name in scored if cut == best_cut]

    # -- revision --------------------------------------------------------
    def _rebase(self, candidate: Candidate) -> CausalChain | None:
        """Apply one candidate's edit to the CURRENT chain, not to its proposal snapshot.

        Several refutations in one world each propose against the chain as it stood when
        they fired. Accepting a snapshot wholesale would silently undo an earlier accept.

        Returns None when the edit has become impossible: another accept in this round
        already put a live edge on the region the child would occupy.
        """
        rebased = self.chain.copy()
        if candidate.kind == "widen":
            target = rebased.claims[candidate.target_id]
            effect = candidate.new_effect
            if self.rebase_merge and effect is not None:
                # Merge against the CURRENT interval, never against the proposal
                # snapshot: the hull contains the current value, so an earlier accept in
                # this round cannot be silently narrowed away. Refuse to widen past
                # max_width by keeping the current value; the existing rank rule then
                # rolls this candidate back on its own (no new criterion).
                current = target.then
                merged = Effect(
                    min(current.energy_lo, effect.energy_lo),
                    max(current.energy_hi, effect.energy_hi),
                    min(current.integrity_lo, effect.integrity_lo),
                    max(current.integrity_hi, effect.integrity_hi),
                )
                effect = merged if merged.width <= self.max_width else current
            target.then = effect
            candidate.seal_added = rebased.seal()
            return rebased
        child = candidate.new_claim
        if any(c.key == (child.when, child.do) for c in rebased.active()):
            return None
        rebased.add(child)
        candidate.seal_added = rebased.seal()
        return rebased

    def revise(self) -> list[dict[str, Any]]:
        """Score pending candidates on held-out worlds; accept or roll back, journal both."""
        entries: list[dict[str, Any]] = []
        if not self._pending or not self.validation:
            self._pending = []
            return entries
        carved = self.chain.seal()
        if carved:
            self.sealed.extend(carved)
            entry = {
                "kind": "seal",
                "candidate": f"seal({len(carved)})",
                "change": "把不安全的回落区域从对应边上挖空（语义闭包，幂等单调）",
                "trigger": None,
                "regions": [{"claim": cid, "region": list(region)} for cid, region in carved],
                "reason": "继承健全性是链的语义闭包，不是候选",
            }
            self.journal.append(entry)
            entries.append(entry)
        incumbent = score_chain(self.chain, self.validation)
        for candidate in self._pending:
            rebased = self._rebase(candidate)
            if rebased is None:
                entry = {
                    "kind": "rollback",
                    "candidate": candidate.describe(),
                    "change": candidate.reason,
                    "trigger": candidate.trigger.to_dict() if candidate.trigger else None,
                    "incumbent": incumbent.to_dict(),
                    "proposed": None,
                    "validation_transitions": len(self.validation),
                    "reason": "该区域已有活边，区域唯一，不造重复边",
                }
                self.journal.append(entry)
                entries.append(entry)
                continue
            proposed = score_chain(rebased, self.validation)
            accepted = proposed.rank < incumbent.rank
            entry = {
                "kind": "accept" if accepted else "rollback",
                "candidate": candidate.describe(),
                "change": candidate.reason,
                "trigger": candidate.trigger.to_dict() if candidate.trigger else None,
                "incumbent": incumbent.to_dict(),
                "proposed": proposed.to_dict(),
                "validation_transitions": len(self.validation),
                "reason": (
                    "独立世界上反例更少或覆盖更广或区间更紧"
                    if accepted else "独立世界上不优于现链，回滚"
                ),
            }
            self.journal.append(entry)
            entries.append(entry)
            if accepted:
                self.chain = rebased
                self.sealed.extend(candidate.seal_added)
                incumbent = proposed
        self._pending = []
        return entries

    def to_dict(self) -> dict[str, Any]:
        return {
            "chain": self.chain.to_dict(),
            "journal": self.journal,
            "refutations": [r.show() for r in self.refutations],
            "validation_transitions": len(self.validation),
            "evidence_transitions": len(self.evidence),
            "vocabulary": self.vocabulary_name,
            "seal_carves": len(self.sealed),
        }