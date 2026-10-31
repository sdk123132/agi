"""FEMA-style nearest-neighbour episodic baseline (external-review control).

The lightest possible use of the same A1 memory products, registered as the
"naive cross-world memory" control: raw k-NN voting over DAMAGE-family atoms.
For a candidate action the memory is filtered to DAMAGE atoms sharing the
query's ``(sector_delta, distance_band)`` category, the ``k`` nearest records
by raw position Euclidean distance are taken, and the action is vetoed when
damage votes are at least safe votes. No projector of its own, no
counterevidence threshold, no ``min_damage_support``, no lifecycle or clock
machinery: records are used exactly as ingested, and positions are compared
raw across training and target worlds -- that naive cross-world transfer is
the point of the baseline.

The frozen v4 files are not modified. The baseline reads the same
``EpisodicMemory`` projection products the frozen arm builds (positions come
from the source episode logs via ``episodic_journal.SourceResolver``, which
verifies every source record hash) and swaps only the action-time vetoer:
``FemaActionAdapter`` is a drop-in for ``EpisodicActionMemory.filter_actions``.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

from .environment import ActionType, Observation
from .episodic_action import ActionDecision
from .episodic_action_v4 import damage_query_v4
from .episodic_journal import SourceResolver
from .episodic_memory import EpisodicMemory
from .episodic_projector import _nearest
from .episodic_types import BodyKey, OutcomeType, RelationType, Scope

FEMA_VETO_RULES = ("damage_ge_safe", "damage_gt_safe")


@dataclass(frozen=True)
class FemaRecord:
    """One memory atom as the baseline sees it: (world, position, action, outcome).

    ``position`` is the post-step world position of the source event -- the same
    position the v4 projector used for the atom's distance band. ``world_seed``
    and ``segment_index`` are carried for diagnostics only; the vote never
    filters on them (cross-world use is the baseline's defining behaviour).
    """

    atom_id: str | None
    world_seed: int | None
    segment_index: int | None
    position: tuple[float, float]
    sector_delta: int | None
    distance_band: int
    outcome: OutcomeType


def _record_distance(record_position: tuple[float, float], query_position: tuple[float, float]) -> float:
    return math.hypot(record_position[0] - query_position[0], record_position[1] - query_position[1])


def apply_veto_rule(damage_votes: int, safe_votes: int, *, rule: str) -> bool:
    """Apply the registered voting rule to one neighbour set's votes."""
    if rule == "damage_ge_safe":
        return damage_votes >= safe_votes
    if rule == "damage_gt_safe":
        return damage_votes > safe_votes
    raise ValueError(f"unknown veto rule: {rule!r}")


class FemaVeto:
    """Raw k-NN damage-vs-safe vote within one (sector_delta, distance_band) category."""

    def __init__(self, records, *, k: int = 3, veto_rule: str = "damage_ge_safe"):
        if k < 1:
            raise ValueError("k must be positive")
        if veto_rule not in FEMA_VETO_RULES:
            raise ValueError(f"veto_rule must be one of {FEMA_VETO_RULES}, got {veto_rule!r}")
        self.k = k
        self.veto_rule = veto_rule
        self._records = tuple(records)

    @property
    def records(self) -> tuple[FemaRecord, ...]:
        return self._records

    def vote(
        self,
        sector_delta: int | None,
        position: tuple[float, float],
        distance_band: int,
    ) -> tuple[int, int, tuple[FemaRecord, ...]]:
        """Return ``(damage_votes, safe_votes, neighbours)`` for one query.

        Neighbours are the up-to-``k`` nearest same-band, same-sector records by
        Euclidean position distance, with deterministic tie-breaking on
        ``(distance, position, atom_id)``. An empty neighbour set votes nothing.
        """
        candidates = [
            record
            for record in self._records
            if record.sector_delta == sector_delta and record.distance_band == distance_band
        ]
        candidates.sort(
            key=lambda record: (
                _record_distance(record.position, position),
                record.position,
                record.atom_id or "",
            )
        )
        neighbours = tuple(candidates[: self.k])
        damage_votes = sum(1 for record in neighbours if record.outcome is OutcomeType.DAMAGED)
        safe_votes = sum(1 for record in neighbours if record.outcome is OutcomeType.NO_EFFECT)
        return damage_votes, safe_votes, neighbours

    def veto(self, sector_delta: int | None, position: tuple[float, float], distance_band: int) -> bool:
        """True when the query's neighbour votes reach the registered rule.

        An empty memory (or an empty category) always abstains: the baseline
        never vetoes without evidence.
        """
        damage_votes, safe_votes, neighbours = self.vote(sector_delta, position, distance_band)
        if not neighbours:
            return False
        return apply_veto_rule(damage_votes, safe_votes, rule=self.veto_rule)


def fema_records_from_memory(
    memory: EpisodicMemory,
    resolver: SourceResolver,
    *,
    body_key: BodyKey | None = None,
) -> list[FemaRecord]:
    """Build the baseline's record list from an ``EpisodicMemory``.

    Reads every ingested DAMAGE-family atom (both outcomes, any lifecycle -- the
    baseline has no lifecycle machinery) from the memory's projection products
    and resolves each atom's world position from its source episode log record
    (the post-step observation position, i.e. the position the v4 projector used
    for the atom's distance band). ``resolver`` verifies the source record hash,
    so every position is auditable back to the episode log. ``body_key``
    optionally restricts records to one body.
    """
    records: list[FemaRecord] = []
    # Single-package access to the ingested atoms, precedented by the probe
    # scripts (memory._atoms is the projection product; the journal's
    # transition_observed payload carries only body/scope/source, not the key,
    # so the atoms are the authoritative read here).
    for atom_id in sorted(memory._atoms):
        atom = memory._atoms[atom_id]
        if atom.key.relation is not RelationType.DAMAGE:
            continue
        if body_key is not None and atom.key.body != body_key:
            continue
        record = resolver.resolve(atom.source)
        position = record["payload"]["observation"]["position"]
        records.append(
            FemaRecord(
                atom_id=atom.atom_id,
                world_seed=atom.source.world_seed,
                segment_index=atom.source.segment_index,
                position=(float(position[0]), float(position[1])),
                sector_delta=atom.key.sector_delta,
                distance_band=int(atom.key.distance_band),
                outcome=atom.key.outcome,
            )
        )
    return records


class FemaActionAdapter:
    """Drop-in replacement for ``EpisodicActionMemory`` in the baseline arm.

    Same ``filter_actions`` signature and the same "veto only while an
    alternative remains" fallback as the frozen arm. The query's categorical
    part (``sector_delta``, ``distance_band``) is computed with ``query_factory``
    (frozen ``damage_query_v4`` by default) at the expected landing point, so it
    matches the shared projection products; the decision itself is the raw k-NN
    vote. The record list is rebuilt from the live memory on every call, so
    damage accumulated in the target world so far is visible -- exactly as the
    frozen arm's recall sees its own growing LIFE-scope memory.
    """

    def __init__(
        self,
        memory: EpisodicMemory,
        *,
        world_seed: int,
        body_key: BodyKey,
        resolver: SourceResolver,
        scope: Scope = Scope.LIFE,
        k: int = 3,
        veto_rule: str = "damage_ge_safe",
        query_factory=damage_query_v4,
    ):
        self.memory = memory
        self.world_seed = world_seed
        self.body_key = body_key
        self.resolver = resolver
        self.scope = scope
        self.k = k
        self.veto_rule = veto_rule
        self.query_factory = query_factory
        # Record-parity attributes with the frozen arm (the run record reads
        # them). The k-NN vote has no counterevidence threshold, no minimum
        # support and no clock/lifecycle machinery, so the honest values are
        # False / 0 / 0.
        self.counterevidence = False
        self.min_damage_support = 0
        self.life_step_offset = 0
        self._decision_events: list[ActionDecision] = []

    @property
    def decision_events(self) -> tuple[ActionDecision, ...]:
        return tuple(self._decision_events)

    def filter_actions(
        self,
        observation: Observation,
        actions: tuple,
        allowed: list[int],
        current_step_in_life: int,
    ) -> list[int]:
        hazard = _nearest(observation, observation.visible_hazards)
        if hazard is None or not allowed:
            return list(allowed)
        records = fema_records_from_memory(self.memory, self.resolver, body_key=self.body_key)
        vetoer = FemaVeto(records, k=self.k, veto_rule=self.veto_rule)
        filtered = []
        for index in allowed:
            action = actions[index]
            query = self.query_factory(observation, action, hazard, self.body_key, self.memory.config)
            if action.kind is ActionType.MOVE:
                position = (observation.position[0] + action.dx, observation.position[1] + action.dy)
            else:
                position = observation.position
            damage_votes, safe_votes, neighbours = vetoer.vote(
                query.sector_delta, position, query.distance_band
            )
            vetoed = bool(neighbours) and apply_veto_rule(damage_votes, safe_votes, rule=self.veto_rule)
            references = tuple(record.atom_id for record in neighbours if record.atom_id is not None)
            self._decision_events.append(
                ActionDecision(
                    query_key=query,
                    action_index=index,
                    memory_read_references=references,
                    vetoed=vetoed,
                    allowed_before=tuple(allowed),
                    safe_memory_read_references=tuple(
                        record.atom_id
                        for record in neighbours
                        if record.atom_id is not None and record.outcome is OutcomeType.NO_EFFECT
                    ),
                    damage_support=damage_votes,
                    safe_support=safe_votes,
                )
            )
            if not vetoed:
                filtered.append(index)
        return filtered or list(allowed)
