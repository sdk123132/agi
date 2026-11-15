"""Learning mechanism edges: counted inequalities, refutation-driven form growth.

The loop is the one docs/927 built (candidate -> independent validation -> accept or
rollback, both journalled). What changed is the writable object: an edit adds a TERM
to a form or widens a PARAMETER bracket, never carves a region.

Parameter identification is explicit and readable. Each rule names the event that
forces an inequality, and the bracket is the intersection of everything forced so
far. An empty intersection refutes the FORM, not the region.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any, Iterable

from ..environment import ActionType, Observation
from .mechanism import (
    INF, TOL, Mechanism, Param, ParamStore, TERM_LIBRARY, base_energy,
    evaluate, hazard_counts, holds, nearest_resource, post_position,
    resource_gate, term_interval, width, _distance,
)
from .types import Anchor, Transition

DEFAULT_PARAMS = (
    Param("passive", note="每步固定消耗，由 SENSE 事件钉"),
    Param("max_energy", lo=0.0, note="油箱上限，由钳位事件钉"),
    Param("max_integrity", lo=0.0, note="完整性上限"),
    Param("forage_cap", lo=0.0, note="每口上限；本世界 rem<=cap 恒成立，可能只有下界"),
    Param("hazard_damage", lo=0.0, note="每个危险源每步伤害"),
    Param("move_cost", lo=0.0, note="单步移动消耗，由未钳位的 MOVE 事件钉"),
    Param("rest_gain", lo=0.0, note="单步休息收益，由未钳位的 REST 事件钉"),
    Param("interaction_radius", note="与 sensor_tolerance 联合识别，非独立钉死"),
    Param("sensor_tolerance", lo=0.0, note="观测距离容差，只有下界，由极值事件逼出"),
    Param("max_move_distance", lo=0.0, note="单步位移上限"),
    Param("world_width", lo=0.0, note="世界宽"),
    Param("world_height", lo=0.0, note="世界高"),
    Param("gate_hit_edge", note="派生量 = r - tau"),
    Param("gate_miss_edge", note="派生量 = r + tau"),
)


def _finite_hi(p: Param) -> float:
    return p.hi if math.isfinite(p.hi) else INF


# The scalar gain terms: a form's own unknown, identified from that form's events.
# ``sign`` converts an observed energy gain into the parameter's own units.
GAIN_TERMS = {"const": 1.0, "move_cost": -1.0, "rest_gain": 1.0}


def _gain_param(term: str, kind: ActionType) -> str:
    return f"const_{kind.value}" if term == "const" else term


class MechLearner:
    def __init__(self, terms: Iterable[str] | None = None) -> None:
        self.terms = tuple(terms) if terms is not None else tuple(TERM_LIBRARY)
        self.params = ParamStore([replace(p) for p in DEFAULT_PARAMS])
        self.energy: dict[ActionType, Mechanism] = {
            kind: Mechanism(f"M-E-{kind.value}", kind, "energy", "sum", ())
            for kind in ActionType
        }
        self.integrity = Mechanism("M-I", None, "integrity", "sum", ("hazard_count",))
        self.validation: list[Transition] = []
        self.journal: list[dict[str, Any]] = []
        self.refutations: list[dict[str, Any]] = []
        self._fit: list[Transition] = []
        self._pending: list[Transition] = []
        self._hits: list[tuple[float, Anchor | None]] = []
        self._misses: list[tuple[float, Anchor | None]] = []
        self._active_explores: list[tuple[float, Anchor | None]] = []  # docs/958: deliberate tests
        self._mark_next_forage_active = False  # Flag for active exploration marking
        self._cap_binding = 0
        self._k_ge_2 = 0
        self._plateau: dict[float, set[float]] = {}
        self.accepts = 0
        self.rollbacks = 0

    # -- reading ---------------------------------------------------------
    def mechanisms(self) -> list[Mechanism]:
        return [self.energy[k] for k in sorted(self.energy, key=lambda a: a.value)] + [self.integrity]

    def predict(self, obs: Observation, action: Any) -> dict[str, tuple[float, float]] | None:
        mech = self.energy.get(action.kind)
        if mech is None:
            return None
        return {
            "energy": evaluate(mech, obs, action, self.params),
            "integrity": evaluate(self.integrity, obs, action, self.params),
        }

    def explain(self) -> str:
        lines = [m.sentence(self.params) for m in self.mechanisms()]
        lines.append("参数库：" + "；".join(p.show() for p in self.params.all()))
        return "\n".join(lines)

    # -- identification --------------------------------------------------
    def _identify(self, t: Transition) -> None:
        obs, action, post = t.pre, t.action, t.post
        a = t.anchor
        kind = action.kind

        if kind is ActionType.SENSE and not self.energy[kind].terms and post.energy > 0.0:
            self.params.tighten("passive", lo=obs.energy - post.energy,
                                hi=obs.energy - post.energy, anchor=a,
                                note="SENSE 无收益，ΔE 即 passive")

        if post.energy > 0.0:
            self.params.tighten("max_energy", lo=post.energy, anchor=a)
        if post.integrity > 0.0:
            self.params.tighten("max_integrity", lo=post.integrity, anchor=a)

        mech = self.energy[kind]
        self._identify_form(mech, self.params, (t,))

        if kind is ActionType.FORAGE:
            self._identify_forage(t)
        if kind is ActionType.MOVE:
            self.params.tighten("max_move_distance",
                                lo=_distance(obs.position, post.position), anchor=a)
            self.params.tighten("world_width", lo=post.position[0], anchor=a)
            self.params.tighten("world_height", lo=post.position[1], anchor=a)

        self._identify_hazard(t)
        self._identify_clamp(t)

    def _identify_form(self, mech: Mechanism, params: ParamStore,
                       events: Iterable[Transition]) -> None:
        """Pin the form's own scalar gain from the events that can speak about it.

        An event speaks only when the base is already pinned, the outcome was not
        clamped, and -- under a resource gate -- the bite certainly landed. Under
        ``min`` the scalar is pinned only when it is the strict minimum; otherwise
        the event forces a lower bound and nothing more. Under ``sum`` the other
        terms must be point-valued, or the event forces nothing.

        Contradictory forcings intersect to an EMPTY bracket, which refutes the
        form rather than widening a region.
        """
        if mech.action is None:
            return
        scalars = [t for t in mech.terms if t in GAIN_TERMS]
        if not scalars:
            return
        others = [t for t in mech.terms if t not in GAIN_TERMS]
        for t in events:
            if t.action.kind is not mech.action or t.post.energy <= 0.0:
                continue
            base_lo, base_hi = base_energy(t.pre, params)
            if abs(base_hi - base_lo) > TOL:
                continue
            if t.post.energy >= _finite_hi(params.get("max_energy")) - TOL:
                continue
            if mech.gate == "resource" and resource_gate(t.pre, params) != "hit":
                continue
            gain = t.post.energy - base_lo
            spans = [term_interval(o, t.pre, mech.action, params) for o in others]
            for term in scalars:
                name = _gain_param(term, mech.action)
                sign = GAIN_TERMS[term]
                if mech.op == "min":
                    if spans and not all(gain < lo - TOL for lo, _ in spans):
                        params.tighten(name, lo=sign * gain, anchor=t.anchor,
                                       note=f"{mech.action.value} 的 {term}：本事件只给下界")
                        continue
                    value = sign * gain
                else:
                    s_lo = sum(lo for lo, _ in spans)
                    s_hi = sum(hi for _, hi in spans)
                    if abs(s_hi - s_lo) > TOL:
                        continue
                    value = sign * (gain - s_lo)
                params.tighten(name, lo=value, hi=value, anchor=t.anchor,
                               note=f"{mech.action.value} 的 {term}，由未钳位事件钉")

    def record_active_exploration(self, distance: float, miss: bool, anchor: Anchor | None) -> None:
        """Record a deliberate test at a known distance. docs/958.
        
        Unlike passive observations, active explorations give tau UPPER bounds
        when they miss at distance d > r (proving tau <= d - r).
        """
        self._active_explores.append((distance, anchor))
    
    def mark_next_forage_as_active(self) -> None:
        """Mark the next FORAGE action as a deliberate test. docs/958."""
        self._mark_next_forage_active = True

    def _identify_forage(self, t: Transition) -> None:
        obs, a = t.pre, t.anchor
        target = nearest_resource(obs)
        landed = t.info.get("consumed_resource_id") is not None
        if target is not None:
            d = _distance(obs.position, (target.x, target.y))
            base_lo, base_hi = base_energy(obs, self.params)
            headroom = _finite_hi(self.params.get("max_energy")) - base_hi
            if landed:
                self._hits.append((d, a))
            elif headroom > TOL:
                # Ground truth from the log, not inferred from the sign of d_energy:
                # a small bite on a nearly exhausted resource still has d_energy < 0.
                self._misses.append((d, a))
            
            # docs/958: If this forage was marked as active exploration, record it
            if self._mark_next_forage_active:
                self._active_explores.append((d, a))
                self._mark_next_forage_active = False
            
            self._refit_gate()

        if not landed:
            return
        base_lo, base_hi = base_energy(obs, self.params)
        if abs(base_hi - base_lo) > TOL or t.post.energy <= 0.0:
            return
        ceiling = self.params.get("max_energy")
        if not ceiling.identified or t.post.energy >= ceiling.hi - TOL:
            return
        gain = t.post.energy - base_lo
        self.params.tighten("forage_cap", lo=gain, anchor=a,
                            note="咬中且未钳位 ⇒ cap >= 本次收益")
        # The bitten resource is named by the log, not guessed from noisy positions:
        # the observed nearest and the resource the environment actually bit can differ.
        bitten = next((e for e in obs.visible_resources
                       if e.entity_id == t.info["consumed_resource_id"]), None)
        if bitten is None:
            return
        headroom = ceiling.hi - base_lo
        rem = bitten.remaining_energy or 0.0
        if gain < headroom - TOL and gain < rem - TOL:
            self._cap_binding += 1
            self.params.tighten("forage_cap", hi=gain, anchor=a,
                                note="收益同时小于余量与油箱余量 ⇒ cap 绑定")
    
    def record_active_exploration(self, distance: float, miss: bool, 
                                   anchor: Anchor | None = None) -> None:
        """docs/958: Record a deliberate test of the gate at a known distance.
        
        Active exploration is when the agent deliberately moves to a known distance
        from a resource and attempts to forage, to test whether the gate is correct.
        This is different from passive observation where the agent happens to be at
        some distance.
        
        A MISS at known distance d > r proves tau <= d - r (upper bound).
        A HIT at known distance d < r proves tau >= d - r (lower bound, same as passive).
        
        Args:
            distance: The known distance at which the test occurred
            miss: Whether the forage missed (True) or hit (False)
            anchor: Optional anchor for the event
        """
        if miss:
            self._active_explores.append((distance, anchor))
            # Also add to regular misses for compatibility
            self._misses.append((distance, anchor))
        else:
            # Hits from active exploration are the same as passive hits
            self._hits.append((distance, anchor))
        self._refit_gate()

    def _refit_gate(self) -> None:
        """Smallest tolerance that makes the counted extremes feasible.

        A bite at observed d forces r + tau >= d; a miss forces r - tau <= d. With
        tau = 0 the bracket for r is [max_hit, min_miss]; when that is empty no hard
        threshold explains the events, and the minimum feasible tau is half the
        crossing. r is then the midpoint -- CONDITIONAL on that tau, which is why
        D5 must not report it as independently pinned.

        The edges are DERIVED, so they are recomputed with ``put`` rather than
        intersected with ``tighten``: as extremes accumulate the edges move outward,
        and intersecting them produced an inverted bracket. They are read from the
        BRACKET, never from its midpoint -- with tau = 0 and r only bracketed, the
        unresolved band [r.lo, r.hi] is exactly where the sensor cannot decide.
        
        ACTIVE EXPLORATION (docs/958): Passive observation only gives tau LOWER bounds.
        To get an UPPER bound on tau, we need active exploration: deliberately moving
        to a known distance d and foraging. If we MISS at distance d where d > r,
        this proves tau cannot be so large that d would be within detection range:
        tau <= d - r. This is tracked via the _active_explores list, which stores
        distances where the agent deliberately tested the gate.
        """
        if not self._hits or not self._misses:
            return
        max_h = max(self._hits, key=lambda x: x[0])
        min_m = min(self._misses, key=lambda x: x[0])
        
        # docs/959: When max_hit > min_miss (crossing), the simple threshold model
        # doesn't fit due to sensor noise. Set tau_lo=0 to acknowledge uncertainty.
        # Only use active exploration to bound tau from above.
        if max_h[0] <= min_m[0] + TOL:
            # No crossing: clean separation, tau_lo=0, r in [max_hit, min_miss]
            tau_lo, r_lo, r_hi = 0.0, max_h[0], min_m[0]
        else:
            # Crossing: model doesn't fit cleanly, tau_lo=0, r at midpoint
            # Don't compute tau_lo from crossing (it's unreliable with noise)
            tau_lo = 0.0
            r_lo = r_hi = (max_h[0] + min_m[0]) / 2.0
        anchor = max_h[1]
        
        # Compute tau upper bound ONLY from active exploration misses
        # Passive misses do NOT provide upper bounds (they only provide lower bounds)
        # docs/959: Use robust estimation to handle sensor noise (sigma=0.2)
        # Require margin = 2*sigma = 0.4 to avoid boundary ambiguity
        tau_hi = INF
        if hasattr(self, '_active_explores') and self._active_explores and r_lo > 0:
            # Collect all valid active miss distances (d > r + margin)
            SENSOR_NOISE_SIGMA = 0.2
            MARGIN = 2 * SENSOR_NOISE_SIGMA  # 2 sigma = 0.4
            valid_candidates = []
            for d, a in self._active_explores:
                if d > r_lo + MARGIN:  # Miss at distance clearly beyond r (with noise margin)
                    candidate_hi = d - r_lo - MARGIN  # Subtract margin for robustness
                    if candidate_hi > 0:
                        valid_candidates.append((candidate_hi, d, a))
            
            if valid_candidates:
                # Use 25th percentile instead of minimum for robustness
                # This ignores the bottom 25% that might be affected by noise
                valid_candidates.sort(key=lambda x: x[0])
                idx_25 = max(0, len(valid_candidates) // 4)
                tau_hi, tau_hi_d, tau_hi_anchor = valid_candidates[idx_25]
        
        # Set tau bounds
        if math.isfinite(tau_hi) and tau_hi > tau_lo:
            # We have both lower and upper bounds! tau is identified.
            self.params.tighten("sensor_tolerance", lo=tau_lo, hi=tau_hi, anchor=anchor,
                                note=f"tau钉死：下界由极值交叉逼出，上界由主动探索{tau_hi:.2f}处失手逼出")
        else:
            # Only lower bound (passive observation case)
            self.params.tighten("sensor_tolerance", lo=tau_lo, anchor=anchor,
                                note="使成功/失败极值可行的最小容差（仅下界，无上界）")
        
        # Update r and gate edges
        # When tau is bounded from above (via active exploration), r can be more precise
        if math.isfinite(tau_hi):
            # Use tau.hi to constrain r: r >= max_hit - tau.hi and r <= min_miss + tau.hi
            r_lo_new = max(r_lo, max_h[0] - tau_hi)
            r_hi_new = min(r_hi if math.isfinite(r_hi) else INF, min_m[0] + tau_hi)
            if r_lo_new <= r_hi_new:
                r_lo, r_hi = r_lo_new, r_hi_new
        
        self.params.put(Param("interaction_radius", r_lo, r_hi, anchor, anchor,
                              note="条件于 sensor_tolerance，非独立钉死"))
        
        # Gate edges: when tau is bounded, the edges are bounded too
        # hit_edge = r - tau, miss_edge = r + tau
        # With tau in [tau_lo, tau_hi] and r in [r_lo, r_hi]:
        # hit_edge in [r_lo - tau_hi, r_hi - tau_lo]
        # miss_edge in [r_lo + tau_lo, r_hi + tau_hi]
        if math.isfinite(tau_hi):
            # tau is bounded: gate edges are intervals
            hit_edge_lo = r_lo - tau_hi
            hit_edge_hi = r_hi - tau_lo
            miss_edge_lo = r_lo + tau_lo
            miss_edge_hi = r_hi + tau_hi
        else:
            # tau is unbounded above: gate edges are point values (conservative)
            # This is the docs/955 problem: we're using tau.lo as if it were exact
            hit_edge_lo = hit_edge_hi = r_lo - tau_lo
            miss_edge_lo = miss_edge_hi = r_hi + tau_lo
        
        self.params.put(Param("gate_hit_edge", 
                              max(0.0, hit_edge_lo) if math.isfinite(hit_edge_lo) else 0.0,
                              hit_edge_hi if math.isfinite(hit_edge_hi) else hit_edge_lo,
                              anchor, anchor,
                              note="派生 = r - tau" + ("，区间反映tau不确定性" if math.isfinite(tau_hi) else "（点值，tau无上界）")))
        self.params.put(Param("gate_miss_edge",
                              miss_edge_lo,
                              miss_edge_hi if math.isfinite(miss_edge_hi) else miss_edge_lo,
                              anchor, anchor,
                              note="派生 = r + tau" + ("，区间反映tau不确定性" if math.isfinite(tau_hi) else "（点值，tau无上界）")))

    def _identify_hazard(self, t: Transition) -> None:
        pos = post_position(t.pre, t.action, self.params)
        k_lo, k_hi = hazard_counts(t.pre, pos, self.params)
        if k_hi >= 2:
            self._k_ge_2 += 1
        if t.d_integrity >= 0.0 or k_lo != k_hi or k_lo < 1 or t.post.integrity <= 0.0:
            return
        per = -t.d_integrity / k_lo
        self.params.tighten("hazard_damage", lo=per, hi=per, anchor=t.anchor,
                            note=f"k={k_lo} 且未钳底 ⇒ 每源伤害")

    def _identify_clamp(self, t: Transition) -> None:
        """The ceiling is read from a counted plateau, not from a form's overshoot.

        An earlier version tightened max_energy.hi whenever the current form
        over-predicted. With an empty form that fires on every MOVE -- which costs
        1.5 more than the form yet knows -- crushing the ceiling to the smallest
        post-energy ever seen and making every later prediction vacuous. A ceiling
        is instead the largest post-energy reached EXACTLY from two or more
        different pre-energies: the signature of clamping, independent of any form.
        """
        if t.post.energy <= 0.0:
            return
        self._plateau.setdefault(t.post.energy, set()).add(t.pre.energy)
        top = max(self._plateau)
        if len(self._plateau[top]) < 2:
            return
        self.params.put(Param("max_energy", top, top, t.anchor, t.anchor,
                              note=f"同一末能量 {top:.4f} 由 {len(self._plateau[top])} "
                                   "个不同初能量到达 ⇒ 钳位平台"))

    # -- observing -------------------------------------------------------
    def observe_fit(self, t: Transition) -> None:
        self._fit.append(t)
        self._identify(t)
        bounds = self.predict(t.pre, t.action)
        if bounds is not None and holds(bounds, t.post):
            return
        self._pending.append(t)
        self.refutations.append({
            "anchor": t.anchor.to_dict() if t.anchor else None,
            "action": t.action.kind.value,
            "predicted": bounds, "actual_energy": t.post.energy,
            "actual_integrity": t.post.integrity,
        })

    def observe_validation(self, t: Transition) -> None:
        self.validation.append(t)

    # -- revision --------------------------------------------------------
    def _candidates(self, mech: Mechanism) -> list[Mechanism]:
        out: list[Mechanism] = []
        for term in self.terms:
            if term in mech.terms or term == "hazard_count":
                continue
            for op in ("sum", "min"):
                if op == "min" and TERM_LIBRARY[term]["sign"] == "nonpos":
                    continue
                out.append(mech.with_terms(mech.terms + (term,), op=op))
        if mech.gate is None:
            out.append(mech.with_terms(mech.terms, gate="resource"))
        return out

    def _bounds(self, mech: Mechanism, integ: Mechanism, t: Transition,
                params: ParamStore) -> dict[str, tuple[float, float]]:
        return {"energy": evaluate(mech, t.pre, t.action, params),
                "integrity": evaluate(integ, t.pre, t.action, params)}

    def _fit_score(self, mech: Mechanism, params: ParamStore,
                   events: list[Transition],
                   integ: list[tuple[float, float]]) -> tuple[int, float]:
        errors, total = 0, 0.0
        for t, ib in zip(events, integ):
            eb = evaluate(mech, t.pre, t.action, params)
            total += (eb[1] - eb[0]) + (ib[1] - ib[0])
            if not (eb[0] - TOL <= t.post.energy <= eb[1] + TOL
                    and ib[0] - TOL <= t.post.integrity <= ib[1] + TOL):
                errors += 1
        complexity_bonus = -len(mech.terms) * 0.001
        return errors, total + complexity_bonus

    def _integrity_bounds(self, events: list[Transition],
                          params: ParamStore) -> list[tuple[float, float]]:
        return [evaluate(self.integrity, t.pre, t.action, params) for t in events]

    def revise(self) -> list[dict[str, Any]]:
        """One representative refutation per action, not one per event.

        A refutation names an event, but the verdict is about the action's FORM
        SPACE: the candidate search minimises counted fit errors over *all* of that
        action's events. Repeating it for every pending event repeats an identical
        search thousands of times. So after a rollback the whole action's pending
        queue is cleared -- no form in the library helps it -- and after an accept
        only the events the new form still misses stay pending.
        """
        if not self.validation or not self._pending:
            return []
        entries: list[dict[str, Any]] = []
        while self._pending:
            t = self._pending[0]
            kind = t.action.kind
            events = [e for e in self._fit if e.action.kind is kind]
            incumbent = self.energy[kind]
            integ = self._integrity_bounds(events, self.params)
            before = self._fit_score(incumbent, self.params, events, integ)
            best, best_key = None, None
            for cand in self._candidates(incumbent):
                params = self.params.copy()
                if any(x in GAIN_TERMS for x in cand.terms):
                    for term in cand.terms:
                        if term in GAIN_TERMS:
                            params.reset(_gain_param(term, kind))
                    self._identify_form(cand, params, events)
                # Candidates only re-identify gain terms, which integrity never reads.
                score = self._fit_score(cand, params, events, integ)
                if score >= before:
                    continue
                key = (score[0], round(score[1], 6), -len(cand.terms),
                       sum(1 for x in cand.terms if x == "const"),
                       cand.op, cand.terms, cand.gate or "")
                if best_key is None or key < best_key:
                    best, best_key = (cand, params), key
            if best is None:
                self._pending = [e for e in self._pending if e.action.kind is not kind]
                self.rollbacks += 1
                entries.append(self._journal("rollback", incumbent.id, t.anchor,
                                             "无候选能减少拟合错答，保留原式"))
                continue
            cand, params = best
            real = self._score(self.mechanisms(), self.params)
            trial = self._score(
                [cand if m.id == incumbent.id else m for m in self.mechanisms()], params)
            if trial < real:
                self.energy[kind] = replace(cand, support=(t.anchor,) if t.anchor else ())
                self.params = params
                self.accepts += 1
                entries.append(self._journal(
                    "accept", cand.id, t.anchor,
                    f"{incumbent.op}{incumbent.terms} -> {cand.op}{cand.terms} gate={cand.gate}"))
                self._pending = [
                    e for e in self._pending
                    if e.action.kind is not kind or not holds(self.predict(e.pre, e.action), e.post)
                ]
            else:
                self._pending = [e for e in self._pending if e.action.kind is not kind]
                self.rollbacks += 1
                entries.append(self._journal("rollback", incumbent.id, t.anchor,
                                             "独立验证不优于原式"))
        return entries

    def _score(self, mechs: list[Mechanism], params: ParamStore) -> tuple[int, int, float]:
        errors, coverage, total = 0, 0, 0.0
        integ = next(m for m in mechs if m.target == "integrity")
        for t in self.validation:
            mech = next((m for m in mechs
                         if m.target == "energy" and m.action is t.action.kind), None)
            if mech is None:
                continue
            bounds = self._bounds(mech, integ, t, params)
            coverage += 1
            total += width(bounds)
            if not holds(bounds, t.post):
                errors += 1
        return (-(coverage - errors), errors, round(total, 6))

    def _journal(self, kind: str, target: str, anchor: Anchor | None,
                 reason: str) -> dict[str, Any]:
        entry = {"kind": kind, "target": target, "reason": reason,
                 "anchor": anchor.to_dict() if anchor else None}
        self.journal.append(entry)
        return entry

    # -- reporting -------------------------------------------------------
    def unidentified(self) -> list[dict[str, Any]]:
        """D5: what the events could NOT pin, said out loud instead of guessed."""
        cap = self.params.get("forage_cap")
        r = self.params.get("interaction_radius")
        tau = self.params.get("sensor_tolerance")
        return [
            {"name": "forage_cap",
             "status": "只有下界" if not math.isfinite(cap.hi) else "可识别",
             "lo": cap.lo, "hi": None if not math.isfinite(cap.hi) else cap.hi,
             "cap_binding_events": self._cap_binding,
             "reason": "资源余量恒 <= cap，cap 永不严格绑定（docs/948 §1.3）"},
            {"name": "hazard_stacking", "status": "假设，未检验",
             "k_ge_2_events": self._k_ge_2,
             "reason": "拟合中 k>=2 事件为 0 时，damage*count 的乘法结构无证据"},
            {"name": "interaction_radius",
             "status": "条件识别" if r.pinned else "只有界",
             "lo": None if r.lo == -INF else r.lo,
             "hi": None if r.hi == INF else r.hi,
             "reason": "与 sensor_tolerance 联合识别；tau 只有下界，r 的点值条件于该下界"},
            {"name": "sensor_tolerance", "status": "只有下界",
             "lo": tau.lo, "hi": None if not math.isfinite(tau.hi) else tau.hi,
             "reason": "由成功/失败极值逼出的最小容差，验证事件可继续逼宽"},
        ]

    def to_dict(self) -> dict[str, Any]:
        return {
            "device": "causal_chain_v0.4",
            "mechanisms": [m.to_dict() for m in self.mechanisms()],
            "params": self.params.to_dict(),
            "text": self.explain(),
            "journal": self.journal,
            "refutations": self.refutations,
            "unidentified": self.unidentified(),
            "terms_offered": list(self.terms),
            "counts": {"accepts": self.accepts, "rollbacks": self.rollbacks,
                       "fit_transitions": len(self._fit),
                       "validation_transitions": len(self.validation),
                       "gate_hit_events": len(self._hits),
                       "gate_miss_events": len(self._misses),
                       "cap_binding_events": self._cap_binding,
                       "k_ge_2_events": self._k_ge_2},
        }

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "MechLearner":
        learner = MechLearner(terms=d.get("terms_offered"))
        learner.params = ParamStore.from_dict(d["params"])
        for md in d["mechanisms"]:
            mech = Mechanism.from_dict(md)
            if mech.target == "integrity":
                learner.integrity = mech
            else:
                learner.energy[mech.action] = mech
        learner.journal = list(d.get("journal", ()))
        learner.refutations = list(d.get("refutations", ()))
        counts = d.get("counts", {})
        learner.accepts = counts.get("accepts", 0)
        learner.rollbacks = counts.get("rollbacks", 0)
        learner._cap_binding = counts.get("cap_binding_events", 0)
        learner._k_ge_2 = counts.get("k_ge_2_events", 0)
        return learner