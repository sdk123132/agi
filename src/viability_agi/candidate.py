"""Minimal phase-1 candidate individual (baseline D).

Three components, each with its own ablation switch, and nothing else:

1. **A viability constraint, not a reward.** Every candidate action is scored by
   the model's prediction of the body's own next-step energy and integrity. An
   action predicted to leave either variable at or below zero is excluded while
   any alternative survives; among the survivors, one predicted to cost
   integrity (i.e. to step into a hazard) is excluded while an undamaged
   alternative survives; and while replete only conserving actions are admitted.
   No external reward is ever read, which is the difference between this
   individual and baseline B.
2. **Persistent spatial memory.** ``docs/04`` §5.3 diagnosed baseline C: its
   state key has no self-displacement, so in a region where nothing is visible
   every action looks identical and the planner can only draw lots. The
   candidate therefore carries a 5x5 grid of 4x4 cells that records, per cell,
   the step it was last visited and the step food was last taken from it, plus
   where food was last seen. That turns "go somewhere else" into a comparable
   direction. Memory is written only for the cell the body occupies and for
   cells holding an entity inside the sensor radius, so nothing outside the
   sensor range is ever recorded; and because every write is a function of the
   observed ``step`` and position, the whole memory is reproducible from the
   event log (``tests/test_candidate.py`` rebuilds it that way).
3. **An action-conditioned world model with validated offline updates and
   rollback.** The table predicts (Δenergy, Δintegrity, damage rate) for
   (body-state key, action). Every ``REFIT_INTERVAL`` transitions the model is
   re-fitted on the accumulated experience buffer and scored on an independent
   validation buffer that never enters the fit. The new version is kept only if
   its validation error does not degrade; otherwise it is rolled back, and the
   event is journalled either way.

Deliberate limits, all disclosed with the results: the action set is the same
ten-action set baselines B and C use (8 unit moves, forage, rest), so no
advantage comes from a richer action interface. The model's key is *not* B's and
C's task-shaped abstraction, because a table that predicts the next body state
only needs what determines it —see ``ViabilityCandidate._encode`` and
``docs/08`` §4 for why the wider key never resolves.

Version 0.2 adds the body schema (``docs/12`` §1): the individual measures how
far a move actually carries it, rebuilds the action set at that stride, keys the
model on the stride class, and prices a trip in energy before committing to it.
The defect this repairs was measured, not hypothesised: with every step clipped
to half, the v0.1 individual kept planning in the geometry of a body it no
longer had, walking 80.7 steps to cover 40.3 units and dying 32% earlier than it
did in the world it was trained in (``docs/10`` §4.1).
"""

from __future__ import annotations

from dataclasses import dataclass
from collections import deque
import math
import random
import statistics

from .environment import Action, ActionType, Observation, ViabilityEnv
from .episode import make_world, run_episode
from .rl_agent import ENERGY_BUCKETS, SECTOR_COUNT, _sector

State = tuple[int, int, int, int]

# Disjoint from baseline B's 1000+ band, baseline C's 100000+ band and the
# evaluation seeds 0-119.
TRAIN_SEED_OFFSET = 1_000_000

# 1 563 training episodes x 300 steps = 468 900 interaction steps, which sits
# under the 470 000 ceiling registered for baselines B (469 024) and C (450 658).
DEFAULT_TRAIN_BUDGET = 468_900

# Memory resolution requested by the phase-1 brief: 4x4-unit cells over a 20x20
# world, i.e. a 5x5 grid.
CELL_SIZE = 4.0
GRID_COLUMNS = 5
GRID_ROWS = 5

# Refit machinery. The capacities bound memory and refit cost; they are
# engineering constants, not tuned quantities. The fit buffer has to be large
# because damaging transitions are about 1% of experience and the buffer is a
# uniform reservoir: a small buffer keeps so few of them that the integrity
# prediction never resolves.
FIT_CAPACITY = 120_000
VALIDATION_CAPACITY = 4_000
VALIDATION_STRIDE = 10
REFIT_INTERVAL = 6_000

# A refit is kept when its validation error does not exceed the incumbent's.
VALIDATION_TOLERANCE = 1e-12

# An action counts as predicted-damaging when more than half of the transitions
# observed in its (state, action) cell cost integrity.
DAMAGE_THRESHOLD = 0.5

# Energy at or below which the individual treats itself as hungry and eats. A
# resource pays its full 25 only while at least 25 of headroom is left, and the
# passive step costs 1.0 before the bite, so ``100 - (E - 1) >= 25`` makes 76 the
# exact ceiling. ``scripts/pilot_calibration.py --candidate`` swept
# 60/70/75/82/90 on training worlds and 75 won; 76 itself was not swept, so read
# 75 as "the tested point just inside the ceiling" (docs/08 §3).
DEFAULT_FORAGE_THRESHOLD = 75.0

# -- body schema (v2) -------------------------------------------------------
# The action set is built from the body's *nominal* stride: the displacement per
# move the training world granted. A world that clips a move below that makes
# every walk cost two steps for one step's distance, so the body has to measure
# what it actually gets and plan in that geometry instead (docs/12 §1).
#
# A measured stride at or above this fraction of the nominal one counts as a
# full-stride body. The value is a convention, not a tuned quantity: it only has
# to separate "the body delivers what it was built for" from "it delivers
# materially less", and every registered condition is either 1.0 or 0.5.
STRIDE_FULL_RATIO = 0.75

# -- belief under degraded sensing (v2) -------------------------------------
# How many independent sightings it takes before a remembered position is
# trusted. Two is the smallest number that can corroborate anything at all, and
# the sensor noise is derived per (entity, step) (``environment.py``), so the
# average of k sightings is an unbiased estimate with 1/sqrt(k) the spread of one.
# docs/10 §4.2 measured the failure this repairs: with noise 0.6 and sensor radius
# 2.5 a single sighting is off by about 0.85 units against an interaction radius
# of 1.0, so the memory pointed at places where there was nothing to eat.
TRUSTED_SIGHTINGS = 2

# The belief is a *forgetting* estimate, not a cumulative average (docs/17 §2).
# Only the last BELIEF_WINDOW sightings of an entity are kept, so the estimate
# follows a world that changes and stops being dominated by a sighting from the
# distant past; and a sighting older than BELIEF_MAX_AGE stops counting at all, so
# confidence in an entity the body has not seen for a while decays to zero.
#
# Both numbers are registered here, before the frozen run, and neither may be
# changed in response to a result. WINDOW = 4 is the smallest window that both
# corroborates (≥TRUSTED_SIGHTINGS) and lets the spread be estimated, and it
# halves the noise of a single sighting; MAX_AGE = 50 is one tank of standing
# still —the body's own zero-effort lifetime (docs/04 §2.1) —so a meal it has
# not seen for longer than it could live on its reserve is not worth waiting for.
BELIEF_WINDOW = 4
BELIEF_MAX_AGE = 50

_EPS = 1e-9


def _unit(dx: float, dy: float) -> tuple[float, float]:
    distance = math.hypot(dx, dy)
    if distance < _EPS:
        return (0.0, 0.0)
    return (dx / distance, dy / distance)


def _nearest(entities, origin):
    if not entities:
        return None
    return min(
        (
            (entity, math.hypot(entity.x - origin[0], entity.y - origin[1]))
            for entity in entities
        ),
        key=lambda item: item[1],
    )


def _reservoir(buffer: list, sample, capacity: int, seen: int, rng: random.Random) -> None:
    """Algorithm R: a uniform sample of every sample ever offered."""
    if len(buffer) < capacity:
        buffer.append(sample)
        return
    slot = rng.randrange(seen)
    if slot < capacity:
        buffer[slot] = sample


def _full_stride_key(key: State) -> State | None:
    """The same state on a full-stride body, or ``None`` if it already is one.

    The model key's last slot is the body's stride class (``_encode``). Everything
    in front of it describes the situation, and the situation does not change when
    the body does, so that is where a prediction for an unseen body is taken from.
    """
    if len(key) < 2 or not key[-1]:
        return None
    return key[:-1] + (0,)


class SpatialMemory:
    """Coarse enduring map of where the body has been and where it ate.

    Two different kinds of state live here, and they are kept apart on purpose:

    * the **map** —which cell the body was last in, which cell it last ate from,
      which cell food was last seen in. Cell-keyed, stamped with the observation's
      own ``step``;
    * the **belief** —for each entity the body has seen, a bounded window of its
      recent sightings, from which a position estimate, its corroboration count
      and its spread are derived. Entity-keyed.

    The belief is a forgetting estimate by construction: the window keeps only the
    last ``BELIEF_WINDOW`` sightings, and a sighting older than ``BELIEF_MAX_AGE``
    stops counting, so an entity the body stopped seeing loses confidence instead
    of being remembered forever at its first estimate. Nothing in here reads
    anything but ``Observation`` fields, and every field is a pure function of the
    observation sequence, so an auditor can rebuild the whole thing from the event
    log (``tests/test_candidate.py``).
    """

    def __init__(
        self,
        cell_size: float = CELL_SIZE,
        columns: int = GRID_COLUMNS,
        rows: int = GRID_ROWS,
    ):
        if cell_size <= 0:
            raise ValueError("cell size must be positive")
        if columns < 1 or rows < 1:
            raise ValueError("grid must have at least one cell")
        self.cell_size = cell_size
        self.columns = columns
        self.rows = rows
        self.visited_step = [-1] * (columns * rows)
        self.foraged_step = [-1] * (columns * rows)
        self.food_step = [-1] * (columns * rows)
        self.food_position: list[tuple[float, float] | None] = [None] * (columns * rows)
        # Corroboration of each remembered cell, counted inside the window.
        self.food_sightings = [0] * (columns * rows)
        # entity_id -> bounded ring of (step, x, y). The ring is what makes this a
        # filter rather than a sum: it forgets, so the estimate can move and stale
        # sightings cannot dominate it.
        self.sightings: dict[str, deque[tuple[int, float, float]]] = {}
        self.goal: int | None = None

    @property
    def size(self) -> int:
        return self.columns * self.rows

    def index_of(self, x: float, y: float) -> int:
        column = min(self.columns - 1, max(0, int(x // self.cell_size)))
        row = min(self.rows - 1, max(0, int(y // self.cell_size)))
        return row * self.columns + column

    def center_of(self, index: int) -> tuple[float, float]:
        row, column = divmod(index, self.columns)
        return ((column + 0.5) * self.cell_size, (row + 0.5) * self.cell_size)

    def observe(self, observation: Observation) -> None:
        """Record the current cell, fold every visible entity into the belief.

        Coordinates arrive with ``sensor_noise_std`` of error and that noise is
        derived per (entity, step), so repeated sightings of one entity are
        independent samples of the same position: averaging them is unbiased and
        its spread falls as 1/sqrt(k). Writing a single raw sighting into the map
        is what made the memory unreliable exactly where perception was worst
        (docs/10 §4.2).
        """
        step = observation.step
        self.visited_step[self.index_of(*observation.position)] = step
        for entity in tuple(observation.visible_resources) + tuple(observation.visible_hazards):
            self._track(entity, step)
        for resource in observation.visible_resources:
            x, y, count = self.belief(resource.entity_id, resource.x, resource.y, step)
            cell = self.index_of(x, y)
            self.food_step[cell] = step
            self.food_position[cell] = (x, y)
            self.food_sightings[cell] = count

    def _track(self, entity, step: int) -> None:
        """Push one sighting into the entity's bounded window."""
        window = self.sightings.get(entity.entity_id)
        if window is None:
            window = deque(maxlen=BELIEF_WINDOW)
            self.sightings[entity.entity_id] = window
        window.append((step, entity.x, entity.y))

    def recent(self, entity_id: str, step: int) -> tuple[tuple[int, float, float], ...]:
        """The sightings of one entity that are still young enough to count."""
        window = self.sightings.get(entity_id)
        if not window:
            return ()
        # Causality first: a sighting stamped after ``step`` is a future
        # observation. Testing only the upper age bound let a negative age pass,
        # so a belief could be corroborated by evidence the individual had not
        # collected yet.
        return tuple(
            item for item in window if 0 <= step - item[0] <= BELIEF_MAX_AGE
        )

    def belief(
        self, entity_id: str, x: float, y: float, step: int
    ) -> tuple[float, float, int]:
        """Filtered position of an entity, and how many sightings it rests on.

        ``x, y`` is the current frame's sighting, returned unchanged when nothing
        recent is on record —a body that has never seen this entity before has
        nothing better than what it is looking at now, and one whose sightings have
        all aged out has lost its belief rather than kept a stale one.
        """
        recent = self.recent(entity_id, step)
        if not recent:
            return (x, y, 0)
        count = len(recent)
        return (
            sum(item[1] for item in recent) / count,
            sum(item[2] for item in recent) / count,
            count,
        )

    def spread(self, entity_id: str, x: float, y: float, step: int) -> float:
        """How far the recent sightings scatter around their own estimate.

        This is the body's own measurement of how badly it sees, and it is what
        the constraint widens a hazard by: a hazard is somewhere inside where the
        sightings put it, not exactly at their mean. A single sighting has no
        measurable spread, and reporting 0 for it is the honest answer —the body
        has not seen enough to know that it should be careful.
        """
        recent = self.recent(entity_id, step)
        if len(recent) < 2:
            return 0.0
        mean_x, mean_y, _ = self.belief(entity_id, x, y, step)
        return max(
            max(abs(item[1] - mean_x) for item in recent),
            max(abs(item[2] - mean_y) for item in recent),
        )

    def nearest_food_belief(
        self, position: tuple[float, float], step: int
    ) -> tuple[float, int] | None:
        """Distance and corroboration of the closest remembered meal."""
        best: tuple[tuple[float, float], float, int] | None = None
        for index in range(self.size):
            if not self.holds_food(index):
                continue
            place = self.food_position[index]
            distance = math.hypot(place[0] - position[0], place[1] - position[1])
            confidence = self.confidence(index, step)
            key = (distance, -confidence)
            if best is None or key < best[0]:
                best = (key, distance, confidence)
        if best is None:
            return None
        return (best[1], best[2])

    def confidence(self, index: int, step: int) -> int:
        """Corroboration of a remembered cell, zero once its sighting is stale.

        This is the "confidence decays when unobserved" half of the filter: the
        position is never forgotten (a meal does not move), but a body that has not
        seen it for ``BELIEF_MAX_AGE`` steps stops treating it as corroborated.
        """
        age = step - self.food_step[index]
        if not 0 <= age <= BELIEF_MAX_AGE:
            # Same causal bound as ``recent``: a sighting from the future is not
            # corroboration, and a sighting older than the window has decayed.
            return 0
        return self.food_sightings[index]

    def trusts_food(self, step: int) -> bool:
        """Whether any remembered meal is both corroborated and fresh."""
        return any(
            self.holds_food(index)
            and self.confidence(index, step) >= TRUSTED_SIGHTINGS
            for index in range(self.size)
        )

    def note_forage(self, position: tuple[float, float], step: int) -> None:
        """A forage actually moved energy, so that cell no longer holds food."""
        self.foraged_step[self.index_of(*position)] = step

    def holds_food(self, index: int) -> bool:
        return (
            self.food_position[index] is not None
            and self.food_step[index] > self.foraged_step[index]
        )

    def knows_food(self) -> bool:
        return any(self.holds_food(index) for index in range(self.size))

    def target(
        self, position: tuple[float, float], step: int
    ) -> tuple[float, float] | None:
        """Where to head for: remembered food if any is known, else the coldest cell.

        Cells never visited tie at -1, so "coldest, then nearest" is a
        nearest-first sweep of the unexplored part of the map. That tie-break is
        what keeps a food detour from being paid twice: the next goal is chosen
        from the position the body actually ended up in, not from the line it was
        walking before the detour.

        Since v2 a corroborated *and fresh* meal outranks a single sighting even
        when the single sighting is nearer: backtracking to a place the body only
        glimpsed once through noise costs a trip that may find nothing there, and
        a meal it has not seen for longer than ``BELIEF_MAX_AGE`` is not worth
        trusting either.
        """
        here = self.index_of(*position)
        known = [
            (
                (
                    self.confidence(i, step) < TRUSTED_SIGHTINGS,
                    math.hypot(*(a - b for a, b in zip(self.food_position[i], position))),
                    i,
                ),
                i,
            )
            for i in range(self.size)
            if i != here and self.holds_food(i)
        ]
        if known:
            self.goal = None
            return self.food_position[min(known)[1]]
        coldest = None
        for index in range(self.size):
            if index == here:
                continue
            center = self.center_of(index)
            key = (
                self.visited_step[index],
                math.hypot(center[0] - position[0], center[1] - position[1]),
            )
            if coldest is None or key < coldest[0]:
                coldest = (key, index)
        if coldest is None:
            self.goal = None
            return None
        self.goal = coldest[1]
        return self.center_of(self.goal)

    def restore(self, payload: dict[str, object]) -> None:
        """Inverse of ``snapshot``: rebuild the memory from a checkpoint.

        Replacement, never merge (docs/17 §12.2-4, §13.4-3): the geometry travels
        with the payload and every array is rebuilt at that size, so no cell from
        the object being restored into can survive, and a checkpoint taken on a
        differently shaped map comes back on its own map instead of silently
        keeping the shape of whichever object it landed in.
        """
        self.cell_size = float(payload["cell_size"])
        self.columns = int(payload["columns"])
        self.rows = int(payload["rows"])
        if len(payload["visited_step"]) != self.size:
            raise ValueError(
                f"memory payload has {len(payload['visited_step'])} cells, "
                f"geometry implies {self.size}"
            )
        self.visited_step = [int(item) for item in payload["visited_step"]]
        self.foraged_step = [int(item) for item in payload["foraged_step"]]
        self.food_step = [int(item) for item in payload["food_step"]]
        self.food_sightings = [int(item) for item in payload["food_sightings"]]
        self.food_position = [
            None if item is None else (float(item[0]), float(item[1]))
            for item in payload["food_position"]
        ]
        self.sightings = {
            entity_id: deque(
                ((int(step), float(x), float(y)) for step, x, y in window),
                maxlen=BELIEF_WINDOW,
            )
            for entity_id, window in payload["sightings"].items()
        }
        self.goal = payload.get("goal")

    def snapshot(self) -> dict[str, object]:
        """Auditable dump of the whole memory (never contains unsatisfiable data)."""
        return {
            "cell_size": self.cell_size,
            "columns": self.columns,
            "rows": self.rows,
            "goal": self.goal,
            "visited_step": list(self.visited_step),
            "foraged_step": list(self.foraged_step),
            "food_step": list(self.food_step),
            "food_position": [None if item is None else list(item) for item in self.food_position],
            "food_sightings": list(self.food_sightings),
            "sightings": {
                key: [[item[0], item[1], item[2]] for item in window]
                for key, window in sorted(self.sightings.items())
            },
        }


class _FittedModel:
    """Sufficient statistics of the action-conditioned transition table."""

    __slots__ = ("sums", "priors")

    def __init__(self, sums: dict, priors: dict):
        self.sums = sums
        self.priors = priors

    @classmethod
    def from_samples(cls, samples) -> "_FittedModel":
        sums: dict = {}
        priors: dict = {}
        for key, index, d_energy, d_integrity, _energy, _integrity in samples:
            damage = 1 if d_integrity < 0.0 else 0
            for table, slot in ((sums, (key, index)), (priors, index)):
                entry = table.get(slot)
                if entry is None:
                    table[slot] = [d_energy, d_integrity, 1, damage]
                else:
                    entry[0] += d_energy
                    entry[1] += d_integrity
                    entry[2] += 1
                    entry[3] += damage
        return cls(sums, priors)

    def _lookup(self, key: State, index: int):
        """Exact entry for this (state, action), or ``None``.

        Deliberately no fallback: ``error`` measures what the table itself has
        resolved, and ``predict`` does its own field-by-field fallback below.
        """
        return self.sums.get((key, index))

    def signature(self) -> str:
        """Stable hash of the fitted tables: keys sorted, floats in fixed form.

        Used only by the update audit log. It must not use object addresses and
        must not touch any random stream, so that two runs over the same samples
        always produce the same signature and the audit cannot perturb the fit.
        """
        import hashlib

        parts: list[str] = []
        for key, index in sorted(self.sums):
            values = "/".join(repr(float(value)) for value in self.sums[(key, index)])
            parts.append("s|" + "/".join(str(field) for field in key) + f"|{index}|" + values)
        for index in sorted(self.priors):
            values = "/".join(repr(float(value)) for value in self.priors[index])
            parts.append(f"p|{index}|{values}")
        return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()

    def predict(self, key: State, index: int) -> tuple[float, float, float]:
        """(Δenergy, Δintegrity, damage rate) for one (state, action).

        Fallbacks, in order, and deliberately *different* per field:

        * **energy** —exact cell, then the same cell on a full-stride body, then
          the action prior. A step costs what the price list says, and the price
          list does not change when the body's stride does, so it transports;
        * **integrity and damage rate** —exact cell, then the action prior, and
          *never* the other body's numbers. Whether the body ends up inside a
          hazard is decided by where its own step lands, which is exactly the part
          the stride changes, so transporting that would be assuming the answer
          (docs/17 §2 R1). Under a changed body the geometric screen in
          ``_lands_in_danger`` is what answers the integrity question.

        The prior fallback matters at all because scoring an unseen pair as "no
        change" would read as "harmless", so an unexplored direction would look
        safer than a known one. The damage *rate* is kept separately from the
        mean Δintegrity because damage is rare: one -12 lost among sixty-five
        zeros gives a negative mean and made the constraint veto the action every
        time, which produced 374 false alarms on 2 509 validation transitions
        (docs/08 §4). A rate above ``DAMAGE_THRESHOLD`` is the decision rule.
        """
        exact = self.sums.get((key, index))
        if exact is not None:
            count = exact[2]
            return (exact[0] / count, exact[1] / count, exact[3] / count)
        prior = self.priors.get(index)
        transported = None
        replacement = _full_stride_key(key)
        if replacement is not None:
            transported = self.sums.get((replacement, index))
        if transported is not None:
            d_energy = transported[0] / transported[2]
        elif prior is not None:
            d_energy = prior[0] / prior[2]
        else:
            d_energy = 0.0
        if prior is not None:
            return (d_energy, prior[1] / prior[2], prior[3] / prior[2])
        return (d_energy, 0.0, 0.0)

    def error(self, samples) -> float:
        """Decision error: how often the two viability questions are answered wrongly.

        The questions are the ones the constraint actually asks —"will this cost
        integrity?" (answered by the damage rate crossing its threshold) and "will
        this leave energy or integrity at zero?" —so this is a
        misclassification rate in [0, 1], not a regression error on Δenergy.

        Gating on a regression error instead was measured to be useless here: the
        within-pair variance of Δenergy for foraging is about 4.0 (the gain
        depends on the resource's remaining charge and on the headroom, neither of
        which fits in a coarse key), so forage alone contributed 0.495 of a 0.87
        total and no re-fit could ever beat the incumbent. A pair the model has
        not resolved scores as a zero prediction, and without the prior fallback,
        because with it an almost-empty table wins.
        """
        if not samples:
            return float("inf")
        wrong = 0
        for key, index, d_energy, d_integrity, energy, integrity in samples:
            entry = self._lookup(key, index)
            if entry is None:
                predicted_energy = predicted_integrity = damage_rate = 0.0
            else:
                predicted_energy = entry[0] / entry[2]
                predicted_integrity = entry[1] / entry[2]
                damage_rate = entry[3] / entry[2]
            if (damage_rate >= DAMAGE_THRESHOLD) != (d_integrity < 0.0):
                wrong += 1
            if (min(energy + predicted_energy, integrity + predicted_integrity) <= 0.0) != (
                min(energy + d_energy, integrity + d_integrity) <= 0.0
            ):
                wrong += 1
        return wrong / (2 * len(samples))


class OnlineViabilityModel:
    """Action-conditioned model that only ships an update that validates."""

    def __init__(
        self,
        fit_capacity: int = FIT_CAPACITY,
        validation_capacity: int = VALIDATION_CAPACITY,
        validation_stride: int = VALIDATION_STRIDE,
        refit_interval: int = REFIT_INTERVAL,
        seed: int = 0,
    ):
        if validation_stride < 2:
            raise ValueError("validation stride must keep fit and validation disjoint")
        self.fit_capacity = fit_capacity
        self.validation_capacity = validation_capacity
        self.validation_stride = validation_stride
        self.refit_interval = refit_interval
        self.current: _FittedModel | None = None
        self.version = 0
        self.accepted = 0
        self.rolled_back = 0
        self.last_validation_error: float | None = None
        self.journal: list[dict[str, object]] = []
        self._fit_buffer: list = []
        # The validation set is the most recent slice of the experience stream,
        # not a uniform sample of all of it: the policy's own data distribution
        # moves as it learns (early episodes die often and take damage, later
        # ones do neither), so an all-history reservoir compares the incumbent
        # against new data using samples drawn from a world the candidate never
        # sees. Measured: an all-history reservoir rolled back 8 of 9 re-fits and
        # the table stayed frozen at version 1 (docs/08 §4).
        self._validation_buffer: deque = deque(maxlen=validation_capacity)
        self._fit_seen = 0
        self._validation_seen = 0
        self._rng = random.Random(seed)

    @property
    def transitions(self) -> int:
        return self._fit_seen + self._validation_seen

    def record(
        self,
        key: State,
        index: int,
        d_energy: float,
        d_integrity: float,
        energy: float,
        integrity: float,
    ) -> None:
        sample = (key, index, d_energy, d_integrity, energy, integrity)
        # Every stride-th transition is diverted to the validation buffer and
        # never fitted on, so the two buffers stay disjoint by construction.
        if (self._fit_seen + self._validation_seen) % self.validation_stride == 0:
            self._validation_seen += 1
            self._validation_buffer.append(sample)
        else:
            self._fit_seen += 1
            _reservoir(
                self._fit_buffer, sample, self.fit_capacity, self._fit_seen, self._rng,
            )

    def refit(self, step: int) -> dict[str, object] | None:
        """Propose a re-fit; keep it only if validation does not degrade."""
        if not self._fit_buffer or not self._validation_buffer:
            return None
        candidate = _FittedModel.from_samples(self._fit_buffer)
        error = candidate.error(self._validation_buffer)
        previous = (
            None if self.current is None
            else self.current.error(self._validation_buffer)
        )
        incumbent = self.current
        incumbent_signature = None if incumbent is None else incumbent.signature()
        candidate_signature = candidate.signature()
        # docs/17 §10.2: the audit records whether the *table contents* changed,
        # with unrounded errors, so "accepted but nothing changed" becomes a
        # decidable question instead of an inference from a rounded log.
        entry: dict[str, object] = {
            "step": step,
            "fit_samples": len(self._fit_buffer),
            "validation_samples": len(self._validation_buffer),
            "validation_error": round(error, 6),
            "previous_validation_error": None if previous is None else round(previous, 6),
            "validation_error_raw": error,
            "previous_validation_error_raw": previous,
            "delta_raw": None if previous is None else error - previous,
            "rule": "previous is None or error <= previous + VALIDATION_TOLERANCE",
            "tolerance": VALIDATION_TOLERANCE,
            "incumbent_signature": incumbent_signature,
            "candidate_signature": candidate_signature,
            "signature_changed": (
                None if incumbent_signature is None
                else incumbent_signature != candidate_signature
            ),
        }
        if previous is None or error <= previous + VALIDATION_TOLERANCE:
            self.current = candidate
            self.version += 1
            self.accepted += 1
            entry["event"] = "accepted"
            entry["decision"] = "accepted"
            entry["reason"] = (
                "first model" if previous is None else "not worse than tolerance"
            )
        else:
            self.rolled_back += 1
            entry["event"] = "rolled_back"
            entry["decision"] = "rolled_back"
            entry["reason"] = "validation degraded beyond tolerance"
        entry["version"] = self.version
        self.last_validation_error = error
        self.journal.append(entry)
        return entry

    def predict(self, key: State, index: int) -> tuple[float, float, float]:
        if self.current is None:
            return (0.0, 0.0, 0.0)
        return self.current.predict(key, index)


class ViabilityCandidate:
    """Baseline D: homeostatic constraint + spatial memory + validated model."""

    name = "candidate"
    version = "0.2"

    def __init__(
        self,
        max_energy: float,
        max_move: float,
        interaction_radius: float,
        sensor_radius: float,
        max_integrity: float = 100.0,
        forage_threshold: float = DEFAULT_FORAGE_THRESHOLD,
        seed: int = 0,
        use_memory: bool = True,
        use_constraint: bool = True,
        use_online_update: bool = True,
        episodic_action_memory=None,
    ):
        if not 0.0 < forage_threshold <= max_energy:
            raise ValueError("forage threshold must be within the energy range")
        self._max_energy = max_energy
        self._max_integrity = max_integrity
        self._max_move = max_move
        self._interaction_radius = interaction_radius
        self._sensor_radius = sensor_radius
        self._forage_threshold = forage_threshold
        self._seed = seed
        self._rng = random.Random(seed)
        self.use_memory = use_memory
        self.use_constraint = use_constraint
        self.use_online_update = use_online_update
        self.episodic_action_memory = episodic_action_memory

        # Body schema: the nominal stride the action set was built for, and the
        # stride the body has actually measured since. ``None`` means "not
        # measured yet", which is deliberately not the same as 1.0: a body that
        # started out assuming 1.0 could never discover it was getting less.
        self._nominal_step = max_move
        self._step = max_move
        self._stride_ratio: float | None = None
        self._pending_move: tuple[tuple[float, float], float] | None = None
        self._trip_distance: float | None = None

        moves = tuple(
            Action.move(
                max_move * math.cos(2.0 * math.pi * index / SECTOR_COUNT),
                max_move * math.sin(2.0 * math.pi * index / SECTOR_COUNT),
            )
            for index in range(SECTOR_COUNT)
        )
        base_actions = moves + (Action.forage(), Action.rest())
        order = list(range(len(base_actions)))
        self._rng.shuffle(order)
        self._actions = tuple(base_actions[index] for index in order)
        # Which action slots are moves, so the constraint can price a step.
        self._move_indices = tuple(
            slot for slot, base_index in enumerate(order) if base_index < SECTOR_COUNT
        )
        self._forage_index = next(
            index for index, action in enumerate(self._actions)
            if action.kind is ActionType.FORAGE
        )

        self.memory = SpatialMemory()
        self.model = OnlineViabilityModel(seed=seed)
        self.update_log = None
        self.last_prediction: dict[str, object] | None = None
        self._pending: tuple[State, int, Observation] | None = None
        self._learning_enabled = True
        self._updates_paused = False
        self._steps = 0
        self._heading = (1.0, 0.0)
        self._previous_position: tuple[float, float] | None = None
        self._intended_step = 0.0
        self.last_target_cell: int | None = None

    # -- policy ---------------------------------------------------------
    def freeze(self) -> None:
        """Evaluation-time semantics: no model updates, no refits, no refits later."""
        self._learning_enabled = False
        self._pending = None

    def pause_updates(self) -> None:
        """Arm-A2 semantics (docs/20 §5): refit/accept/rollback stop, recording does not.

        Distinct from :meth:`freeze` on purpose: ``learn()`` keeps recording
        transitions and advancing the step counter, so the experience buffers see
        exactly what the full arm's would — only the *decision* to re-fit is
        withheld, which is what makes the paired-arm contrast "the same life with
        and without further model updates". Refit opportunities are not banked:
        after :meth:`resume_updates` the next interval boundary re-fits.
        """
        self._updates_paused = True

    def resume_updates(self) -> None:
        """Lift a :meth:`pause_updates` pause."""
        self._updates_paused = False

    # ------------------------------------------------------------------
    # P1 (docs/17 §11): a real, resumable checkpoint.
    #
    # Covers everything a continued life needs: the fitted tables, both
    # buffers and their counters, the model's own RNG stream, the version
    # chain and accept/rollback ledger, the memory state, the body state
    # (measured stride, trip distance) and the frozen action order. It stores
    # only JSON-safe primitives and sorts every mapping, so two saves of the
    # same state are byte-identical and a reload is exact.
    # ------------------------------------------------------------------
    def save_checkpoint(
        self,
        path,
        *,
        training: dict[str, object] | None = None,
        life_id: str = "",
        arm_id: str = "",
        parent_checkpoint_sha256: str | None = None,
    ) -> dict[str, object]:
        import hashlib
        import json
        import pathlib

        if self._pending is not None:
            # Boundary semantics (docs/17 §12.3-4): a checkpoint is a *between
            # steps* object. Mid-step state is a pending transition, and saying
            # "exactly restorable" while dropping it would be a silent lie, so it
            # is refused instead. ``_pending_move`` (proprioception) *is* saved,
            # because it legitimately survives a completed step.
            raise ValueError(
                "mid-step state cannot be checkpointed: act() has a pending "
                "transition that learn() has not consumed yet"
            )
        rng_state = self._rng.getstate()
        model = self.model
        payload: dict[str, object] = {
            "checkpoint_version": 2,
            "limits": {
                "max_energy": self._max_energy,
                "max_integrity": self._max_integrity,
                "max_move": self._max_move,
                "sensor_radius": self._sensor_radius,
                "seed": self._seed,
            },
            "body": {
                "nominal_step": self._nominal_step,
                "step": self._step,
                # The raw, nullable measurement, not the ``stride_ratio`` property:
                # that property answers 1.0 for "not measured yet", so storing it
                # would turn an unmeasured body into a fully measured one.
                "stride_ratio": self._stride_ratio,
                "trip_distance": self._trip_distance,
                "forage_threshold": self._forage_threshold,
                "interaction_radius": self._interaction_radius,
                "use_memory": self.use_memory,
                "use_constraint": self.use_constraint,
                "use_online_update": self.use_online_update,
                "actions": [action.to_dict() for action in self._actions],
                "heading": list(self._heading),
                "previous_position": (
                    None if self._previous_position is None else list(self._previous_position)
                ),
                "intended_step": self._intended_step,
                "pending_move": (
                    None
                    if self._pending_move is None
                    else {
                        "position": list(self._pending_move[0]),
                        "requested": self._pending_move[1],
                    }
                ),
                "last_target_cell": self.last_target_cell,
                "last_prediction": self.last_prediction,
            },
            "candidate_rng": {
                "version": rng_state[0],
                "internal": list(rng_state[1]),
                "gauss": rng_state[2],
            },
            "model": {
                "version": model.version,
                "accepted": model.accepted,
                "rolled_back": model.rolled_back,
                "fit_seen": model._fit_seen,
                "validation_seen": model._validation_seen,
                "refit_interval": model.refit_interval,
                "validation_stride": model.validation_stride,
                "validation_capacity": model._validation_buffer.maxlen,
                "fit_capacity": model.fit_capacity,
                "last_validation_error": model.last_validation_error,
                "current_signature": None if model.current is None else model.current.signature(),
                "sums": [
                    {"key": list(key), "index": index, "value": list(value)}
                    for (key, index), value in sorted((model.current.sums or {}).items())
                ] if model.current is not None else [],
                "priors": [
                    {"index": index, "value": list(value)}
                    for index, value in sorted((model.current.priors or {}).items())
                ] if model.current is not None else [],
                "fit_buffer": [list(sample) for sample in (model._fit_buffer or [])],
                "validation_buffer": [list(sample) for sample in (model._validation_buffer or [])],
                "model_rng": {
                    "version": model._rng.getstate()[0],
                    "internal": list(model._rng.getstate()[1]),
                    "gauss": model._rng.getstate()[2],
                },
                "journal": [
                    {key: entry[key] for key in sorted(entry)} for entry in model.journal
                ],
                "journal_length": len(model.journal),
            },
            "memory": self.memory.snapshot(),
            "runtime": {
                "candidate_steps": self._steps,
                "learning_enabled": self._learning_enabled,
                "updates_paused": self._updates_paused,
                "update_log": self._update_log_descriptor(),
            },
        }
        # Everything above is protected state; the digest is what makes a hand
        # edit of a table, buffer or counter fail loudly on load instead of
        # quietly resuming a different life (docs/17 §12.3-5).
        payload["integrity"] = {
            "lineage": {
                "life_id": life_id,
                "arm_id": arm_id,
                "parent_checkpoint_sha256": parent_checkpoint_sha256,
            },
            "protected_digest": _canonical_digest(payload),
            "implementation_sha256": _implementation_sha256(),
        }
        target = pathlib.Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        # docs/17 §15: the protected digest excludes the ``integrity`` block
        # itself, so lineage stored there was unprotected. Move it to the top
        # level and recompute the digest over it.
        payload["lineage"] = payload["integrity"].pop("lineage", {})
        payload["integrity"]["protected_digest"] = _canonical_digest(payload)
        target.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        # The file's own hash is registered *outside* the file. An embedded
        # digest only proves internal consistency, so a file edited and then
        # re-digested would still pass its own check.
        manifest = {
            "checkpoint": target.name,
            "checkpoint_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "checkpoint_version": payload["checkpoint_version"],
            "implementation_sha256": payload["integrity"]["implementation_sha256"],
            "protected_digest": payload["integrity"]["protected_digest"],
            "model_signature": payload["model"]["current_signature"],
            "model_version": model.version,
            "candidate_steps": self._steps,
            "training": training,
            "update_log": payload["runtime"]["update_log"],
            "paths": {"checkpoint": str(target)},
        }
        target.with_name(target.name + ".manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return payload

    def _update_log_descriptor(self) -> dict[str, object] | None:
        """Where the audit ledger stands *at save time*.

        The chain head is captured here rather than read off the file's current
        tail at load time, so a ledger that another life kept writing after this
        checkpoint cannot be mistaken for this checkpoint's state (docs/17 §13.3).
        """
        log = self.update_log
        if log is None:
            return None
        records = log.read()
        return {
            "path": str(log.path),
            "agent_id": log.agent_id,
            "environment_id": log.environment_id,
            "environment_version": log.environment_version,
            "event_count": len(records),
            "chain_head": records[-1]["record_hash"] if records else GENESIS_HASH,
            "next_event_id": len(records) + 1,
        }

    def attach_update_log(
        self,
        path=None,
        *,
        agent_id: str | None = None,
        mode: str = "new",
        parent_checkpoint=None,
        life_id: str = "",
        arm_id: str = "",
    ):
        """Attach an audit ledger explicitly; the loader never does it for you.

        ``mode="new"`` — a fresh arm ledger. Refuses a path that already holds
        records (two lives must not share one chain) and writes a
        ``life_started`` record declaring its lineage: the checkpoint it
        descends from and the chain head that checkpoint recorded.

        ``mode="resume"`` — continue the very ledger this checkpoint was saved
        with. Only valid for a single life whose original writer has stopped, so
        the file must still end exactly where the checkpoint says it did;
        otherwise the lineage is broken and the attach is refused.
        """
        import pathlib

        from .event_log import JsonlEventLog

        saved = getattr(self, "checkpoint_update_log", None)
        if mode not in ("new", "resume"):
            raise ValueError(f"unknown update log mode: {mode!r}")
        if mode == "new":
            if path is None:
                raise ValueError("a fresh arm ledger needs an explicit path")
            target = pathlib.Path(path)
            if target.exists() and target.read_text(encoding="utf-8").strip():
                raise ValueError(
                    f"{target} already holds records; a new life must not append to "
                    "another life's chain (use mode='resume' for the same life)"
                )
            log = JsonlEventLog(
                target,
                agent_id=agent_id or (f"candidate-{arm_id}" if arm_id else "candidate-model"),
            )
            log.append(
                "life_started",
                self._steps,
                {
                    "mode": "new_ledger",
                    "parent_checkpoint": (
                        None if parent_checkpoint is None else str(parent_checkpoint)
                    ),
                    "parent_checkpoint_sha256": (
                        None
                        if parent_checkpoint is None
                        else __import__("hashlib").sha256(
                            pathlib.Path(parent_checkpoint).read_bytes()
                        ).hexdigest()
                    ),
                    "parent_chain_head": None if saved is None else saved["chain_head"],
                    "parent_event_count": None if saved is None else saved["event_count"],
                    "candidate_steps": self._steps,
                    "life_id": life_id,
                    "arm_id": arm_id,
                },
            )
            self.update_log = log
            return log
        if saved is None:
            raise ValueError("this candidate carries no checkpoint update log to resume")
        target = pathlib.Path(saved["path"] if path is None else path)
        log = JsonlEventLog(
            target,
            agent_id=agent_id or saved["agent_id"],
            environment_id=saved.get("environment_id", "phase0-v0"),
            environment_version=saved.get("environment_version", "0.1.0"),
        )
        if not log.verify():
            raise ValueError(f"{target} does not verify: its hash chain is broken")
        records = log.read()
        head = records[-1]["record_hash"] if records else GENESIS_HASH
        if head != saved["chain_head"] or len(records) != saved["event_count"]:
            raise ValueError(
                f"{target} ends at {head[:12]} ({len(records)} records), but the "
                f"checkpoint left it at {str(saved['chain_head'])[:12]} "
                f"({saved['event_count']} records): another life appended to this "
                "ledger, so resuming would misattribute its updates"
            )
        self.update_log = log
        return log

    def reset(self) -> None:
        """New world: spatial memory is episodic, the world model is not.

        The measured stride is episodic too. It is a property of the body in the
        world being evaluated, and evaluation episodes are separate worlds, so
        carrying it across would let one world's geometry leak into another.
        """
        self.memory = SpatialMemory()
        self._pending = None
        self.last_prediction = None
        self.last_target_cell = None
        self._heading = (1.0, 0.0)
        self._previous_position = None
        self._intended_step = 0.0
        self._stride_ratio = None
        self._pending_move = None
        self._trip_distance = None
        self._step = self._nominal_step

    @property
    def stride_ratio(self) -> float:
        """How much of a nominal step this body actually delivers."""
        return 1.0 if self._stride_ratio is None else self._stride_ratio

    @property
    def step_length(self) -> float:
        """Displacement one move action is currently asking for."""
        return self._step

    @property
    def _flee_radius(self) -> float:
        """Distance at which a hazard becomes damageable *by this body*."""
        return self._interaction_radius + self._step

    def act(self, observation: Observation) -> Action:
        self._measure_stride(observation)
        # Memory is only written when the memory component is on. The ablation has
        # to be a real ablation: with ``use_memory=False`` nothing about an entity
        # is carried across steps, so every decision below is a function of this
        # observation alone (docs/17 §2 ablation).
        if self.use_memory:
            self.memory.observe(observation)
        key = self._encode(observation)
        desired = self._desired(observation)
        allowed = (
            self._allowed_actions(observation, key)
            if self.use_constraint
            else list(range(len(self._actions)))
        )
        index = self._select(allowed, desired)
        self._pending = (key, index, observation)
        self.last_prediction = self._describe(key, index, observation)
        action = self._actions[index]
        # What was *asked* for, so proprioception can tell a free step from a
        # clipped one. The emitted vector is nominal; see _measure_stride.
        self._pending_move = (
            (observation.position, math.hypot(action.dx, action.dy))
            if action.kind is ActionType.MOVE
            else None
        )
        return action

    # -- component 0 (v2): the body schema -----------------------------
    def _measure_stride(self, observation: Observation) -> None:
        """Proprioception: how far does one step of this body actually carry it?

        The displacement is read off two consecutive positions, so nothing outside
        ``Observation`` is touched, and it is a property of the body rather than
        something learned from outcomes, which is why it keeps working after
        ``freeze()`` (measuring your own body is not learning).

        Two kinds of sample, and they are not equal evidence:

        * a **free** step — the body moved as far as it asked to — says the body
          can do at least that much, so it raises the estimate;
        * a **clipped** step says nothing on its own, because a wall clips exactly
          the way a short body does. It is only believed when there is no free
          sample yet, which is precisely the situation of a body that has never
          taken a free step because it cannot.

        That is also why the *emitted* actions keep the nominal length and only the
        planning uses the measurement: a body that emitted its own estimate could
        never ask for a longer step again, so a single wall clip would shrink its
        stride permanently. Asking for the nominal step costs nothing — the world
        clips it either way (docs/14 §12 measured A at 0.482 for the same reason) —
        and it keeps the measurement honest and recoverable.
        """
        if self._pending_move is None or self._nominal_step <= 0.0:
            return
        origin, requested = self._pending_move
        self._pending_move = None
        moved = math.hypot(
            observation.position[0] - origin[0],
            observation.position[1] - origin[1],
        )
        ratio = min(1.0, moved / self._nominal_step)
        if ratio <= 0.0:
            return
        if moved >= requested - _EPS:
            if self._stride_ratio is None or ratio > self._stride_ratio:
                self._stride_ratio = ratio
        elif self._stride_ratio is None:
            self._stride_ratio = ratio
        self._step = self._nominal_step * self.stride_ratio

    def _stride_class(self) -> int:
        """Coarse body state for the model key: full-stride body or not."""
        return 0 if self.stride_ratio >= STRIDE_FULL_RATIO else 1

    def _move_price(self, key: State) -> float:
        """What the model expects one step of walking to cost in energy."""
        costs = [-self.model.predict(key, index)[0] for index in self._move_indices]
        return max(0.0, statistics.fmean(costs))

    def _trip_cost(self, key: State) -> float:
        """Energy the tank has to hold to walk to the current target.

        Distances are in world units and the tank is in energy, so the two only
        become comparable through the body: ``ceil(distance / stride)`` steps at
        the price the model has learned for a step. This is the term that makes
        the constraint body-aware —with half the stride the same trip costs
        twice as much and the body has to leave with twice the reserve.
        """
        if not self._trip_distance or self._step <= 0.0:
            return 0.0
        return math.ceil(self._trip_distance / self._step) * self._move_price(key)

    def learn(
        self,
        previous: Observation,
        action: Action,
        reward: float,
        observation: Observation,
        done: bool,
    ) -> None:
        """Fit one observed transition. The reward is accepted but never used."""
        if self._pending is None:
            return
        key, index, before = self._pending
        self._pending = None
        d_energy = observation.energy - before.energy
        d_integrity = observation.integrity - before.integrity
        # Memory is policy state, not learning: a cell whose charge was just
        # taken no longer holds food, and that has to stay true after freeze().
        # Putting this write behind the learning guard made the frozen body walk
        # back and forth between two cells it had already emptied until it
        # starved (docs/08 §4).
        if self.use_memory and action.kind is ActionType.FORAGE and d_energy > 0.0:
            # Behind ``use_memory`` because clearing an emptied cell is a memory
            # write: without this guard the no-memory arm still carried a
            # ``foraged_step`` history and the ablation was not an ablation
            # (docs/17 6.1). The write stays outside the *learning* guard on
            # purpose: it must survive freeze(), and memory is policy state, not
            # learning state.
            self.memory.note_forage(before.position, before.step)
        if not self._learning_enabled:
            return
        self.model.record(key, index, d_energy, d_integrity, before.energy, before.integrity)
        self._steps += 1
        if done:
            return
        if self._steps % self.model.refit_interval == 0:
            self._maybe_refit()

    def _maybe_refit(self) -> None:
        if self._updates_paused:
            return
        if not self.use_online_update and self.model.version > 0:
            return
        entry = self.model.refit(self._steps)
        if entry is None:
            return
        if self.update_log is not None:
            self.update_log.append("model_update", self._steps, entry)

    # -- component 1: the viability constraint --------------------------
    def _allowed_actions(self, observation: Observation, key: State) -> list[int]:
        """Exclude the actions that push energy or integrity closest to zero.

        Three rules, in order:

        1. an action predicted to leave energy or integrity at or below zero is
           excluded while any alternative survives;
        2. among the survivors, an action predicted to cost integrity (i.e. to
           step into a hazard) is excluded while any undamaged alternative
           survives;
        3. while replete, only conserving actions are admissible, and only if the
           memory still knows a meal to spend the tank on. A step costs 1.0
           standing and 2.5 walking, so a full tank spent looking for food the
           body cannot absorb is the single largest avoidable loss in this
           economy.

        Rule 3's ceiling is priced by the body since v2: "replete" means "the tank
        still holds more than the walk to the next meal will cost", so a body with
        half the stride stops conserving while it still has twice the reserve and
        arrives at the meal hungry enough to take a full bite instead of dying on
        the way (docs/12 §1).

        An empty model has no prediction to veto with, so the constraint abstains
        on rules 1 and 2 rather than freezing the body; it starts vetoing after
        the first re-fit.
        """
        margin = {}
        damage = {}
        for index in range(len(self._actions)):
            d_energy, d_integrity, damage_rate = self.model.predict(key, index)
            margin[index] = min(observation.energy + d_energy, observation.integrity + d_integrity)
            damage[index] = damage_rate
        alive = [index for index in margin if margin[index] > 0.0]
        if not alive:
            return [max(margin, key=lambda index: margin[index])]
        undamaged = [index for index in alive if damage[index] < DAMAGE_THRESHOLD]
        candidates = undamaged or alive
        # Rule 1b (v2): integrity is a constraint, not a price. Any action whose
        # landing point is inside a hazard's reach is infeasible while an action
        # that keeps the body out of every hazard is available, and this is
        # decided from the observed hazard positions rather than from the learned
        # table. The table could not answer this: it only knew which 45-degree
        # sector a hazard sat in, and half of the samples in a sector point away
        # from it, so the learned rate never crossed the veto threshold while the
        # body walked in anyway (docs/08 §6.3, docs/10 §2.2: damage 4.7-35.5x A).
        # Standing still inside a hazard counts as landing inside it, because the
        # world charges damage per step at the position the body ends on.
        safe = [
            index for index in candidates if not self._lands_in_danger(observation, index)
        ]
        allowed = safe or candidates
        if self.episodic_action_memory is not None:
            allowed = self.episodic_action_memory.filter_actions(
                observation,
                self._actions,
                allowed,
                current_step_in_life=observation.step,
            )
        if observation.energy > self._forage_threshold and self._has_meal_to_wait_for(observation.step):
            conserving = [
                index for index in allowed
                if self._actions[index].kind is not ActionType.MOVE
            ]
            allowed = conserving or allowed
        if not self._can_afford_trip(observation, key):
            conserving = [
                index for index in allowed
                if self._actions[index].kind is not ActionType.MOVE
            ]
            allowed = conserving or allowed
        return allowed

    def _entity_position(
        self, entity, step: int
    ) -> tuple[float, float, int, float]:
        """(x, y, sightings, spread) for one visible entity.

        With the memory component on this is the filtered belief; with it off it is
        the current frame and nothing else, which is what makes the memory ablation
        a real ablation.
        """
        if not self.use_memory:
            return (entity.x, entity.y, 1, 0.0)
        x, y, count = self.memory.belief(entity.entity_id, entity.x, entity.y, step)
        spread = self.memory.spread(entity.entity_id, entity.x, entity.y, step)
        return (x, y, count, spread)

    def _hazard_clearance(self, observation: Observation) -> tuple[tuple[float, float, float], ...]:
        """(x, y, radius) for each visible hazard, as the body believes it.

        The radius is the interaction radius widened by how much the sightings of
        that hazard disagree with each other: a hazard is somewhere inside where
        the body has seen it, not exactly at their mean. That widening is the
        body's own measurement of how badly it sees —no constant is chosen for it
        —and it is why the screen gets more careful exactly where perception is
        worse (docs/14 §9-§10).
        """
        clearance = []
        for hazard in observation.visible_hazards:
            x, y, _count, spread = self._entity_position(hazard, observation.step)
            clearance.append((x, y, self._interaction_radius + spread))
        return tuple(clearance)

    def _lands_in_danger(self, observation: Observation, index: int) -> bool:
        """Whether an action ends the step inside a hazard's damage radius.

        Only the current observation's ``position`` and ``visible_hazards``, the
        action's own ``dx``/``dy`` (which carry the body's measured stride), and
        the body's own interaction radius are used. The landing point is not
        clamped to the world bounds: clamping would need the world size, which the
        controller is not allowed to read, and the error only ever makes the screen
        more cautious.

        ``use_constraint=False`` never reaches here, so the ablation bypasses the
        whole rule; ``use_memory=False`` still screens, using the current frame,
        because this is the constraint's rule and not the memory's.
        """
        action = self._actions[index]
        x, y = observation.position
        if action.kind is ActionType.MOVE:
            # The landing point is the *measured* stride along the action's
            # direction, not the emitted vector: the emitted length is nominal, the
            # distance actually covered is not.
            direction = _unit(action.dx, action.dy)
            x += direction[0] * self._step
            y += direction[1] * self._step
        for hazard_x, hazard_y, radius in self._hazard_clearance(observation):
            if math.hypot(x - hazard_x, y - hazard_y) <= radius:
                return True
        return False

    def _can_afford_trip(self, observation: Observation, key: State) -> bool:
        """Whether the tank can still pay for the walk the body is about to start.

        Priced by the body's own stride, so the answer changes when the body does:
        the same tank that comfortably paid for a 4-unit walk at one step per unit
        cannot pay for it at half a step per unit. Standing still costs 1.0 a step
        against 2.5 for walking, so a body that cannot finish the trip lives
        longer by not starting it —this is a feasibility rule, not a preference.
        """
        if self._trip_distance is None:
            return True
        return observation.energy - self._trip_cost(key) > 0.0

    def _conserve_ceiling(self, key: State) -> float:
        """Energy above which the tank can pay for the walk to the next meal.

        The forage threshold plus the energy the trip itself will cost, i.e. the
        body departs when ``energy - trip_cost`` is at most the threshold. Priced
        by the measured stride, so a body that moves half as far per step has to
        leave with twice the reserve. Journalled, and used by the constraint as
        the check that a trip is affordable at all —spending the tank on a walk
        the body cannot finish is the one purchase no constraint should allow.
        """
        return self._forage_threshold + self._trip_cost(key)

    def _has_meal_to_wait_for(self, step: int) -> bool:
        """Replete is only worth conserving when something is left to spend it on.

        With no remembered meal the alternative to conserving is not waste but
        the search the body has to make anyway, and making it now means making it
        with a fuller tank.

        v2 adds "trusted and fresh": conserving the tank on the strength of a
        single noisy sighting —or of a meal it has not seen for
        ``BELIEF_MAX_AGE`` steps —is what left the individual resting out its
        whole tank in the world where it could not see the meal again (docs/12 §2).
        """
        return bool(self.use_memory) and self.memory.trusts_food(step)

    # -- component 2: spatial memory -----------------------------------
    def _believed_nearest(
        self, observation: Observation
    ) -> tuple[float, float, float, int] | None:
        """Nearest visible meal, at the position the body believes it is at.

        The raw observation is a measurement with noise on it; with the memory on,
        the position used is the filtered belief for that entity. Walking to the
        raw sighting is walking to a point that moves every step (docs/10 §4.2).
        """
        best = None
        for resource in observation.visible_resources:
            x, y, count, _spread = self._entity_position(resource, observation.step)
            distance = math.hypot(x - observation.position[0], y - observation.position[1])
            if best is None or distance < best[0]:
                best = (distance, x, y, count)
        return best

    def _desired(self, observation: Observation) -> tuple[str, tuple[float, float] | None]:
        """Preference before the constraint filters it: eat, or walk somewhere.

        Foraging is gated on hunger because the energy cap makes an early bite
        waste most of the charge: a resource gives its full 25 only while at least
        25 of headroom is left, i.e. up to 76 energy. Walking toward remembered
        food is *not* gated on hunger, because the memory keeps food on the map
        and coming back for it later is free while not coming back is not.

        Whether walking happens at all is the constraint's decision, not this
        one's: rule 3 there turns "walk" into "rest" while the tank is full. The
        distance the chosen target sits at is recorded, because the constraint
        prices the trip in energy and cannot do that without it.
        """
        hungry = observation.energy <= self._forage_threshold
        visible = self._believed_nearest(observation)
        if visible is not None:
            distance, x, y, _count = visible
            if hungry and distance <= self._interaction_radius:
                self._trip_distance = None
                return ("forage", None)
            if distance > self._interaction_radius:
                self._trip_distance = distance
                return ("move", _unit(
                    x - observation.position[0],
                    y - observation.position[1],
                ))
        if not self.use_memory:
            self._trip_distance = None
            return self._wander(observation)
        target = self.memory.target(observation.position, observation.step)
        if target is None:
            self._trip_distance = None
            return ("rest", None)
        self.last_target_cell = self.memory.index_of(*target)
        self._trip_distance = math.hypot(
            target[0] - observation.position[0], target[1] - observation.position[1]
        )
        return ("move", _unit(target[0] - observation.position[0], target[1] - observation.position[1]))

    def _wander(self, observation: Observation) -> tuple[str, tuple[float, float]]:
        """Memory-free exploration: sweep a heading and turn when a wall blocks it."""
        position = observation.position
        if self._previous_position is not None and self._intended_step > 0:
            moved = math.hypot(
                position[0] - self._previous_position[0],
                position[1] - self._previous_position[1],
            )
            if moved < 0.5 * self._intended_step:
                self._heading = (-self._heading[1], self._heading[0])
        self._previous_position = position
        self._intended_step = self._step
        return ("move", self._heading)

    def _select(self, allowed: list[int], desired: tuple[str, tuple[float, float] | None]) -> int:
        kind, direction = desired
        if direction is None:
            direction = (0.0, 0.0)

        def score(index: int) -> float:
            action = self._actions[index]
            if action.kind is ActionType.MOVE:
                return direction[0] * action.dx + direction[1] * action.dy
            if action.kind is ActionType.FORAGE:
                return 3.0 if kind == "forage" else -20.0
            return 3.0 if kind == "rest" else -10.0

        best = max(score(index) for index in allowed)
        tied = [index for index in allowed if score(index) == best]
        return tied[0] if len(tied) == 1 else self._rng.choice(tied)

    # -- component 3: the model's own bookkeeping ----------------------
    def _encode(self, observation: Observation) -> State:
        """The key the model needs, i.e. only what determines the next body state.

        Energy decides how much a forage can gain (the cap), so it is bucketed.
        Integrity is decided by whether the resulting position lands inside a
        hazard, so the key carries whether a hazard is close enough to matter
        *for this body* (its own interaction radius plus its own measured stride —        a hazard 1.8 away is a threat to a full-stride body and not to a
        half-stride one). Nothing else enters the key.

        Three changes since v1, all of them earning their slot by what they let
        the table resolve:

        * the stride class is part of the state, because a prediction about a body
          that moves half as far per step is a different prediction, and without
          it the table cannot represent "I am a different body now" (docs/12 §1);
        * the food slot becomes the four-way belief code ``_food_code`` returns,
          which distinguishes a meal seen once through noise from one corroborated
          over several sightings and from one already in reach. The v1 key had a
          single bit here and could not tell those apart (docs/12 §2);
        * the hazard slot collapses from bearing x distance band (25 values) to
          "inside my own damage range or not", because the *direction* to avoid is
          now screened geometrically by the constraint (``_lands_in_danger``)
          rather than learned. That is what pays for the two slots above: the key
          grows in what it can distinguish without growing in size (docs/08 §4
          measured what a key that is too fine costs).
        """
        energy_bucket = min(
            ENERGY_BUCKETS - 1,
            int(observation.energy / (self._max_energy / ENERGY_BUCKETS)),
        )
        hazard = self._believed_hazard_distance(observation)
        hazard_code = int(hazard is not None and hazard <= self._flee_radius)
        return (
            energy_bucket,
            self._food_code(observation),
            hazard_code,
            self._stride_class(),
        )

    def _believed_hazard_distance(self, observation: Observation) -> float | None:
        """Distance to the nearest visible hazard, at its believed position."""
        best = None
        for hazard in observation.visible_hazards:
            x, y, _count, _spread = self._entity_position(hazard, observation.step)
            distance = math.hypot(x - observation.position[0], y - observation.position[1])
            if best is None or distance < best:
                best = distance
        return best

    def _food_code(self, observation: Observation) -> int:
        """How sure the body is that a meal is available, and whether it is in reach.

        ``0`` nothing believed edible; ``1`` believed from a single sighting, whose
        position still carries that sighting's noise; ``2`` believed from
        corroborating sightings but out of reach; ``3`` believed and inside the
        interaction radius. The distinction the v1 key could not represent is 1
        against 2, and under degraded sensing that is the difference between a
        guess and a belief (docs/12 §2).

        With the memory component off there is no belief to report: a visible meal
        is a single sighting of the current frame, and nothing remembered is
        anything at all.
        """
        here = observation.position
        sightings = 0
        in_reach = False
        for resource in observation.visible_resources:
            x, y, count, _spread = self._entity_position(resource, observation.step)
            sightings = max(sightings, count)
            if math.hypot(x - here[0], y - here[1]) <= self._interaction_radius:
                in_reach = True
        if in_reach:
            return 3
        if sightings:
            return 2 if sightings >= TRUSTED_SIGHTINGS else 1
        if not self.use_memory:
            return 0
        remembered = self.memory.nearest_food_belief(here, observation.step)
        if remembered is None:
            return 0
        return 2 if remembered[1] >= TRUSTED_SIGHTINGS else 1

    def _describe(self, key: State, index: int, observation: Observation) -> dict[str, object]:
        d_energy, d_integrity, damage_rate = self.model.predict(key, index)
        predicted_energy = round(observation.energy + d_energy, 6)
        predicted_integrity = round(observation.integrity + d_integrity, 6)
        return {
            "model_version": self.model.version,
            "policy_version": self.version,
            "predicted_energy": predicted_energy,
            "predicted_integrity": predicted_integrity,
            "predicted_viable": min(predicted_energy, predicted_integrity) > 0.0,
            "predicted_damage_rate": round(damage_rate, 6),
            "accepted_updates": self.model.accepted,
            "rolled_back_updates": self.model.rolled_back,
            "target_cell": self.last_target_cell,
            # Body schema, journalled per step: the stride the body has measured,
            # the displacement it is asking for, and what the constraint thinks
            # the current trip costs. Without these the "it plans in its own
            # geometry" claim would not be checkable from the log.
            "stride_ratio": round(self.stride_ratio, 6),
            "step_length": round(self._step, 6),
            "trip_distance": (
                None if self._trip_distance is None else round(self._trip_distance, 6)
            ),
            "conserve_ceiling": round(self._conserve_ceiling(key), 6),
        }


@dataclass(frozen=True)
class TrainingReport:
    episodes: int
    horizon: int
    steps: int
    budget_steps: int
    forage_threshold: float
    mean_episode_steps: float
    late_mean_steps: float
    model_version: int
    model_accepts: int
    model_rollbacks: int
    last_validation_error: float | None
    use_memory: bool
    use_constraint: bool
    use_online_update: bool
    train_seed_offset: int = TRAIN_SEED_OFFSET

    def to_dict(self) -> dict[str, object]:
        return {
            "episodes": self.episodes,
            "horizon": self.horizon,
            "steps": self.steps,
            "budget_steps": self.budget_steps,
            "forage_threshold": self.forage_threshold,
            "mean_episode_steps": round(self.mean_episode_steps, 3),
            "late_mean_steps": round(self.late_mean_steps, 3),
            "model_version": self.model_version,
            "model_accepts": self.model_accepts,
            "model_rollbacks": self.model_rollbacks,
            "last_validation_error": (
                None if self.last_validation_error is None
                else round(self.last_validation_error, 6)
            ),
            "use_memory": self.use_memory,
            "use_constraint": self.use_constraint,
            "use_online_update": self.use_online_update,
            "train_seed_offset": self.train_seed_offset,
        }


def train_candidate(
    budget_steps: int = DEFAULT_TRAIN_BUDGET,
    horizon: int = 300,
    seed: int = 0,
    forage_threshold: float = DEFAULT_FORAGE_THRESHOLD,
    use_memory: bool = True,
    use_constraint: bool = True,
    use_online_update: bool = True,
    update_log=None,
) -> tuple[ViabilityCandidate, TrainingReport]:
    """Collect experience on training worlds, then freeze for evaluation."""
    if budget_steps <= 0:
        raise ValueError("training budget must be positive")
    if horizon <= 0:
        raise ValueError("horizon must be positive")
    episodes = budget_steps // horizon
    if episodes < 1:
        raise ValueError("training budget must allow at least one episode")
    template = make_world(TRAIN_SEED_OFFSET)
    agent = ViabilityCandidate(
        max_energy=template.max_energy,
        max_move=template.max_move_distance,
        interaction_radius=template.interaction_radius,
        sensor_radius=template.sensor_radius,
        max_integrity=template.max_integrity,
        forage_threshold=forage_threshold,
        seed=seed,
        use_memory=use_memory,
        use_constraint=use_constraint,
        use_online_update=use_online_update,
    )
    agent.update_log = update_log
    results = []
    for episode in range(episodes):
        config = make_world(TRAIN_SEED_OFFSET + episode)
        results.append(run_episode(ViabilityEnv(config), agent, horizon))
    agent.freeze()
    window = max(1, episodes // 4)
    return agent, TrainingReport(
        episodes=episodes,
        horizon=horizon,
        steps=sum(result.steps for result in results),
        budget_steps=budget_steps,
        forage_threshold=forage_threshold,
        mean_episode_steps=statistics.fmean(result.steps for result in results),
        late_mean_steps=statistics.fmean(result.steps for result in results[-window:]),
        model_version=agent.model.version,
        model_accepts=agent.model.accepted,
        model_rollbacks=agent.model.rolled_back,
        last_validation_error=agent.model.last_validation_error,
        use_memory=use_memory,
        use_constraint=use_constraint,
        use_online_update=use_online_update,
    )


def build_candidate(config, seed: int = 0, **overrides) -> ViabilityCandidate:
    """Untrained candidate for a specific world (tests and smoke runs)."""
    return ViabilityCandidate(
        max_energy=config.max_energy,
        max_move=config.max_move_distance,
        interaction_radius=config.interaction_radius,
        sensor_radius=config.sensor_radius,
        max_integrity=config.max_integrity,
        seed=seed,
        **overrides,
    )


GENESIS_HASH = "0" * 64
"""Previous-hash of the first record in an audit chain (``event_log.JsonlEventLog``)."""


def _canonical_digest(payload: dict[str, object]) -> str:
    """SHA-256 over the canonical JSON form of a checkpoint's protected state.

    The ``integrity`` block is excluded by definition: it carries this very
    digest, so hashing the whole payload would be a self-referential (hence
    unsatisfiable) fixed point. Every caller — the saver, the loader and the
    tamper tests — passes the same exclusion, keeping one semantics.
    """
    import hashlib
    import json

    protected = {key: value for key, value in payload.items() if key != "integrity"}
    canonical = json.dumps(
        protected, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _implementation_sha256() -> str:
    """Hash of this module, recorded in the manifest for provenance."""
    import hashlib
    import pathlib

    return hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()


def _restore_rng(data: dict[str, object]) -> random.Random:
    """Rebuild a Random from the JSON-safe form written by the checkpoint."""
    state = (data["version"], tuple(data["internal"]), data["gauss"])
    rng = random.Random()
    rng.setstate(state)
    return rng


def load_candidate_checkpoint(
    path, *, use_memory: bool | None = None, reopen_update_log: bool = False
):
    """Rebuild a candidate from a P1 checkpoint, exactly as saved.

    The returned object continues the same life: same fitted tables, same
    buffers and counters, same RNG streams, same version chain, same memory,
    same body state (including the *unmeasured* stride, which stays ``None``).

    ``reopen_update_log`` defaults to ``False`` on purpose: reopening the saved
    path would make a restored life append to the same audit ledger as the
    original one, and the hash chain head would then come from the file's
    current tail instead of the state captured in the checkpoint. Callers that
    truly want to continue one ledger must ask for it explicitly — and then the
    chain head must still match, or the attach is refused
    (:meth:`ViabilityCandidate.attach_update_log`, docs/17 §13.3).

    A checkpoint whose recorded state no longer matches its digest, or whose
    file no longer matches the hash registered beside it, is refused.
    """
    import hashlib
    import json
    import pathlib

    target = pathlib.Path(path)
    payload = json.loads(target.read_text(encoding="utf-8"))
    if payload.get("checkpoint_version") != 2:
        raise ValueError(f"unsupported checkpoint_version: {payload.get('checkpoint_version')}")
    manifest_path = target.with_name(target.name + ".manifest.json")
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if manifest.get("checkpoint_sha256") != actual:
            raise ValueError(
                f"{target.name} no longer matches its registered manifest: file hash "
                f"{actual[:12]} != recorded {str(manifest.get('checkpoint_sha256'))[:12]}"
            )
    integrity = payload.get("integrity") or {}
    protected = {key: value for key, value in payload.items() if key != "integrity"}
    if integrity.get("protected_digest") != _canonical_digest(protected):
        raise ValueError(
            f"{target.name} protected state does not match its digest: it was edited "
            "after it was saved"
        )
    body = payload["body"]

    candidate = ViabilityCandidate.__new__(ViabilityCandidate)
    candidate._nominal_step = body["nominal_step"]
    candidate._step = body["step"]
    candidate._stride_ratio = body["stride_ratio"]
    candidate._trip_distance = body["trip_distance"]
    candidate._forage_threshold = body["forage_threshold"]
    candidate._interaction_radius = body["interaction_radius"]
    candidate.use_memory = body["use_memory"] if use_memory is None else use_memory
    candidate.use_constraint = body["use_constraint"]
    candidate.use_online_update = body["use_online_update"]
    candidate.episodic_action_memory = None
    candidate._actions = tuple(
        Action(ActionType(item["kind"]), item["dx"], item["dy"]) for item in body["actions"]
    )
    candidate._heading = tuple(body["heading"])
    candidate._previous_position = (
        None if body["previous_position"] is None else tuple(body["previous_position"])
    )
    candidate._intended_step = body["intended_step"]
    candidate._pending_move = (
        None
        if body["pending_move"] is None
        else (tuple(body["pending_move"]["position"]), body["pending_move"]["requested"])
    )
    candidate.last_target_cell = body["last_target_cell"]
    candidate.last_prediction = body["last_prediction"]
    candidate._rng = _restore_rng(payload["candidate_rng"])
    candidate.memory = SpatialMemory()
    candidate.memory.restore(payload["memory"])

    saved = payload["model"]
    model = OnlineViabilityModel(
        refit_interval=saved["refit_interval"],
        validation_stride=saved["validation_stride"],
        validation_capacity=saved["validation_capacity"],
        fit_capacity=saved["fit_capacity"],
    )
    model.version = saved["version"]
    model.accepted = saved["accepted"]
    model.rolled_back = saved["rolled_back"]
    model._fit_seen = saved["fit_seen"]
    model._validation_seen = saved["validation_seen"]
    model.last_validation_error = saved["last_validation_error"]
    def typed_sample(sample):
        """JSON turns tuples into lists; a State key must come back a tuple."""
        key = tuple(int(field) for field in sample[0])
        return (key, int(sample[1])) + tuple(float(value) for value in sample[2:])

    model._fit_buffer = [typed_sample(sample) for sample in saved["fit_buffer"]]
    model._validation_buffer = deque(
        (typed_sample(sample) for sample in saved["validation_buffer"]),
        maxlen=saved.get("validation_capacity", model._validation_buffer.maxlen),
    )
    model.journal = [dict(entry) for entry in saved.get("journal", [])]
    model._rng = _restore_rng(saved["model_rng"])
    sums = {}
    for item in saved["sums"]:
        key = tuple(item["key"])
        sums[(key, item["index"])] = list(item["value"])
    priors = {item["index"]: list(item["value"]) for item in saved["priors"]}
    model.current = _FittedModel(sums, priors) if sums or priors else None
    if model.current is not None and model.current.signature() != saved["current_signature"]:
        raise ValueError("restored model signature does not match the checkpoint")
    candidate.model = model
    limits = payload["limits"]
    candidate._seed = limits["seed"]
    candidate._max_energy = limits["max_energy"]
    candidate._max_integrity = limits["max_integrity"]
    candidate._max_move = limits["max_move"]
    candidate._sensor_radius = limits["sensor_radius"]
    # Derived indices come from the restored action order, never from a template
    # built for the same seed (docs/17 §12.2-4).
    candidate._move_indices = tuple(
        index
        for index, action in enumerate(candidate._actions)
        if action.kind is ActionType.MOVE
    )
    candidate._forage_index = next(
        index
        for index, action in enumerate(candidate._actions)
        if action.kind is ActionType.FORAGE
    )
    # Required, not defaulted: a checkpoint missing its counters must fail here
    # rather than resume as a fresh life that quietly forgot what it had done.
    runtime = payload["runtime"]
    candidate._steps = int(runtime["candidate_steps"])
    candidate._learning_enabled = bool(runtime["learning_enabled"])
    # Flag added after the formal start checkpoint was registered; that file
    # legitimately lacks it, and the only sane default for a saved life is
    # "not paused" — pause is an arm-treatment decision, not inherited state.
    candidate._updates_paused = bool(runtime.get("updates_paused", False))
    candidate._pending = None
    candidate.checkpoint_path = str(target)
    candidate.checkpoint_update_log = runtime.get("update_log")
    if candidate.checkpoint_update_log is not None and reopen_update_log:
        candidate.attach_update_log(mode="resume")
    else:
        candidate.update_log = None
    return candidate
