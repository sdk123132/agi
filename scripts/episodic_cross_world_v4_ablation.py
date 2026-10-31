"""Single-component ablation variant of the frozen v4 cross-world probe.

Authorized by docs/30 §10 (v5 = BENEFIT branch) and docs/33 §6: on independent
seeds, disable exactly one of the three v4 mechanism repairs (v4 preregistration
§2) while every other bit of the frozen v4 configuration stays unchanged.

The frozen files are never modified. This script imports the frozen mechanism
and probe functions and only changes the injection points:

- ``clock``: continuous life clock off -> ``EpisodicActionMemory``
  gets ``life_step_offset=0`` instead of ``training.steps``
  (frozen injection point: episodic_cross_world_v4_probe.py:91). The frozen
  ``damage_query_v4`` / ``project_transition_v4`` objects are used unchanged.
- ``action_key``: action-aware stationary DAMAGE key off -> stationary actions
  key on the v3 sector delta (``_sector_delta`` == 0) instead of the
  action-aware ``None`` (frozen: episodic_action_v4.py:50-57 query,
  :75 projection). The v4 body-contact distance band is preserved.
- ``distance_band``: body-contact distance band off -> bands follow the v3
  outer bins ``_distance_band_at`` (episodic_projector.py:32-35) instead of
  ``distance_band_at_v4`` (frozen: episodic_action_v4.py:28-39, used at :56
  and :74). The stationary ``None`` sector is preserved.

Equivalence argument: the two wrapper pairs below each touch exactly one field
of the DAMAGE ``EpisodeKey`` (sector_delta for ``action_key``, distance_band
for ``distance_band``) on both the projection and the query side, reusing the
frozen functions for everything else; the atom identity is recomputed with the
frozen ``deterministic_atom_id`` and all other atom fields (scope, ttl,
importance, ``projector_version="episodic-projector-v4"``) pass through
untouched. A0 stays the memory-less control, byte-identical in structure to
the frozen probe. The ablation identity lives in the summary protocol block
(``ablated_component`` plus the disabled flag = False); ``projector_version``
stays ``episodic-projector-v4`` because the ablation is a configuration of the
v4 mechanism, not a new mechanism.

Output layout mirrors ``episodic_cross_world_v4_probe.py`` exactly
(summary.json + per-arm episode/memory logs) so the parameterized merge
(``scripts/episodic_v4_ablation_merge.py``) can mirror the v5 assertions.

Independent of the single-component ablations, ``--fema-baseline`` runs the
external-review control: the same two-arm structure and the same frozen v4
projection products, but A1's vetoer is ``FemaActionAdapter``/``FemaVeto``
(``viability_agi/episodic_fema.py``) -- raw k-NN damage-vs-safe voting over
same-band, same-sector memory records with raw cross-world position distance --
instead of the frozen recall + counterevidence machinery. It is deliberately
not a fourth ``--ablate`` value (that switch removes a component; this one
substitutes a baseline mechanism), and it is mutually exclusive with
``--ablate``. The protocol block records ``fema_baseline`` plus ``fema_k`` and
``fema_veto_rule``; per-life A1 records additionally carry ``fema_baseline``,
``fema_k`` and ``fema_veto_rule``.

``--fema-ablate-action-key`` (docs/50 §A, alignment confirmation): with
``--fema-baseline``, the fema arm's ``action_aware_stationary_key`` is disabled
-- stationary DAMAGE records are projected with the v3 sector value
(``project_transition_v4_without_action_aware_stationary_key``) and
stationary-action queries key on the same value
(``damage_query_v4_without_action_aware_stationary_key``) -- so the fema arm
carries the same action-key configuration as the registered v4.1 arm while
every other fema semantic (k, veto rule, raw k-NN vote, record ingestion) is
unchanged. Without the flag the fema path is bit-identical to the registered
femacomp runner. The protocol block records the disabled
``action_aware_stationary_key`` plus ``fema_ablate_action_key=True``; per-life
A1 records carry ``fema_ablate_action_key`` as well.

FEMA factor add-backs (docs/superpowers/specs/2026-11-01-episodic-fema-factor-
decomposition-preregistration.md §2): five v4.1 factors added to the FEMA-akoff
base one at a time, each behind its own switch, composable by design (the
registered experiment opens exactly one per arm):

- ``--fema-ce`` (F_CE): ``counterevidence=True`` -- the veto needs damage votes
  strictly greater than safe votes. On the fema base (no safe-memory machinery
  of its own) this is exactly the registered ``damage_gt_safe`` voting rule, so
  the switch reuses the existing ``--fema-veto-rule`` path: the effective veto
  rule becomes ``damage_gt_safe`` and the protocol/records state
  ``fema_counterevidence=True``.
- ``--fema-mds N`` (F_MDS): ``min_damage_support=N`` -- no veto below N damage
  votes (on top of the registered ``damage_ge_safe`` rule).
- ``--fema-clock`` (F_CLOCK): continuous life clock -- ``life_step_offset``
  becomes ``training.steps`` and the record set is filtered by the frozen
  ``EpisodicMemory.recall`` visibility rule (future atoms, ``valid_from`` /
  ``valid_to``, lifecycle ACTIVE) evaluated at
  ``life_step_offset + current_step_in_life`` (episodic_memory.py:114-121).
- ``--fema-recall-v41`` (F_RECALL): v4.1 relative-geometry recall -- the query
  key from the frozen action-key-off key function matches records by exact
  ``EpisodeKey`` equality (the NO_EFFECT outcome variant supplies the safe
  votes) instead of the raw-coordinate k-NN; the veto rule stays
  ``damage_ge_safe`` and an empty recall set abstains as before.
- ``--fema-decision-v41`` (F_DECISION): the frozen v4.1 decision
  (``EpisodicActionMemory`` imported unmodified, ``counterevidence=True``,
  ``min_damage_support=2``, per-action veto + ``filtered or allowed`` fallback)
  replaces the FEMA vote, with recall still the FEMA k-NN via
  ``FemaKnnDecisionBridge`` (the frozen decision path consumes a
  ``memory.recall``; the bridge splits the FEMA k-NN neighbours by the queried
  outcome). Mutually exclusive with the other factor switches.

Every switch is inert unless passed: with no factor switch the fema path takes
the original ``FemaActionAdapter`` branch and the decisions are bit-identical
(tested in ``tests/test_episodic_fema_factors.py``). The protocol block and the
per-life A1 records carry the full factor state (``fema_counterevidence``,
``fema_min_damage_support``, ``fema_life_clock``, ``fema_recall_mode``,
``fema_decision_mode``). The frozen files are never modified: this script only
subclasses/injects.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass, replace
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from scripts.episodic_action_engagement_probe import damage_event_count, load_probe_agent  # noqa: E402
from scripts.episodic_action_probe import (  # noqa: E402
    MEMORY_CONFIG,
    body_key_for,
    damage_events_per_hundred,
    summarise,
)
from scripts.episodic_cross_world_probe import _actions  # noqa: E402
from scripts.episodic_cross_world_v4_probe import transfer_engagement_gate_v4  # noqa: E402
from viability_agi.environment import ActionType, ViabilityEnv  # noqa: E402
from viability_agi.episodic_action import ActionDecision, EpisodicActionMemory  # noqa: E402
from viability_agi.episodic_action_v4 import (  # noqa: E402
    PROJECTOR_VERSION_V4,
    damage_query_v4,
    project_transition_v4,
)
from viability_agi.episodic_fema import (  # noqa: E402
    FEMA_VETO_RULES,
    FemaActionAdapter,
    FemaVeto,
    apply_veto_rule,
    fema_records_from_memory,
)
from viability_agi.episodic_journal import EpisodicJournal, SourceResolver  # noqa: E402
from viability_agi.episodic_memory import EpisodicMemory  # noqa: E402
from viability_agi.episodic_projector import _distance_band_at, _nearest, _sector_delta  # noqa: E402
from viability_agi.episodic_shadow import EpisodicShadowObserver  # noqa: E402
from viability_agi.episodic_types import (  # noqa: E402
    EpisodeKey,
    LifecycleState,
    OutcomeType,
    RelationType,
    Scope,
    deterministic_atom_id,
)
from viability_agi.episode import run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from viability_agi.replay import replay  # noqa: E402

ABLATIONS = ("clock", "action_key", "distance_band")
PROTOCOL_FIELD = {
    "clock": "continuous_life_clock",
    "action_key": "action_aware_stationary_key",
    "distance_band": "body_contact_distance_band",
}


# --- action_key ablation: revert only the stationary sector to v3 semantics ---


def damage_query_v4_without_action_aware_stationary_key(previous, action, hazard, body, config):
    """v4 query with the stationary-sector repair reverted.

    Identical to the frozen ``damage_query_v4`` except that a stationary action
    keys on the v3 relative-sector value (``_sector_delta`` == 0 for a
    stationary action) instead of ``None``. The v4 body-contact band and the
    v4 landing rule are untouched.
    """
    key = damage_query_v4(previous, action, hazard, body, config)
    if action.kind is not ActionType.MOVE:
        key = replace(key, sector_delta=_sector_delta(previous, action, hazard))
    return key


def project_transition_v4_without_action_aware_stationary_key(previous, action, current, info, source, scope, body, config):
    """v4 projection with the stationary-sector repair reverted.

    Projects through the frozen ``project_transition_v4`` and, for stationary
    DAMAGE atoms only, replaces the action-aware ``sector_delta=None`` with the
    v3 ``_sector_delta`` value (0). The v4 distance band and every other atom
    field pass through untouched; the atom id is recomputed for the ablated key.
    """
    atom = project_transition_v4(previous, action, current, info, source, scope, body, config)
    if atom is None:
        return None
    key = atom.key
    if key.relation is RelationType.DAMAGE and action.kind is not ActionType.MOVE:
        hazard = _nearest(previous, previous.visible_hazards)
        assert hazard is not None
        key = replace(key, sector_delta=_sector_delta(previous, action, hazard))
    return replace(atom, atom_id=deterministic_atom_id(source, key), key=key)


# --- distance_band ablation: revert only the band edges to v3 semantics ---


def damage_query_v4_without_body_contact_distance_band(previous, action, hazard, body, config):
    """v4 query with the body-contact band repair reverted.

    Identical to the frozen ``damage_query_v4`` except that the distance band
    comes from the v3 outer bins (``_distance_band_at``) instead of
    ``distance_band_at_v4``. The v4 landing rule and the stationary ``None``
    sector are untouched.
    """
    landing = previous.position
    if action.kind is ActionType.MOVE:
        landing = (previous.position[0] + action.dx, previous.position[1] + action.dy)
    key = damage_query_v4(previous, action, hazard, body, config)
    return replace(key, distance_band=_distance_band_at(landing, hazard, config))


def project_transition_v4_without_body_contact_distance_band(previous, action, current, info, source, scope, body, config):
    """v4 projection with the body-contact band repair reverted.

    Projects through the frozen ``project_transition_v4`` and, for DAMAGE atoms
    only, replaces the v4 body-contact band with the v3 outer bins at the same
    position (current.position) and the same nearest hazard. The stationary
    ``None`` sector and every other atom field pass through untouched.
    """
    atom = project_transition_v4(previous, action, current, info, source, scope, body, config)
    if atom is None:
        return None
    key = atom.key
    if key.relation is RelationType.DAMAGE:
        hazard = _nearest(previous, previous.visible_hazards)
        assert hazard is not None
        key = replace(key, distance_band=_distance_band_at(current.position, hazard, config))
    return replace(atom, atom_id=deterministic_atom_id(source, key), key=key)


def ablation_kit(ablated: str) -> tuple:
    """Return (transition_projector, query_factory, life_step_offset_mode).

    ``clock`` reuses the frozen v4 function objects themselves; the other two
    use the wrapper pairs above. ``life_step_offset_mode`` is ``"zero"`` for
    the clock ablation and ``"training_steps"`` (frozen behaviour) otherwise.
    """
    if ablated == "clock":
        return project_transition_v4, damage_query_v4, "zero"
    if ablated == "action_key":
        return (
            project_transition_v4_without_action_aware_stationary_key,
            damage_query_v4_without_action_aware_stationary_key,
            "training_steps",
        )
    if ablated == "distance_band":
        return (
            project_transition_v4_without_body_contact_distance_band,
            damage_query_v4_without_body_contact_distance_band,
            "training_steps",
        )
    raise ValueError(f"unknown ablation: {ablated!r}")


def fema_projection_kit(fema: dict) -> tuple:
    """(projector, query_factory, life_step_offset_mode) for a fema-baseline arm.

    Frozen v4 objects by default; with ``ablate_action_key`` the wrapper pair
    reverts only the stationary sector to v3 semantics on both the projection
    and the query side, exactly as the ``action_key`` ablation does for the
    v4.1 arm (docs/50 §A alignment confirmation).
    """
    if fema.get("ablate_action_key"):
        return (
            project_transition_v4_without_action_aware_stationary_key,
            damage_query_v4_without_action_aware_stationary_key,
            "training_steps",
        )
    return project_transition_v4, damage_query_v4, "training_steps"


# --- FEMA factor add-backs (2026-11-01 factor decomposition preregistration) ---


FEMA_RECALL_MODES = ("fema_knn", "v41_key")
FEMA_DECISION_MODES = ("fema_vote", "v41_allowed_set")


def _fema_factors_active(fema: dict) -> bool:
    """True when any factor add-back switch is on (the base arm is inert)."""
    return bool(
        fema.get("counterevidence")
        or fema.get("min_damage_support", 0) > 0
        or fema.get("life_clock")
        or fema.get("recall_mode", "fema_knn") != "fema_knn"
        or fema.get("decision_mode", "fema_vote") != "fema_vote"
    )


@dataclass(frozen=True)
class FemaRecordFull:
    """``FemaRecord`` plus the full ``EpisodeKey`` and the lifecycle fields.

    The extra fields serve only the factor add-backs: ``key`` for the v4.1
    exact-key recall (F_RECALL) and the lifecycle fields for the frozen
    continuous-clock visibility rule (F_CLOCK). The ``FemaVeto`` vote reads
    only the ``FemaRecord`` fields, so a ``FemaRecordFull`` is a drop-in for
    the vote.
    """

    atom_id: str | None
    world_seed: int | None
    segment_index: int | None
    position: tuple[float, float]
    sector_delta: int | None
    distance_band: int
    outcome: OutcomeType
    key: EpisodeKey
    step_in_life: int
    valid_from: int
    valid_to: int | None
    lifecycle: LifecycleState


def fema_records_full(memory: EpisodicMemory, resolver: SourceResolver, *, body_key=None) -> list:
    """``fema_records_from_memory`` plus key/lifecycle fields (same filters)."""
    records = []
    for atom_id in sorted(memory._atoms):
        atom = memory._atoms[atom_id]
        if atom.key.relation is not RelationType.DAMAGE:
            continue
        if body_key is not None and atom.key.body != body_key:
            continue
        record = resolver.resolve(atom.source)
        position = record["payload"]["observation"]["position"]
        records.append(
            FemaRecordFull(
                atom_id=atom.atom_id,
                world_seed=atom.source.world_seed,
                segment_index=atom.source.segment_index,
                position=(float(position[0]), float(position[1])),
                sector_delta=atom.key.sector_delta,
                distance_band=int(atom.key.distance_band),
                outcome=atom.key.outcome,
                key=atom.key,
                step_in_life=atom.source.step_in_life,
                valid_from=atom.valid_from,
                valid_to=atom.valid_to,
                lifecycle=atom.lifecycle,
            )
        )
    return records


def fema_record_visible(record: FemaRecordFull, current: int) -> bool:
    """The frozen ``EpisodicMemory.recall`` visibility rule for one record.

    Frozen reference: episodic_memory.py:114-121 (future atoms,
    ``valid_from``/``valid_to`` window, lifecycle ACTIVE unless
    ``include_dormant`` -- the action-time call never passes ``include_dormant``).
    """
    if record.step_in_life > current:
        return False
    if record.valid_from > current:
        return False
    if record.valid_to is not None and current > record.valid_to:
        return False
    return record.lifecycle is LifecycleState.ACTIVE


class FemaActionAdapterFactors(FemaActionAdapter):
    """``FemaActionAdapter`` with the four composable factor add-backs.

    F_CE (``counterevidence``) rides the registered ``damage_gt_safe`` veto
    rule; F_MDS (``min_damage_support``) adds a damage-vote gate on top of the
    registered rule; F_CLOCK (``life_clock`` + ``life_step_offset``) filters
    the record set by the frozen visibility rule at the shifted clock;
    F_RECALL (``recall_mode="v41_key"``) replaces the raw-coordinate k-NN with
    exact ``EpisodeKey`` matching. With every factor at its default the
    decisions are bit-identical to the frozen ``FemaActionAdapter``
    (tests/test_episodic_fema_factors.py).
    """

    def __init__(
        self,
        memory: EpisodicMemory,
        *,
        world_seed: int,
        body_key,
        resolver: SourceResolver,
        scope: Scope = Scope.LIFE,
        k: int = 3,
        veto_rule: str = "damage_ge_safe",
        query_factory=damage_query_v4,
        counterevidence: bool = False,
        min_damage_support: int = 0,
        life_clock: bool = False,
        life_step_offset: int = 0,
        recall_mode: str = "fema_knn",
    ):
        super().__init__(
            memory,
            world_seed=world_seed,
            body_key=body_key,
            resolver=resolver,
            scope=scope,
            k=k,
            veto_rule=veto_rule,
            query_factory=query_factory,
        )
        if recall_mode not in FEMA_RECALL_MODES:
            raise ValueError(f"recall_mode must be one of {FEMA_RECALL_MODES}, got {recall_mode!r}")
        if min_damage_support < 0:
            raise ValueError("min_damage_support must be non-negative")
        self.counterevidence = counterevidence
        self.min_damage_support = min_damage_support
        self.life_clock = life_clock
        self.life_step_offset = life_step_offset
        self.recall_mode = recall_mode

    def filter_actions(self, observation, actions, allowed, current_step_in_life):
        hazard = _nearest(observation, observation.visible_hazards)
        if hazard is None or not allowed:
            return list(allowed)
        records = fema_records_full(self.memory, self.resolver, body_key=self.body_key)
        if self.life_clock:
            current = self.life_step_offset + current_step_in_life
            records = [record for record in records if fema_record_visible(record, current)]
        filtered = []
        for index in allowed:
            action = actions[index]
            query = self.query_factory(observation, action, hazard, self.body_key, self.memory.config)
            if action.kind is ActionType.MOVE:
                position = (observation.position[0] + action.dx, observation.position[1] + action.dy)
            else:
                position = observation.position
            if self.recall_mode == "fema_knn":
                vetoer = FemaVeto(records, k=self.k, veto_rule=self.veto_rule)
                damage_votes, safe_votes, neighbours = vetoer.vote(
                    query.sector_delta, position, query.distance_band
                )
            else:  # v41_key: exact EpisodeKey match replaces the raw-coordinate k-NN
                safe_query = replace(query, outcome=OutcomeType.NO_EFFECT)
                damage_neighbours = [record for record in records if record.key == query]
                safe_neighbours = [record for record in records if record.key == safe_query]
                damage_votes = len(damage_neighbours)
                safe_votes = len(safe_neighbours)
                neighbours = tuple(damage_neighbours) + tuple(safe_neighbours)
            vetoed = bool(neighbours) and apply_veto_rule(damage_votes, safe_votes, rule=self.veto_rule)
            if self.min_damage_support > 0:
                vetoed = vetoed and damage_votes >= self.min_damage_support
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


class FemaKnnDecisionBridge:
    """``EpisodicMemory`` facade putting FEMA k-NN recall under the frozen v4.1
    decision path (F_DECISION arm).

    The frozen ``EpisodicActionMemory.filter_actions`` (imported, unmodified)
    owns the whole decision: per-action veto
    ``damage_support >= min_damage_support and damage_support > safe_support``
    under ``counterevidence=True`` and the ``filtered or allowed`` fallback.
    The bridge supplies its recall: the FEMA k-NN vote at the query's landing
    position -- which an ``EpisodeKey`` does not carry, so the paired
    ``make_query`` factory stashes it at action time -- split by the queried
    outcome so the frozen decision sees exactly the FEMA vote counts.
    """

    def __init__(self, memory: EpisodicMemory, resolver: SourceResolver, body_key, *, k: int, query_factory):
        self.config = memory.config
        self._memory = memory
        self._resolver = resolver
        self._body_key = body_key
        self._k = k
        self._query_factory = query_factory
        self._stashed: tuple[tuple[float, float], list] | None = None

    def make_query(self, previous, action, hazard, body, config):
        query = self._query_factory(previous, action, hazard, body, config)
        if action.kind is ActionType.MOVE:
            position = (previous.position[0] + action.dx, previous.position[1] + action.dy)
        else:
            position = (previous.position[0], previous.position[1])
        # The record set is stable within one filter_actions call; rebuild it
        # here (once per action) exactly where the frozen path rebuilds it.
        records = fema_records_from_memory(self._memory, self._resolver, body_key=self._body_key)
        self._stashed = (position, records)
        return query

    def recall(self, query, *, world_seed, scope, current_step_in_life, used_for_action=False,
               include_dormant=False):
        if self._stashed is None:
            raise AssertionError("FemaKnnDecisionBridge.recall before the paired make_query")
        position, records = self._stashed
        _, _, neighbours = FemaVeto(records, k=self._k, veto_rule="damage_ge_safe").vote(
            query.sector_delta, position, query.distance_band
        )
        return [
            self._memory._atoms[record.atom_id]
            for record in neighbours
            if record.atom_id is not None and record.outcome is query.outcome
        ]


def run_life_ablated(
    checkpoint: Path,
    arm: str,
    training_seed: int,
    target_seed: int,
    horizon: int,
    out: Path,
    ablated: str | None,
    fema: dict | None = None,
) -> dict:
    """Mirror of the frozen ``run_life_v4`` with exactly one component disabled.

    Diff against ``episodic_cross_world_v4_probe.run_life_v4``: the shadow
    observer's ``transition_projector`` and the A1 adapter's ``query_factory``
    / ``life_step_offset`` come from ``ablation_kit`` instead of being
    hardcoded. Every other line (journal identity, MEMORY_CONFIG, body key,
    LIFE scope, counterevidence=True, min_damage_support=2, p_hazard worlds,
    horizon, logging, replay, record fields) is the frozen code path.

    With ``fema`` (``{"k": int, "veto_rule": str, ...factor fields...}``) the
    single-component ablation kit is not consulted: both arms keep the frozen
    v4 projection and query objects and only A1's vetoer is swapped for
    ``FemaActionAdapter`` (the external-review k-NN baseline). A0 stays the
    memory-less control. ``fema["ablate_action_key"]`` additionally reverts the
    stationary sector on both the projection and the query side
    (``fema_projection_kit``), the docs/50 §A alignment configuration. The
    factor add-backs route through ``FemaActionAdapterFactors`` (F_CE / F_MDS /
    F_CLOCK / F_RECALL) or the frozen ``EpisodicActionMemory`` over
    ``FemaKnnDecisionBridge`` (F_DECISION); with no factor on, the original
    ``FemaActionAdapter`` branch is taken unchanged.
    """
    if fema is None:
        projector, query_factory, offset_mode = ablation_kit(ablated)
    else:
        projector, query_factory, offset_mode = fema_projection_kit(fema)
    agent = load_probe_agent(checkpoint)
    life_id = f"life-{training_seed}-{target_seed}"
    journal = EpisodicJournal(
        out / arm / f"{life_id}.memory.jsonl",
        arm_id=arm,
        life_id=life_id,
        projector_version=PROJECTOR_VERSION_V4,
    )
    paths = {
        "training": out / arm / f"training-{training_seed}.jsonl",
        "target": out / arm / f"target-{target_seed}.jsonl",
    }
    for path in paths.values():
        path.parent.mkdir(parents=True, exist_ok=True)
    source_ids = {segment: f"{arm}-{segment}" for segment in paths}
    resolver = SourceResolver({source_ids[segment]: path for segment, path in paths.items()})
    memory = EpisodicMemory(arm_id=arm, life_id=life_id, config=MEMORY_CONFIG, resolver=resolver, journal=journal)
    observer = EpisodicShadowObserver(
        memory=memory,
        journal=journal,
        source_log_id=source_ids["training"],
        body_key_for=body_key_for,
        scope=Scope.LIFE,
        transition_projector=projector,
        projector_version=PROJECTOR_VERSION_V4,
    )
    training_log = JsonlEventLog(paths["training"], agent_id=f"transfer-v4-{arm}-training-{training_seed}")
    training = run_episode(
        ViabilityEnv(perturbed_world("p_hazard", training_seed)),
        agent,
        horizon,
        log=training_log,
        perturbation="p_hazard",
        transition_observer=observer,
    )
    training_records = training_log.read()
    training_replay = replay(paths["training"])

    adapter = None
    if arm == "A1":
        if fema is None:
            adapter = EpisodicActionMemory(
                memory,
                world_seed=target_seed,
                body_key=body_key_for(agent),
                scope=Scope.LIFE,
                counterevidence=True,
                min_damage_support=2,
                life_step_offset=0 if offset_mode == "zero" else training.steps,
                query_factory=query_factory,
            )
        elif fema.get("decision_mode") == "v41_allowed_set":
            # F_DECISION: the frozen v4.1 decision owns the veto; the bridge
            # supplies the FEMA k-NN recall (query position stashed per action).
            bridge = FemaKnnDecisionBridge(
                memory,
                resolver,
                body_key_for(agent),
                k=fema["k"],
                query_factory=query_factory,
            )
            adapter = EpisodicActionMemory(
                bridge,
                world_seed=target_seed,
                body_key=body_key_for(agent),
                scope=Scope.LIFE,
                counterevidence=True,
                min_damage_support=2,
                life_step_offset=0,
                query_factory=bridge.make_query,
            )
        elif _fema_factors_active(fema):
            # F_CE / F_MDS / F_CLOCK / F_RECALL (composable; the registered
            # experiment opens exactly one per arm).
            adapter = FemaActionAdapterFactors(
                memory,
                world_seed=target_seed,
                body_key=body_key_for(agent),
                resolver=resolver,
                scope=Scope.LIFE,
                k=fema["k"],
                veto_rule=fema["veto_rule"],
                query_factory=query_factory,
                counterevidence=bool(fema.get("counterevidence")),
                min_damage_support=int(fema.get("min_damage_support", 0)),
                life_clock=bool(fema.get("life_clock")),
                life_step_offset=training.steps if fema.get("life_clock") else 0,
                recall_mode=fema.get("recall_mode", "fema_knn"),
            )
        else:
            adapter = FemaActionAdapter(
                memory,
                world_seed=target_seed,
                body_key=body_key_for(agent),
                resolver=resolver,
                scope=Scope.LIFE,
                k=fema["k"],
                veto_rule=fema["veto_rule"],
                query_factory=query_factory,
            )
        agent.episodic_action_memory = adapter
    observer.source_log_id = source_ids["target"]
    target_log = JsonlEventLog(paths["target"], agent_id=f"transfer-v4-{arm}-target-{target_seed}")
    target = run_episode(
        ViabilityEnv(perturbed_world("p_hazard", target_seed)),
        agent,
        horizon,
        log=target_log,
        perturbation="p_hazard",
        transition_observer=observer,
    )
    target_records = target_log.read()
    target_replay = replay(paths["target"])
    vetoes = 0 if adapter is None else sum(event.vetoed for event in adapter.decision_events)
    transfer_vetoes = 0
    if adapter is not None:
        transfer_vetoes = sum(
            event.vetoed and any(memory._atoms[ref].source.segment_index == 0 for ref in event.memory_read_references)
            for event in adapter.decision_events
        )
    record = {
        "arm": arm,
        "seed": target_seed,
        "training_world_seed": training_seed,
        "projector_version": PROJECTOR_VERSION_V4,
        "life_step_offset": 0 if adapter is None else adapter.life_step_offset,
        "steps": target.steps,
        "resources_consumed": target.resources_consumed,
        "damage_events": damage_event_count(target_records),
        "damage_events_per_hundred": damage_events_per_hundred(target_records),
        "decision_events": 0 if adapter is None else len(adapter.decision_events),
        "vetoes": vetoes,
        "transfer_vetoes": transfer_vetoes,
        "target_only_vetoes": vetoes - transfer_vetoes,
        "recall_scope": "life" if adapter is not None else "none",
        "counterevidence": False if adapter is None else adapter.counterevidence,
        "min_damage_support": 0 if adapter is None else adapter.min_damage_support,
        "training_steps": training.steps,
        "training_resources_consumed": training.resources_consumed,
        "training_damage_events": damage_event_count(training_records),
        "training_action_sequence": _actions(training_records),
        "training_vetoes": 0,
        "episode_chain_verified": target_log.verify() and training_log.verify(),
        "memory_chain_verified": journal.verify(),
        "replayed": target_replay["replayed"] and training_replay["replayed"],
        "training_replayed": training_replay["replayed"],
        "target_replayed": target_replay["replayed"],
    }
    if fema is not None and arm == "A1":
        record["fema_baseline"] = True
        record["fema_k"] = fema["k"]
        record["fema_veto_rule"] = fema["veto_rule"]
        record["fema_counterevidence"] = bool(fema.get("counterevidence"))
        record["fema_min_damage_support"] = int(fema.get("min_damage_support", 0))
        record["fema_life_clock"] = bool(fema.get("life_clock"))
        record["fema_recall_mode"] = fema.get("recall_mode", "fema_knn")
        record["fema_decision_mode"] = fema.get("decision_mode", "fema_vote")
        if fema.get("ablate_action_key"):
            record["fema_ablate_action_key"] = True
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", default=str(PROJECT_ROOT / "results" / "phase2_checkpoint_v1" / "phase2_start.json"))
    parser.add_argument("--ablate", choices=ABLATIONS, default=None,
                        help="single component to disable; required unless --fema-baseline is set")
    parser.add_argument("--fema-baseline", action="store_true",
                        help="external-review baseline: swap A1's vetoer for the raw k-NN FemaVeto "
                             "(mutually exclusive with --ablate)")
    parser.add_argument("--fema-k", type=int, default=3,
                        help="neighbour count for --fema-baseline (default 3)")
    parser.add_argument("--fema-veto-rule", choices=FEMA_VETO_RULES, default="damage_ge_safe",
                        help="voting rule for --fema-baseline (default damage_ge_safe)")
    parser.add_argument("--fema-ablate-action-key", action="store_true",
                        help="with --fema-baseline: disable the fema arm's action-aware stationary key "
                             "(action_aware_stationary_key=False, docs/50 §A alignment confirmation); "
                             "mutually exclusive with --ablate")
    parser.add_argument("--fema-ce", action="store_true",
                        help="F_CE factor add-back: counterevidence=True -- the veto needs damage votes "
                             "strictly greater than safe votes (the registered damage_gt_safe rule; "
                             "reuses the existing --fema-veto-rule path); requires --fema-baseline")
    parser.add_argument("--fema-mds", type=int, default=0,
                        help="F_MDS factor add-back: min_damage_support=N -- no veto below N damage votes "
                             "(0 = off, the fema base); requires --fema-baseline")
    parser.add_argument("--fema-clock", action="store_true",
                        help="F_CLOCK factor add-back: continuous life clock -- life_step_offset = "
                             "training.steps and the frozen EpisodicMemory.recall visibility rule "
                             "applied to the fema record set; requires --fema-baseline")
    parser.add_argument("--fema-recall-v41", action="store_true",
                        help="F_RECALL factor add-back: v4.1 relative-geometry recall -- exact EpisodeKey "
                             "matching replaces the raw-coordinate k-NN (veto rule stays damage_ge_safe); "
                             "requires --fema-baseline")
    parser.add_argument("--fema-decision-v41", action="store_true",
                        help="F_DECISION factor add-back: the frozen v4.1 decision (EpisodicActionMemory, "
                             "counterevidence=True, min_damage_support=2) replaces the FEMA vote with "
                             "recall still the FEMA k-NN; mutually exclusive with --ablate and the other "
                             "fema factor switches; requires --fema-baseline")
    parser.add_argument("--training-seed-start", type=int, required=True)
    parser.add_argument("--target-seed-start", type=int, required=True)
    parser.add_argument("--n", type=int, default=20)
    parser.add_argument("--horizon", type=int, default=300)
    parser.add_argument("--mode", choices=("pilot", "formal"), default="pilot")
    parser.add_argument("--ablation-mode", choices=("pilot", "formal"), default=None,
                        help="alias of --mode; both must agree when both are given")
    parser.add_argument("--minimum-effect", type=float, default=0.05)
    parser.add_argument("--survival-margin", type=float, default=5.0)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    if args.fema_baseline and args.ablate is not None:
        raise SystemExit("--fema-baseline is mutually exclusive with --ablate")
    if args.fema_ablate_action_key and args.ablate is not None:
        raise SystemExit("--fema-ablate-action-key is mutually exclusive with --ablate")
    if not args.fema_baseline and args.ablate is None:
        raise SystemExit("--ablate is required unless --fema-baseline is set")
    if args.fema_ablate_action_key and not args.fema_baseline:
        raise SystemExit("--fema-ablate-action-key requires --fema-baseline")
    if args.fema_baseline and args.fema_k < 1:
        raise SystemExit("--fema-k must be positive")
    if args.fema_mds < 0:
        raise SystemExit("--fema-mds must be non-negative")
    for flag in ("fema_ce", "fema_clock", "fema_recall_v41", "fema_decision_v41"):
        if getattr(args, flag) and not args.fema_baseline:
            raise SystemExit(f"--{flag.replace('_', '-')} requires --fema-baseline")
    if args.fema_mds > 0 and not args.fema_baseline:
        raise SystemExit("--fema-mds requires --fema-baseline")
    if args.fema_decision_v41 and (args.fema_ce or args.fema_mds > 0 or args.fema_clock or args.fema_recall_v41):
        raise SystemExit("--fema-decision-v41 is mutually exclusive with the other fema factor switches")
    if args.ablation_mode is not None and args.ablation_mode != args.mode:
        raise SystemExit("--mode and --ablation-mode disagree")
    mode = args.mode
    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit("refusing non-empty directory")
    if args.n < 2 or args.horizon < 1:
        raise SystemExit("n >= 2 and horizon >= 1 are required")
    checkpoint = Path(args.checkpoint)
    checkpoint_sha = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    out.mkdir(parents=True, exist_ok=True)
    fema = {"k": args.fema_k, "veto_rule": args.fema_veto_rule} if args.fema_baseline else None
    if fema is not None:
        fema["counterevidence"] = args.fema_ce
        fema["min_damage_support"] = args.fema_mds
        fema["life_clock"] = args.fema_clock
        fema["recall_mode"] = "v41_key" if args.fema_recall_v41 else "fema_knn"
        fema["decision_mode"] = "v41_allowed_set" if args.fema_decision_v41 else "fema_vote"
        if args.fema_ce:
            # F_CE on the fema base is exactly the registered damage_gt_safe
            # voting rule (docs/49 semantics + strict greater): reuse the
            # existing --fema-veto-rule path.
            fema["veto_rule"] = "damage_gt_safe"
        if args.fema_ablate_action_key:
            fema["ablate_action_key"] = True
    pairs = []
    for offset in range(args.n):
        training_seed = args.training_seed_start + offset
        target_seed = args.target_seed_start + offset
        pair = {
            arm: run_life_ablated(checkpoint, arm, training_seed, target_seed, args.horizon, out, args.ablate, fema=fema)
            for arm in ("A0", "A1")
        }
        assert pair["A0"]["training_action_sequence"] == pair["A1"]["training_action_sequence"]
        pairs.append(pair)
        print(
            f"life {training_seed}->{target_seed}: damage {pair['A0']['damage_events']}/{pair['A1']['damage_events']}; "
            f"vetoes {pair['A1']['vetoes']}; transfer {pair['A1']['transfer_vetoes']}",
            flush=True,
        )
    summary = summarise(pairs, mode, args.minimum_effect, args.survival_margin)
    summary["training_lives_with_damage"] = sum(pair["A0"]["training_damage_events"] > 0 for pair in pairs)
    summary["A0_total_damage_events"] = sum(pair["A0"]["damage_events"] for pair in pairs)
    summary["A1_total_damage_events"] = sum(pair["A1"]["damage_events"] for pair in pairs)
    summary["A1_total_transfer_vetoes"] = sum(pair["A1"]["transfer_vetoes"] for pair in pairs)
    summary["A1_total_target_only_vetoes"] = sum(pair["A1"]["target_only_vetoes"] for pair in pairs)
    summary["engagement_passed"] = transfer_engagement_gate_v4(summary)
    payload = {
        "protocol": {
            "mode": mode,
            "condition": "cross_world_p_hazard_without_geometric_veto_v4",
            "projector_version": PROJECTOR_VERSION_V4,
            "ablated_component": args.ablate,
            "continuous_life_clock": args.ablate != "clock",
            "action_aware_stationary_key": args.ablate != "action_key" and not args.fema_ablate_action_key,
            "body_contact_distance_band": args.ablate != "distance_band",
            "fema_baseline": args.fema_baseline,
            **(
                {
                    "fema_k": fema["k"],
                    "fema_veto_rule": fema["veto_rule"],
                    "fema_counterevidence": fema["counterevidence"],
                    "fema_min_damage_support": fema["min_damage_support"],
                    "fema_life_clock": fema["life_clock"],
                    "fema_recall_mode": fema["recall_mode"],
                    "fema_decision_mode": fema["decision_mode"],
                    **({"fema_ablate_action_key": True} if args.fema_ablate_action_key else {}),
                }
                if args.fema_baseline
                else {}
            ),
            "geometric_hazard_veto": False,
            "training_seed_start": args.training_seed_start,
            "target_seed_start": args.target_seed_start,
            "pairs": args.n,
            "horizon": args.horizon,
            "checkpoint": str(checkpoint),
            "checkpoint_sha256": checkpoint_sha,
            "online_learning": False,
        },
        "summary": summary,
        "pairs": pairs,
    }
    (out / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
