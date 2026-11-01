"""Spatial episodic memory for the neural individual (v0.5, docs/27 §5.3).

The tabular era's ablation assigned the largest single clean-world gain to
spatial memory (docs/19 §3: removing it cost 55 steps and all 80 worlds) —
not to the world model. The neural v0.4 individual reproduced the tabular
pattern without it: predictive vetoes bought safety where hazards are
predictable, while clean survival sat exactly at the reflex floor.

This module restores the missing organ, in the tabular architecture's shape:
memory shapes the *desired* action (where the body wants to go); the world
model keeps its veto role and never sees memory content (no sensor-boundary
breach — memory entries are built only from received Observations).

Mechanics mirror the tabular contract (docs/17 §2 R2):
* track by ``entity_id``, using the global coordinates Observations provide;
* exponential confidence decay since ``last_seen`` (a remembered meal may have
  been eaten), no unbounded history;
* fully episodic: ``clear()`` on every world change, like the body's stride.
"""

from __future__ import annotations

import math

import numpy as np

from ..environment import Observation
from .reflex import FORAGE_INDEX, REST_INDEX, sector_for

DECAY_TAU = 150.0        # steps; confidence halves every ~104 steps (docs/32 §4 grid anchor)
CONFIDENCE_FLOOR = 0.15  # below this a memory is no longer actionable
MAX_ENTRIES = 64
TRIP_GATE = 2.0          # a meal must cover trip_gate x trip_cost + trip_margin
TRIP_MARGIN = 5.0
TRIP_CONFIDENCE = 0.5
WALK_COST_PER_UNIT = 2.5  # docs/03: a step costs 1.0 standing, 2.5 walking


class SpatialMemory:
    def __init__(
        self,
        decay_tau: float = DECAY_TAU,
        trip_gate: float = TRIP_GATE,
        trip_margin: float = TRIP_MARGIN,
        trip_confidence: float = TRIP_CONFIDENCE,
        walk_cost_per_unit: float = WALK_COST_PER_UNIT,
        wander_memory: bool = False,
    ) -> None:
        self._resources: dict[str, tuple[float, float, int, float, float]] = {}
        # entity_id -> (x, y, last_seen_step, confidence, remaining_energy)
        # Behavioral memory parameters (docs/32 §4): the defaults are the
        # registered v0.5 values and reproduce the old hard-coded behavior
        # bitwise; evaluation overrides them through the CLI, never through a
        # checkpoint — memory parameters are behavior, not weights.
        self.decay_tau = float(decay_tau)
        self.trip_gate = float(trip_gate)
        self.trip_margin = float(trip_margin)
        self.trip_confidence = float(trip_confidence)
        self.walk_cost_per_unit = float(walk_cost_per_unit)
        # docs/58 (queue 2): the wander-fallback memory-guidance switch. False
        # — the registered default — keeps desired_index's wander branch bit
        # for bit (the blind walk and the docs/52 counter semantics
        # untouched); True redirects the wander heading to the most confident
        # believed resource (wander_heading below). A behavior switch through
        # the constructor/CLI only, never a checkpoint weight, same contract
        # as the trip parameters above.
        self.wander_memory = bool(wander_memory)
        # docs/52 branch census: seven diagnostic counters over desired_index's
        # decision paths (visible-food direct return, affordable_meal calls,
        # per-candidate cost/confidence rejections, memory-target execution,
        # rest/wander fallbacks). Pure observation: integer increments only,
        # never read by any decision, never touching the random stream — the
        # instrumented behavior is bit-identical to the registered behavior
        # (acceptance: replayed action sequences match the logged ones, the
        # h1b5_branch_census replay). They are PER-LIFE state: initialized
        # here and wiped in clear(), the per-life reset entry
        # (NeuralIndividual.reset() -> SpatialMemory.clear()) — the docs/44
        # P0 lesson applied before any state was written.
        self.reset_branch_counters()

    def reset_branch_counters(self) -> None:
        """Zero the docs/52 branch-census counters (per-life diagnostic
        state; docs/44 P0: new state must be wiped on the per-life reset
        path). Called from __init__ and clear()."""
        self.branch_visible_food_direct = 0
        self.branch_affordable_called = 0
        self.branch_rejected_cost = 0
        self.branch_rejected_confidence = 0
        self.branch_memory_target_executed = 0
        self.branch_rest_fallback = 0
        self.branch_wander_fallback = 0
        # docs/58: the wander-fallback split, meaningful only when
        # wander_memory is on (guided + blind == wander_fallback). When the
        # switch is off the blind walk takes the registered path and NEITHER
        # counter moves, so a BASE arm's census numbers stay directly
        # comparable with the published docs/52 table.
        self.branch_wander_memory_guided = 0
        self.branch_wander_blind = 0

    def clear(self) -> None:
        self._resources.clear()
        # docs/52: the branch counters are per-life diagnostic state and
        # clear() is the per-life reset entry, so they are wiped here together
        # with the memory content (docs/44 P0 lesson: no state leaks across
        # lives — each life is an independent counting unit).
        self.reset_branch_counters()

    def observe(self, observation: Observation) -> None:
        step = observation.step
        alive: dict[str, tuple[float, float, int, float]] = {}
        seen_ids = set()
        for entity in observation.visible_resources:
            seen_ids.add(entity.entity_id)
            alive[entity.entity_id] = (
                entity.x, entity.y, step, 1.0, entity.remaining_energy or 0.0,
            )
        for entity_id, record in self._resources.items():
            if entity_id in seen_ids:
                continue
            x, y, last_seen, _conf, remaining = record
            confidence = math.exp(-(step - last_seen) / self.decay_tau)
            if confidence >= CONFIDENCE_FLOOR:
                alive[entity_id] = (x, y, last_seen, confidence, remaining)
        # Bound the history: keep the most confident entries.
        if len(alive) > MAX_ENTRIES:
            keep = sorted(alive.items(), key=lambda item: -item[1][3])[:MAX_ENTRIES]
            alive = dict(keep)
        self._resources = alive

    def observe_sensed(self, position: tuple[float, float], resources: list, step: int) -> None:
        """Update from a worker's sensed payload — same contract as
        :meth:`observe` for the collection path, where the parent sees
        compact (position, resource tuples) rather than Observation objects."""
        alive: dict[str, tuple[float, float, int, float]] = {}
        for entity_id, x, y, remaining in resources:
            if remaining and remaining > 0.0:
                alive[entity_id] = (x, y, step, 1.0, float(remaining))
        for entity_id, record in self._resources.items():
            if entity_id in alive:
                continue
            x, y, last_seen, _conf, remaining = record
            confidence = math.exp(-(step - last_seen) / self.decay_tau)
            if confidence >= CONFIDENCE_FLOOR:
                alive[entity_id] = (x, y, last_seen, confidence, remaining)
        if len(alive) > MAX_ENTRIES:
            keep = sorted(alive.items(), key=lambda item: -item[1][3])[:MAX_ENTRIES]
            alive = dict(keep)
        self._resources = alive

    def desired_index(self, vec: np.ndarray, position: tuple[float, float]) -> int:
        """The memory-guided desired action: visible food first (innate
        reflex), then the nearest believed food, then rest/wander.

        docs/52 branch census: every call lands in exactly one of the four
        OUTCOME branches — visible-food direct return, memory-target
        execution, rest fallback, wander fallback — and the corresponding
        counter records which (mutually exclusive, one increment per call).
        The increments sit beside the returns and are never read by any
        decision, so this function's behavior is unchanged."""
        for slot in range(8):
            base = 4 + slot * 3
            dx, dy, remaining = vec[base], vec[base + 1], vec[base + 2]
            if remaining <= 0.0:
                break  # slots are distance-sorted; an empty slot ends the run
            self.branch_visible_food_direct += 1
            if abs(dx) < 0.12 and abs(dy) < 0.12:
                return FORAGE_INDEX
            return sector_for(dx, dy)
        self.branch_affordable_called += 1
        believed = self.affordable_meal(position)
        if believed is not None:
            self.branch_memory_target_executed += 1
            return sector_for(believed[0] - position[0], believed[1] - position[1])
        if vec[2] > 0.75:
            self.branch_rest_fallback += 1
            return REST_INDEX
        self.branch_wander_fallback += 1
        # docs/58 (queue 2): the memory-guided wander heading. The trip
        # economics above stay untouched — by the time control reaches this
        # branch affordable_meal found nothing worth a COMMITTED expedition,
        # but the body is already walking either way, so the guided heading
        # costs the same steps as the blind one and only changes the direction
        # (the sunk-cost asymmetry that separates this from the docs/48
        # losing-expedition mechanism). The switch-off path below is the
        # registered blind walk bit for bit, new counters included.
        if self.wander_memory:
            heading = self.wander_heading(position)
            if heading is not None:
                self.branch_wander_memory_guided += 1
                return heading
            self.branch_wander_blind += 1
        return int(vec[36] * 300) % 8

    def wander_heading(self, observation_position: tuple[float, float]) -> int | None:
        """The memory-guided wander heading as a reflex sector index, or None
        when the memory holds no food belief worth steering toward. Pure read
        over ``_resources`` — no mutation, no RNG, no decision-path reads.

        docs/58 preregistration, two filters only (no new parameters):
        ``remaining > 0`` — a belief whose charge ran out is not food (and in
        this world a depleted resource vanishes from the observations entirely,
        environment._observe, so such a belief is stale by construction); and
        ``confidence >= trip_confidence`` — the same registered bar the trip
        economics use for "a belief you may act on" (halflife ~104 steps under
        the registered tau, so stale beliefs age out on their own). Among the
        qualifying beliefs the HIGHEST-CONFIDENCE one is the goal — the most
        recently seen belief is the least likely to have been eaten meanwhile.
        Ties break deterministically: nearest first, then the smaller
        entity_id (so dict iteration order can never reach the behavior). No
        qualifying belief -> None and the caller keeps the registered blind
        walk. The sector geometry is sector_for(dx, dy), the same heading
        math the visible-food and memory-target branches use (a degenerate
        zero-displacement goal resolves to sector 0, exactly as sector_for
        defines it)."""
        best_key: tuple[float, float, str] | None = None
        best_xy: tuple[float, float] | None = None
        px, py = observation_position
        for entity_id, (x, y, _step, confidence, remaining) in self._resources.items():
            if remaining <= 0.0 or confidence < self.trip_confidence:
                continue
            key = (-confidence, math.hypot(x - px, y - py), entity_id)
            if best_key is None or key < best_key:
                best_key, best_xy = key, (x, y)
        if best_xy is None:
            return None
        return sector_for(best_xy[0] - px, best_xy[1] - py)

    def consume_near(self, position: tuple[float, float], radius: float = 0.6) -> int:
        """Drop beliefs within ``radius`` of a successful forage: a cell whose
        charge was just taken no longer holds food. Without this, the body
        walks back to empty cells until it starves (docs/08 §4, the tabular
        note_forage lesson)."""
        px, py = position
        dead = [
            entity_id
            for entity_id, (x, y, _step, _conf, _remaining) in self._resources.items()
            if math.hypot(x - px, y - py) <= radius
        ]
        for entity_id in dead:
            del self._resources[entity_id]
        return len(dead)

    def believed_nearest_resource(
        self, position: tuple[float, float]
    ) -> tuple[float, float] | None:
        """Global coordinates of the nearest believed resource, or None."""
        best: tuple[float, float] | None = None
        best_distance = float("inf")
        px, py = position
        for x, y, _step, _confidence, _remaining in self._resources.values():
            distance = math.hypot(x - px, y - py)
            if distance < best_distance:
                best, best_distance = (x, y), distance
        return best

    def affordable_meal(self, position: tuple[float, float]) -> tuple[float, float] | None:
        """The nearest believed meal whose expected gain justifies the trip.

        Walking costs ``walk_cost_per_unit`` per unit distance in this world
        (docs/03: a step costs 1.0 standing, 2.5 walking, and delivers one
        unit of distance). A meal is worth the walk only if its believed
        remaining energy covers the round trip with margin — otherwise the
        body burns more getting there than the meal contains, which is how
        memory-guided foraging becomes memory-guided starvation (v0.5 ablation:
        no trip check meant clean survival BELOW the memoryless floor)."""
        best: tuple[float, float] | None = None
        best_distance = float("inf")
        px, py = position
        for x, y, _step, confidence, remaining in self._resources.values():
            distance = math.hypot(x - px, y - py)
            if distance >= best_distance:
                continue
            trip_cost = distance * self.walk_cost_per_unit
            # docs/52 branch census: per-candidate rejection reasons, as two
            # independent tallies — a candidate failing both tests counts in
            # BOTH (non-exclusive reason counts, not branch outcomes), and
            # candidates skipped by the nearest-so-far ordering above are
            # never evaluated and never counted. Decomposing the combined
            # test below changes no truth value: both sides are pure
            # comparisons, so the behavior is identical with or without the
            # tallies.
            affordable = remaining > self.trip_gate * trip_cost + self.trip_margin
            confident = confidence >= self.trip_confidence
            if not affordable:
                self.branch_rejected_cost += 1
            if not confident:
                self.branch_rejected_confidence += 1
            if affordable and confident:
                best, best_distance = (x, y), distance
        return best

    def __len__(self) -> int:
        return len(self._resources)
