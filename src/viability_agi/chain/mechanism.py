"""Mechanism edges: a writable structural form whose parameters are counted brackets.

docs/948 replaces "region -> interval" with "form + parameters". An edge no longer
stores an answer per region; it stores a *composition* and the parameters are shared
across actions. Two consequences the interval representation could not have:

  * deleting a term from a ``min`` yields a sound upper bound, so the fallback is
    COMPUTED from the surviving structure instead of looked up in a parent region
    that a carve-out has already emptied (docs/931 §2, docs/948 §2.3);
  * a parameter pinned by one action's events survives the deletion of that action's
    mechanism, because it lives in the shared store with its own anchors.

Nothing here estimates anything. A parameter is the intersection of inequalities
forced by concrete anchored events; an empty intersection refutes the FORM.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any, Iterable

from ..environment import ActionType, Observation
from .types import Anchor

INF = math.inf
TOL = 1e-9

# -- docs/1609: per-resource certification accounts (DEFAULT OFF) ----------------
# The global account lets resource A's hit raise the lower bound used to certify
# resource B.  docs/1579/1585 gave the constructive witness: a food-12 hit pushed
# the global lower account 0.600 -> 0.8137, which then certified food-10 whose true
# radius is 0.603, producing 9 consecutive false certifications.  docs/1587 showed
# that reading each resource's OWN account removes that channel on three bands
# (133,677 certifications, 0 wrong) while certifying MORE, not fewer.
#
# This flag only changes WHICH KEY the edges are read from / written to.  With the
# flag off (the default) every path below is byte-identical to the previous
# behaviour: `_edge_key` returns the bare name, so the store keys, the monotone
# `tighten` semantics, TOL and the three-way gate shape are all untouched.
PER_RESOURCE_GATE = False

# Prior used when a resource has no account of its own.  Falling back to the
# GLOBAL account would re-introduce the very pollution this flag removes, so the
# fallback is the prior (docs/1609 s1, contract lock L4).
PER_RESOURCE_PRIOR_HIT = 0.0
PER_RESOURCE_PRIOR_MISS = INF


def _edge_key(base: str, eid: str | None = None) -> str:
    """Namespaced key for per-resource accounts; identity when flag is off."""
    if PER_RESOURCE_GATE and eid is not None:
        return f"{base}@{eid}"
    return base


@dataclass(frozen=True)
class Param:
    """A counted bracket. ``hi == INF`` means only a lower bound was ever forced."""

    name: str
    lo: float = -INF
    hi: float = INF
    lo_anchor: Anchor | None = None
    hi_anchor: Anchor | None = None
    note: str = ""

    @property
    def identified(self) -> bool:
        return math.isfinite(self.lo) and math.isfinite(self.hi)

    @property
    def pinned(self) -> bool:
        return self.identified and abs(self.hi - self.lo) <= TOL

    def value(self) -> float:
        """Current estimate. An unbounded side falls back to the bounded one."""
        if self.identified:
            return (self.lo + self.hi) / 2.0
        if math.isfinite(self.lo):
            return self.lo
        if math.isfinite(self.hi):
            return self.hi
        return 0.0

    def show(self) -> str:
        lo = "-inf" if self.lo == -INF else f"{self.lo:.4f}"
        hi = "+inf" if self.hi == INF else f"{self.hi:.4f}"
        tag = "钉死" if self.pinned else ("可识别" if self.identified else "只有界")
        return f"{self.name}=[{lo},{hi}] {tag}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "lo": None if self.lo == -INF else self.lo,
            "hi": None if self.hi == INF else self.hi,
            "lo_anchor": self.lo_anchor.to_dict() if self.lo_anchor else None,
            "hi_anchor": self.hi_anchor.to_dict() if self.hi_anchor else None,
            "identified": self.identified, "pinned": self.pinned, "note": self.note,
            "self_report": self.self_report(),  # D5 v2: 识别状态自报告
        }

    def self_report(self) -> str:
        """D5 v2: 报告参数的识别状态（docs/969）。
        
        Returns:
            - "fully_identified": 有上下界
            - "lower-bound-only": 只有下界
            - "upper-bound-only": 只有上界
            - "untested": 无界
        """
        has_lo = math.isfinite(self.lo)
        has_hi = math.isfinite(self.hi)
        
        if has_lo and has_hi:
            return "fully_identified"
        elif has_lo and not has_hi:
            return "lower-bound-only"
        elif not has_lo and has_hi:
            return "upper-bound-only"
        else:
            return "untested"

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "Param":
        return Param(
            name=d["name"],
            lo=-INF if d["lo"] is None else float(d["lo"]),
            hi=INF if d["hi"] is None else float(d["hi"]),
            lo_anchor=Anchor(**d["lo_anchor"]) if d.get("lo_anchor") else None,
            hi_anchor=Anchor(**d["hi_anchor"]) if d.get("hi_anchor") else None,
            note=d.get("note", ""),
        )


class ParamStore:
    """Shared across every mechanism. This is where inheritance now lives."""

    def __init__(self, params: Iterable[Param] = ()) -> None:
        self._p: dict[str, Param] = {p.name: p for p in params}

    def get(self, name: str) -> Param:
        return self._p.get(name, Param(name))

    def value(self, name: str) -> float:
        return self.get(name).value()

    def names(self) -> list[str]:
        return sorted(self._p)

    def all(self) -> list[Param]:
        return [self._p[k] for k in self.names()]

    def tighten(self, name: str, lo: float | None = None, hi: float | None = None,
                anchor: Anchor | None = None, note: str = "") -> Param:
        """Intersect one more inequality. Monotone: a bracket never widens here."""
        old = self.get(name)
        new_lo = old.lo if lo is None else max(old.lo, lo)
        new_hi = old.hi if hi is None else min(old.hi, hi)
        lo_anchor = old.lo_anchor
        hi_anchor = old.hi_anchor
        if lo is not None and new_lo > old.lo:
            lo_anchor = anchor
        if hi is not None and new_hi < old.hi:
            hi_anchor = anchor
        merged = Param(name, new_lo, new_hi, lo_anchor, hi_anchor,
                       note or old.note)
        self._p[name] = merged
        return merged

    def copy(self) -> "ParamStore":
        return ParamStore(list(self._p.values()))

    def put(self, param: Param) -> Param:
        """Overwrite a DERIVED quantity, recomputed from the whole evidence set.

        ``tighten`` intersects inequalities and is monotone. A derived quantity
        (the gate edges, a ceiling read off a plateau) is a function of all the
        evidence so far and can move either way as evidence arrives; intersecting
        it would produce an inverted bracket. Never use this for a primary claim.
        """
        self._p[param.name] = param
        return param

    def reset(self, name: str) -> None:
        """Drop a bracket so a candidate form re-identifies it from its own events."""
        self._p.pop(name, None)

    def to_dict(self) -> dict[str, Any]:
        return {k: self._p[k].to_dict() for k in self.names()}

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "ParamStore":
        return ParamStore([Param.from_dict(v) for v in d.values()])


# -- the term library -------------------------------------------------------------
# sign: what deleting the term does to the value. "nonneg" / "nonpos" / "unknown".
# kind: "real" terms exist in the world; "decoy" terms do not and must be rejected
#       by counted parsimony (docs/948 §3.2, judged by D4).
TERM_LIBRARY: dict[str, dict[str, str]] = {
    "const":       {"sign": "unknown", "kind": "real"},
    "headroom":    {"sign": "nonneg",  "kind": "real"},
    "rem_nearest": {"sign": "nonneg",  "kind": "real"},
    "rest_gain":   {"sign": "nonneg",  "kind": "real"},
    "move_cost":   {"sign": "nonpos",  "kind": "real"},
    "hazard_count": {"sign": "unknown", "kind": "real"},
    "integrity":   {"sign": "unknown", "kind": "real"},  # Fixed: was incorrectly marked as decoy
    "粮余低于10":  {"sign": "unknown", "kind": "decoy"},
    "粮余低于20":  {"sign": "unknown", "kind": "decoy"},
    "step奇偶":    {"sign": "unknown", "kind": "decoy"},
}

# -- docs/1627: OUT-walk energy guard, src expression (DEFAULT OFF, ZERO WIRING) --
# The scripts-layer InvariantChainAgent gained this guard in docs/1622/1624 and
# it was confirmed on two NEW bands in docs/1627 (N +7 / O +18, zero regression,
# CI excludes 0). This is the same semantics expressed as a pure src function so
# a future wiring decision has a machine-checkable object. NOTHING in src calls
# it yet (contract lock K1); adding it cannot change default behaviour.
OUT_ENERGY_GUARD = False
OUT_GUARD_MARGIN_DEFAULT = 10.0


def out_walk_energy_ok(energy: float, dist: float, max_move: float,
                       passive: float, move_cost: float,
                       margin: float = OUT_GUARD_MARGIN_DEFAULT) -> bool:
    """True iff walking `dist` leaves projected energy above `margin`.

    Verbatim semantics of the scripts guard (invariant_chain_agent, docs/1622):
      k    = ceil(dist / max_move)
      proj = energy - k * (passive + move_cost)
      ok   = proj > margin          (the guard BLOCKS when proj <= margin)
    Uses only proprioception (energy, costs) and the navigation distance.
    """
    k = math.ceil(dist / max(max_move, 1e-9))
    proj = float(energy) - k * (float(passive) + float(move_cost))
    return proj > margin


# -- docs/1617: information-gain term, kept OUT of TERM_LIBRARY (DEFAULT OFF) ----
# docs/1616 measured that the mechanism mode is structurally static: the term
# library has no quantity describing what moving DISCOVERS, so with an empty
# starting view (sensor_radius == START_CLEAR_RADIUS == 4.0) a MOVE is pure
# energy loss in simulation and FORAGE always wins.
#
# This term is deliberately NOT added to TERM_LIBRARY: MechLearner defaults
# self.terms = tuple(TERM_LIBRARY) (mechlearn.py:59), so adding a key there would
# enlarge the candidate search space and change learning results EVEN WITH THE
# FLAG OFF. That risk was identified before running (docs/1617 s4, lock K2) and
# the pre-declared fallback is used: a separate extension table.
NOVELTY_TERM_ENABLED = False
NOVELTY_LIBRARY: dict[str, dict[str, str]] = {
    "novelty_gain": {"sign": "nonneg", "kind": "real"},
}

# Density prior tiers (docs/1617 s3, frozen before running). P2 knows the world's
# resource count and is therefore NEAR-ORACLE: it is a control only and must never
# be presented as an adoption candidate.
NOVELTY_PRIORS = ("off", "P0", "P1", "P2")

# Arena extents are agent-knowable constants (the world is a fixed 20x20 arena),
# NOT hidden truth. Kept as module constants so the quadrature is deterministic.
WORLD_W = 20.0
WORLD_H = 20.0


def swept_area(positions, radius: float) -> float:
    """Union area of sensing discs at the agent's OWN visited positions.

    Grid quadrature over the arena; uses only positions the agent itself has
    occupied, never world resource truth. Deterministic.
    """
    if not positions or radius <= 0.0:
        return 0.0
    step = max(radius / 4.0, 0.25)
    n = 0
    x = 0.0
    while x <= WORLD_W:
        y = 0.0
        while y <= WORLD_H:
            if any(math.hypot(x - px, y - py) <= radius for px, py in positions):
                n += 1
            y += step
        x += step
    return n * step * step


def novelty_bounds(obs, sim_pos, visited, radius: float, prior: str,
                   arena_wh: tuple[float, float] = (20.0, 20.0),
                   resource_count_hint: int | None = None) -> tuple[float, float]:
    """Expected NEWLY visible resources from moving to sim_pos: [lo, hi].

    ONLY agent-available inputs (docs/1617 lock K3):
      * obs.visible_resources  -- what it has actually seen
      * visited                -- its own position history
      * radius, arena_wh       -- arena constants / calibrated sensor radius
    It never reads env.config.resources or any unobserved resource coordinate.

    rho is estimated from the agent's OWN sightings over its OWN swept area.
    The decision uses the LOWER bound (conservative). Under P0 an agent that has
    never seen a resource gets rho_lo = 0, hence novelty_gain = 0 -- the honest
    cold-start limitation pre-declared in docs/1617 s3.
    """
    if prior == "off" or not NOVELTY_TERM_ENABLED:
        return (0.0, 0.0)
    w, h = arena_wh
    area_total = w * h
    seen_ids = {getattr(r, "entity_id", id(r)) for r in obs.visible_resources}
    a_old = swept_area(visited, radius)
    a_new = swept_area(list(visited) + [sim_pos], radius)
    newly = max(0.0, a_new - a_old)
    if newly <= 0.0:
        return (0.0, 0.0)
    if a_old > 0.0 and seen_ids:
        rho_lo = len(seen_ids) / max(a_old, 1e-9) * 0.5   # conservative halving
        rho_hi = len(seen_ids) / max(a_old, 1e-9) * 2.0
    else:
        rho_lo, rho_hi = 0.0, 0.0
    if prior == "P1":
        rho_lo = max(rho_lo, 1.0 / area_total)          # existence only
        rho_hi = max(rho_hi, 1.0 / area_total)
    elif prior == "P2":
        if resource_count_hint:
            rho_lo = max(rho_lo, resource_count_hint / area_total)
            rho_hi = max(rho_hi, resource_count_hint / area_total)
    return (rho_lo * newly, rho_hi * newly)


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def gate_edges(params: ParamStore, eid: str | None = None) -> tuple[float, float]:
    """The observable decision boundary, in counted distances.

    ``hit_edge``  = the largest distance at which we may still say "certainly lands".
                    A miss observed at d forces hit_edge <= d.
    ``miss_edge`` = the smallest distance at which we may say "certainly misses".
                    A bite observed at d forces miss_edge >= d.

    The true interaction_radius is NOT recoverable from noisy entity positions, so it
    is never claimed here (docs/948 §1.3, docs/958 §2). These two edges are what the
    events actually pin, and each carries the anchor that forced it.
    
    docs/958: When sensor_tolerance (τ) is bounded from both sides (via active
    exploration), the edges become intervals. We return the CONSERVATIVE values:
    - hit_edge: the LOWER bound (most restrictive, least likely to false-positive)
    - miss_edge: the UPPER bound (most restrictive, least likely to false-negative)
    This ensures the gate only claims certainty when it's justified by bounded τ.

    docs/1609: with ``PER_RESOURCE_GATE`` on and ``eid`` given, the edges are read
    from that resource's OWN account; a resource with no account falls back to the
    PRIOR, never to the global account (which is the pollution channel).  With the
    flag off (default) this function is byte-identical to the previous behaviour.
    """
    hit = params.get(_edge_key("gate_hit_edge", eid))
    miss = params.get(_edge_key("gate_miss_edge", eid))
    # When edges are intervals, use the conservative bounds
    # hit_edge.lo is the most restrictive (smallest certain-hit distance)
    # miss_edge.hi is the most restrictive (largest certain-miss distance)
    hit_val = hit.lo if math.isfinite(hit.lo) else hit.value()
    miss_val = miss.hi if math.isfinite(miss.hi) else miss.value()
    if PER_RESOURCE_GATE and eid is not None:
        names = params.names()
        if _edge_key("gate_hit_edge", eid) not in names:
            hit_val = PER_RESOURCE_PRIOR_HIT
        if _edge_key("gate_miss_edge", eid) not in names:
            miss_val = PER_RESOURCE_PRIOR_MISS
    return (hit_val, miss_val)


def plausible_resources(obs: Observation, params: ParamStore) -> list[Any]:
    _, miss_edge = gate_edges(params)
    return [
        e for e in obs.visible_resources
        if (e.remaining_energy or 0.0) > 0.0
        and _distance(obs.position, (e.x, e.y)) <= miss_edge + TOL
    ]


def nearest_resource(obs: Observation) -> Any | None:
    live = [e for e in obs.visible_resources if (e.remaining_energy or 0.0) > 0.0]
    if not live:
        return None
    return min(live, key=lambda e: _distance(obs.position, (e.x, e.y)))


def resource_gate(obs: Observation, params: ParamStore) -> str:
    """Three-way, not two-way: between the edges the sensor cannot resolve."""
    target = nearest_resource(obs)
    if target is None:
        return "miss"
    d = _distance(obs.position, (target.x, target.y))
    # docs/1609: with the flag on, judge the target by ITS OWN account.
    eid = getattr(target, "entity_id", None) if PER_RESOURCE_GATE else None
    hit_edge, miss_edge = gate_edges(params, eid)
    # Strict on the hit side: when the counted extremes cross, hit_edge lands exactly
    # on an observed MISS, and calling that a certain hit would be a known error.
    if d < hit_edge - TOL:
        return "hit"
    if d > miss_edge + TOL:
        return "miss"
    return "ambiguous"


def hazard_counts(obs: Observation, position: tuple[float, float],
                  params: ParamStore) -> tuple[int, int]:
    hit_edge, miss_edge = gate_edges(params)
    ds = [_distance(position, (h.x, h.y)) for h in obs.visible_hazards]
    return (sum(1 for d in ds if d < hit_edge - TOL),
            sum(1 for d in ds if d <= miss_edge + TOL))


def post_position(obs: Observation, action: Any, params: ParamStore) -> tuple[float, float]:
    if action.kind is not ActionType.MOVE:
        return obs.position
    limit = params.value("max_move_distance")
    dx, dy = action.dx, action.dy
    norm = math.hypot(dx, dy)
    if limit > 0 and norm > limit:
        dx, dy = dx * limit / norm, dy * limit / norm
    # An unbounded world edge means "no clamp", not "clamp at the lower bound":
    # the largest coordinate ever seen is evidence about the edge, not the edge.
    w = params.get("world_width").hi
    h = params.get("world_height").hi
    return (min(w, max(0.0, obs.position[0] + dx)) if math.isfinite(w)
            else max(0.0, obs.position[0] + dx),
            min(h, max(0.0, obs.position[1] + dy)) if math.isfinite(h)
            else max(0.0, obs.position[1] + dy))


def base_energy(obs: Observation, params: ParamStore) -> tuple[float, float]:
    p = params.get("passive")
    hi = obs.energy - p.lo if math.isfinite(p.lo) else obs.energy
    lo = obs.energy - p.hi if math.isfinite(p.hi) else 0.0
    return (max(0.0, lo), max(0.0, hi))


def term_interval(name: str, obs: Observation, kind: ActionType,
                  params: ParamStore) -> tuple[float, float]:
    """Value of one term as an interval. Unknown terms are wide, not guessed."""
    if name == "const":
        c = params.get(f"const_{kind.value}")
        return (c.lo if math.isfinite(c.lo) else -1e6,
                c.hi if math.isfinite(c.hi) else 1e6)
    if name == "move_cost":
        p = params.get("move_cost")
        return (-(p.hi if math.isfinite(p.hi) else 1e6),
                -(p.lo if math.isfinite(p.lo) else 0.0))
    if name == "rest_gain":
        p = params.get("rest_gain")
        return (max(0.0, p.lo) if math.isfinite(p.lo) else 0.0,
                p.hi if math.isfinite(p.hi) else 1e6)
    if name == "headroom":
        lo, hi = base_energy(obs, params)
        m = params.get("max_energy")
        cap_hi = m.hi if math.isfinite(m.hi) else 1e6
        return (max(0.0, cap_hi - hi), max(0.0, cap_hi - lo))
    if name == "rem_nearest":
        target = nearest_resource(obs)
        if target is None:
            return (0.0, 0.0)
        return (target.remaining_energy or 0.0, target.remaining_energy or 0.0)
    if name == "integrity":
        return (obs.integrity, obs.integrity)
    if name == "step奇偶":
        return (float(obs.step % 2), float(obs.step % 2))
    if name in ("粮余低于10", "粮余低于20"):
        cut = 10.0 if name == "粮余低于10" else 20.0
        target = nearest_resource(obs)
        rem = (target.remaining_energy or 0.0) if target else 0.0
        flag = 1.0 if rem < cut else 0.0
        scale = params.value(f"decoy_{name}")
        return (flag * scale, flag * scale)
    raise ValueError(f"unknown term: {name}")


@dataclass(frozen=True)
class Mechanism:
    """One action, one target, one writable form."""

    id: str
    action: ActionType | None   # None = applies to every action (integrity)
    target: str                 # "energy" | "integrity"
    op: str                     # "sum" | "min"
    terms: tuple[str, ...]
    gate: str | None = None     # None | "resource"
    support: tuple[Anchor, ...] = ()
    refutations: tuple[Anchor, ...] = ()
    origin: str = "induced"

    def with_terms(self, terms: tuple[str, ...], op: str | None = None,
                   gate: str | None = None) -> "Mechanism":
        return replace(self, terms=tuple(terms), op=op or self.op,
                       gate=self.gate if gate is None else gate,
                       support=(), refutations=())

    def delete_term(self, name: str) -> "Mechanism | None":
        """docs/948 §2.3. A min-term deletion is sound; an unknown-sign sum term
        is not, and must abstain rather than emit a bound that could be wrong."""
        if name not in self.terms:
            return self
        rest = tuple(t for t in self.terms if t != name)
        if not rest:
            return None
        if self.op == "min":
            return replace(self, terms=rest)
        sign = TERM_LIBRARY.get(name, {}).get("sign", "unknown")
        if sign == "unknown":
            return None
        return replace(self, terms=rest)

    def sentence(self, params: ParamStore) -> str:
        body = f" {self.op} ".join(self.terms) if self.terms else "0"
        gate = f"，门[{self.gate}]" if self.gate else ""
        used = sorted({p for t in self.terms
                       for p in _params_of(t, self.action or ActionType.SENSE)})
        detail = "；".join(params.get(p).show() for p in used)
        who = self.action.value.upper() if self.action else "ALL"
        return f"{self.id} {who} {self.target} ← {body}{gate}  ({detail})"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "action": self.action.value if self.action else None,
            "target": self.target,
            "op": self.op, "terms": list(self.terms), "gate": self.gate,
            "support": [a.to_dict() for a in self.support],
            "refutations": [a.to_dict() for a in self.refutations],
            "origin": self.origin,
        }

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "Mechanism":
        return Mechanism(
            id=d["id"],
            action=ActionType(d["action"]) if d.get("action") else None,
            target=d["target"],
            op=d["op"], terms=tuple(d["terms"]), gate=d.get("gate"),
            support=tuple(Anchor(**a) for a in d.get("support", ())),
            refutations=tuple(Anchor(**a) for a in d.get("refutations", ())),
            origin=d.get("origin", "induced"),
        )


def _params_of(term: str, kind: ActionType) -> tuple[str, ...]:
    if term == "const":
        return (f"const_{kind.value}",)
    if term == "headroom":
        return ("passive", "max_energy")
    if term in ("move_cost", "rest_gain"):
        return (term,)
    if term in ("粮余低于10", "粮余低于20"):
        return (f"decoy_{term}",)
    return ()


def combine(op: str, intervals: list[tuple[float, float]]) -> tuple[float, float]:
    if not intervals:
        return (0.0, 0.0)
    if op == "min":
        return (min(a for a, _ in intervals), min(b for _, b in intervals))
    return (sum(a for a, _ in intervals), sum(b for _, b in intervals))


def evaluate_energy(mech: Mechanism, obs: Observation, action: Any,
                    params: ParamStore) -> tuple[float, float]:
    base_lo, base_hi = base_energy(obs, params)
    intervals = [term_interval(t, obs, action.kind, params) for t in mech.terms]
    gain_lo, gain_hi = combine(mech.op, intervals)

    if mech.gate == "resource":
        state = resource_gate(obs, params)
        if state == "miss":
            gain_lo = gain_hi = 0.0
        elif state == "ambiguous":
            near = plausible_resources(obs, params)
            cap = params.get("forage_cap")
            cap_hi = cap.hi if math.isfinite(cap.hi) else 1e6
            rem_hi = max((e.remaining_energy or 0.0) for e in near) if near else 0.0
            _, head_hi = term_interval("headroom", obs, action.kind, params)
            gain_lo, gain_hi = 0.0, max(0.0, min(cap_hi, rem_hi, head_hi))

    m = params.get("max_energy")
    hi_cap = m.hi if math.isfinite(m.hi) else 1e6
    lo = min(hi_cap, max(0.0, base_lo + gain_lo))
    hi = min(hi_cap, max(0.0, base_hi + gain_hi))
    return (lo, hi)


def evaluate_integrity(mech: Mechanism, obs: Observation, action: Any,
                       params: ParamStore) -> tuple[float, float]:
    if "hazard_count" not in mech.terms:
        return (obs.integrity, obs.integrity)
    pos = post_position(obs, action, params)
    k_lo, k_hi = hazard_counts(obs, pos, params)
    d = params.get("hazard_damage")
    d_lo = max(0.0, d.lo) if math.isfinite(d.lo) else 0.0
    d_hi = d.hi if math.isfinite(d.hi) else 1e6
    m = params.get("max_integrity")
    hi_cap = m.hi if math.isfinite(m.hi) else 1e6
    lo = min(hi_cap, max(0.0, obs.integrity - d_hi * k_hi))
    hi = min(hi_cap, max(0.0, obs.integrity - d_lo * k_lo))
    return (lo, hi)


def evaluate(mech: Mechanism, obs: Observation, action: Any,
             params: ParamStore) -> tuple[float, float]:
    if mech.target == "energy":
        return evaluate_energy(mech, obs, action, params)
    return evaluate_integrity(mech, obs, action, params)


def predict(mechs: Iterable[Mechanism], obs: Observation, action: Any,
            params: ParamStore) -> dict[str, tuple[float, float]] | None:
    out: dict[str, tuple[float, float]] = {}
    for mech in mechs:
        if mech.action is not None and mech.action is not action.kind:
            continue
        out[mech.target] = evaluate(mech, obs, action, params)
    if "energy" not in out or "integrity" not in out:
        return None
    return out


def holds(bounds: dict[str, tuple[float, float]], post: Observation) -> bool:
    elo, ehi = bounds["energy"]
    ilo, ihi = bounds["integrity"]
    return (elo - TOL <= post.energy <= ehi + TOL
            and ilo - TOL <= post.integrity <= ihi + TOL)


def width(bounds: dict[str, tuple[float, float]]) -> float:
    elo, ehi = bounds["energy"]
    ilo, ihi = bounds["integrity"]
    return (ehi - elo) + (ihi - ilo)