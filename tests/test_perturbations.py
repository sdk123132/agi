"""Contract tests for the registered perturbation families (docs/09).

Five things are pinned here, in the order docs/09 registers them:

1. every family is a deterministic pure function of a clean config and never
   mutates its input;
2. each family actually changes the quantity it claims to change;
3. no family touches a field it did not declare — in particular none of the
   frozen world constants drifts;
4. the registered test seed bands are pairwise disjoint and disjoint from every
   training, calibration and held-out band already in the project;
5. the suite's headline metrics agree with its own event logs, and those logs
   replay from ``(world_seed, perturbation)`` alone.
"""

from __future__ import annotations

import json
import math
from dataclasses import fields, replace
from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from viability_agi.agents import build_controller  # noqa: E402
from viability_agi.candidate import BELIEF_WINDOW, build_candidate  # noqa: E402
from viability_agi.environment import EnvironmentConfig, Observation, ViabilityEnv  # noqa: E402
from viability_agi.episode import START_CLEAR_RADIUS, make_world, run_episode  # noqa: E402
from viability_agi.event_log import JsonlEventLog  # noqa: E402
from viability_agi.perturbations import (  # noqa: E402
    FROZEN_FIELDS,
    SCARCE_RESOURCE_COUNT,
    SCARCE_RESOURCE_ENERGY,
    SEED_BANDS,
    get_family,
    list_families,
    perturb,
    perturbed_world,
    recovery_metrics,
    seed_band,
)
from viability_agi.replay import replay  # noqa: E402
from run_perturbation_suite import build_agent, run_one as suite_run_one  # noqa: E402

PERTURBED = [name for name in list_families(include_clean=False)]


# -- 1. deterministic pure functions ---------------------------------------
@pytest.mark.parametrize("family", list_families())
def test_every_family_is_a_deterministic_pure_function(family):
    """Same input, same output; and the input config is not mutated."""
    for seed in (0, 3, 517):
        base = make_world(seed)
        fingerprint = repr(base)

        first = perturb(family, base)
        second = perturb(family, base)

        assert first == second
        assert isinstance(first, EnvironmentConfig)
        assert repr(base) == fingerprint, "a perturbation mutated the config it was given"


@pytest.mark.parametrize("family", PERTURBED)
def test_a_perturbation_depends_on_nothing_but_family_and_seed(family):
    for seed in seed_band(family)[:3]:
        assert perturbed_world(family, seed) == perturbed_world(family, seed)


def test_clean_is_the_registered_world_unchanged():
    """The 'clean' anchor must be a no-op, otherwise the baseline moved."""
    for seed in (0, 42):
        base = make_world(seed)

        assert perturb("clean", base) == base
        assert get_family("clean").touched_fields == ()


# -- 2. each family changes its declared quantity ---------------------------
def test_p_resource_layout_clusters_the_resources_without_changing_the_supply():
    base = make_world(521)
    world = perturbed_world("p_resource_layout", 521)

    assert [r.entity_id for r in world.resources] == [r.entity_id for r in base.resources]
    assert [r.energy for r in world.resources] == [r.energy for r in base.resources]
    assert {(r.x, r.y) for r in world.resources} != {(r.x, r.y) for r in base.resources}

    def nearest_neighbour_spread(config):
        points = [(r.x, r.y) for r in config.resources]
        return sum(
            min(math.dist(point, other) for other in points if other != point)
            for point in points
        ) / len(points)

    assert nearest_neighbour_spread(world) < nearest_neighbour_spread(base)
    for resource in world.resources:
        assert 1.0 <= resource.x <= 19.0
        assert 1.0 <= resource.y <= 19.0


def test_p_dynamics_halves_the_stride_and_leaves_the_price_alone():
    base = make_world(601)
    world = perturbed_world("p_dynamics", 601)

    assert base.max_move_distance == 1.0
    assert world.max_move_distance == 0.5
    assert world.move_energy_cost == base.move_energy_cost
    assert world.passive_energy_cost == base.passive_energy_cost
    # One unit of distance now costs twice as many steps at the same price.
    assert world.move_energy_cost + world.passive_energy_cost == pytest.approx(2.5)


def test_p_vision_worsens_noise_and_shrinks_the_sensor():
    base = make_world(701)
    world = perturbed_world("p_vision", 701)

    assert world.sensor_noise_std == pytest.approx(0.6)
    assert world.sensor_noise_std > base.sensor_noise_std
    assert world.sensor_radius == pytest.approx(2.5)
    assert world.sensor_radius < base.sensor_radius
    assert world.interaction_radius == base.interaction_radius


def test_p_hazard_relocates_hazards_raises_damage_and_keeps_the_start_clear():
    base = make_world(801)
    world = perturbed_world("p_hazard", 801)

    assert world.hazard_damage == pytest.approx(18.0)
    assert world.hazard_damage > base.hazard_damage
    assert {(h.entity_id, h.x, h.y) for h in world.hazards} != {
        (h.entity_id, h.x, h.y) for h in base.hazards
    }
    # docs/09 §2.4 v1.1: the start-clearance invariant must survive the rotation.
    for seed in seed_band("p_hazard"):
        config = perturbed_world("p_hazard", seed)
        origin = config.initial_position
        nearest = min(math.dist((h.x, h.y), origin) for h in config.hazards)
        assert nearest >= START_CLEAR_RADIUS - 1e-9, f"seed {seed}: hazard {nearest} from start"


def test_p_body_makes_the_body_more_expensive_without_touching_the_tank():
    base = make_world(901)
    world = perturbed_world("p_body", 901)

    assert world.passive_energy_cost == pytest.approx(1.5)
    assert world.move_energy_cost == pytest.approx(2.0)
    assert world.passive_energy_cost > base.passive_energy_cost
    assert world.move_energy_cost > base.move_energy_cost
    assert (world.initial_energy, world.max_energy) == (base.initial_energy, base.max_energy)
    # Derived consequence: the tank pays for 50 passive steps in the clean world
    # and 33 in this one (the step that empties it is still survived, so the
    # measured zero-effort survival is 34 -- see docs/10).
    assert math.floor(base.initial_energy / base.passive_energy_cost) == 50
    assert math.floor(world.initial_energy / world.passive_energy_cost) == 33


def test_p_scarcity_cuts_the_food_supply_and_keeps_every_rule():
    base = make_world(50_001)
    world = perturbed_world("p_scarcity", 50_001)

    assert len(base.resources) == 24
    assert len(world.resources) == SCARCE_RESOURCE_COUNT
    assert {r.energy for r in world.resources} == {SCARCE_RESOURCE_ENERGY}
    assert sum(r.energy for r in world.resources) == pytest.approx(210.0)
    assert sum(r.energy for r in world.resources) < sum(r.energy for r in base.resources)
    assert [(r.x, r.y) for r in world.resources] == [
        (r.x, r.y) for r in base.resources[:SCARCE_RESOURCE_COUNT]
    ]
    assert world.forage_energy_gain == base.forage_energy_gain
    assert world.passive_energy_cost == base.passive_energy_cost


# -- 3. no undeclared field may move ---------------------------------------
@pytest.mark.parametrize("family", list_families())
def test_a_family_touches_only_its_declared_fields(family):
    declared = set(get_family(family).touched_fields)
    for seed in (0, 555, 50_055):
        base = make_world(seed)
        world = perturb(family, base)
        changed = {
            field.name
            for field in fields(base)
            if getattr(base, field.name) != getattr(world, field.name)
        }

        assert changed == declared, f"{family} changed {sorted(changed)}"


@pytest.mark.parametrize("family", PERTURBED)
def test_no_perturbation_moves_a_frozen_world_constant_it_did_not_register(family):
    """docs/04 §2 is registered; no family may be a back door into it."""
    never = {
        "width", "height", "initial_position", "initial_energy", "max_energy",
        "initial_integrity", "max_integrity", "rest_energy_gain",
        "forage_energy_gain", "interaction_radius",
    }
    assert never <= set(FROZEN_FIELDS)
    assert not (set(get_family(family).touched_fields) & never)
    base = make_world(777)
    world = perturb(family, base)
    for name in never:
        assert getattr(world, name) == getattr(base, name), f"{family} moved {name}"


def test_a_perturbed_world_still_satisfies_the_config_invariants():
    for family in list_families():
        for seed in seed_band(family)[:2]:
            world = perturbed_world(family, seed)
            assert 0 <= world.initial_energy <= world.max_energy
            assert 0 <= world.initial_integrity <= world.max_integrity
            assert world.sensor_radius >= 0 and world.interaction_radius >= 0
            assert world.sensor_noise_std >= 0 and world.max_move_distance >= 0
            for value in (
                world.passive_energy_cost, world.move_energy_cost,
                world.rest_energy_gain, world.forage_energy_gain, world.hazard_damage,
            ):
                assert value >= 0


def test_the_frozen_world_rejects_an_out_of_range_override():
    """The invariants the families rely on are enforced by the constructor."""
    base = make_world(0)

    with pytest.raises(ValueError):
        replace(base, initial_energy=base.max_energy + 1.0)
    with pytest.raises(ValueError):
        replace(base, sensor_noise_std=-1.0)


# -- 4. registered seed bands ---------------------------------------------
FORBIDDEN_BANDS = {
    "candidate holdout": range(80, 120),
    "baseline B training": range(1000, 9000),
    "baseline B validation": range(20_000, 20_010),
    "baseline C training": range(100_000, 108_000),
    "baseline C validation": range(200_000, 200_010),
    "candidate training": range(1_000_000, 1_010_000),
    "candidate calibration": range(2_000_000, 2_000_030),
}


def test_registered_seed_bands_are_pairwise_disjoint():
    names = list(SEED_BANDS)
    for index, left in enumerate(names):
        for right in names[index + 1:]:
            assert not (set(SEED_BANDS[left]) & set(SEED_BANDS[right])), (
                f"{left} and {right} share seeds"
            )


@pytest.mark.parametrize("name", list(SEED_BANDS))
def test_no_test_seed_band_touches_a_training_or_heldout_band(name):
    band = set(SEED_BANDS[name])
    for label, forbidden in FORBIDDEN_BANDS.items():
        assert not (band & set(forbidden)), f"{name} overlaps {label}"


@pytest.mark.parametrize("name", PERTURBED)
def test_the_clean_evaluation_set_is_reserved_for_the_clean_condition(name):
    """Only 'clean' may use the registered 0-79 evaluation seeds."""
    assert not (set(SEED_BANDS[name]) & set(range(0, 80)))


def test_each_condition_has_its_own_band_of_eighty_worlds():
    for family in PERTURBED:
        band = seed_band(family)
        assert len(band) == 80
        assert band == SEED_BANDS[family]


def test_an_unknown_family_is_rejected_loudly():
    with pytest.raises(ValueError):
        get_family("p_teleport")
    with pytest.raises(ValueError):
        seed_band("p_teleport")
    with pytest.raises(ValueError):
        perturb("p_teleport", make_world(0))


def test_the_registry_is_the_six_documented_families_plus_the_anchor():
    assert list_families() == (
        "clean",
        "p_resource_layout",
        "p_dynamics",
        "p_vision",
        "p_hazard",
        "p_body",
        "p_scarcity",
    )


# -- 5. metrics agree with the logs, and the logs replay -------------------
def _logged_episode(tmp_path, family: str, seed: int, horizon: int):
    config = perturbed_world(family, seed)
    path = tmp_path / f"{family}-seed{seed}.jsonl"
    log = JsonlEventLog(path)
    result = run_episode(
        ViabilityEnv(config),
        build_controller("reflex", config, seed=0),
        horizon=horizon,
        log=log,
        perturbation=family,
    )
    return path, log, result


def test_recovery_metrics_are_recomputed_from_the_log(tmp_path):
    _, log, result = _logged_episode(tmp_path, "clean", 7, horizon=300)
    records = log.read()

    metrics = recovery_metrics(records, 300)

    forages = [
        record["step"]
        for record in records
        if record["event_type"] == "step"
        and float(record["payload"]["info"]["energy_gained"]) > 0.0
    ]
    assert metrics["first_forage_step"] == (min(forages) if forages else 301)
    assert metrics["forages_first_50"] == sum(1 for step in forages if step <= 50)
    energy_50 = [
        record["payload"]["observation"]["energy"]
        for record in records
        if record["event_type"] == "step" and record["step"] == 50
    ]
    assert metrics["energy_at_step_50"] == (energy_50[0] if energy_50 else 0.0)
    assert result.steps > 0


def test_recovery_metrics_truncate_a_body_that_never_eats():
    """A body that never eats is scored at horizon + 1, not at 0."""
    records = [
        {"event_type": "reset", "step": 0, "payload": {}},
        {
            "event_type": "step",
            "step": 1,
            "payload": {"info": {"energy_gained": 0.0}, "observation": {"energy": 49.0}},
        },
    ]

    metrics = recovery_metrics(records, 300)

    assert metrics["first_forage_step"] == 301
    assert metrics["forages_first_50"] == 0
    assert metrics["energy_at_step_50"] == 0.0


@pytest.mark.parametrize("family", PERTURBED)
def test_a_perturbed_episode_log_replays_from_seed_and_family(tmp_path, family):
    """docs/09 §7 E4: the log alone rebuilds the perturbed world."""
    path, _, result = _logged_episode(tmp_path, family, seed_band(family)[4], horizon=120)

    report = replay(path)

    assert report["chain_verified"]
    assert report["replayed"], report["mismatches"]
    assert report["perturbation"] == family
    assert report["steps"] == result.steps


def test_a_clean_log_records_no_perturbation_and_still_replays(tmp_path):
    config = make_world(11)
    path = tmp_path / "plain.jsonl"
    log = JsonlEventLog(path)
    run_episode(ViabilityEnv(config), build_controller("reflex", config, seed=0), 40, log)

    report = replay(path)

    assert report["replayed"], report["mismatches"]
    assert report["perturbation"] is None


def test_replay_notices_a_log_that_claims_the_wrong_family(tmp_path):
    """Declaring a different family must break re-simulation, not pass silently."""
    path, _, _ = _logged_episode(tmp_path, "p_body", 903, horizon=60)
    records = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
    assert records[0]["payload"]["perturbation"] == "p_body"
    records[0]["payload"]["perturbation"] = "p_scarcity"
    path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False, sort_keys=True) for record in records)
        + "\n",
        encoding="utf-8",
    )

    report = replay(path)

    assert not report["replayed"]


# -- 6. the three phase-0 guarantees also hold under perturbation ----------
def _drive(agent, config, horizon, learn: bool = True):
    env = ViabilityEnv(config)
    observation = env.reset()
    agent.reset()
    trace = []
    for _ in range(horizon):
        if not observation.alive:
            break
        action = agent.act(observation)
        result = env.step(action)
        trace.append((observation, action, result))
        if learn:
            agent.learn(observation, action, 0.0, result.observation, result.done)
        observation = result.observation
    return trace


def _rebuild(observation) -> Observation:
    """The same field values in a brand-new object (nothing else is carried)."""
    return Observation(
        position=observation.position,
        energy=observation.energy,
        integrity=observation.integrity,
        step=observation.step,
        alive=observation.alive,
        visible_resources=observation.visible_resources,
        visible_hazards=observation.visible_hazards,
    )


@pytest.mark.parametrize("family", PERTURBED)
def test_a_frozen_candidate_does_not_learn_in_a_perturbed_world(family):
    """'Evaluation-time learning is off' has to hold in every family, not just clean."""
    band = seed_band(family)
    config = perturbed_world(family, band[2])
    agent = build_candidate(config)
    agent.model.refit_interval = 25
    _drive(agent, config, 90)  # deliberate pre-freeze learning
    agent.freeze()
    model = agent.model
    state = (
        model.version, model.accepted, model.rolled_back,
        model._fit_seen, model._validation_seen,
    )
    sums = None if model.current is None else dict(model.current.sums)

    for offset in (3, 4):
        _drive(agent, perturbed_world(family, band[offset]), 120)

    assert (
        model.version, model.accepted, model.rolled_back,
        model._fit_seen, model._validation_seen,
    ) == state
    if sums is not None:
        assert model.current.sums == sums
    # Memory is policy state, not learning: it must still be written.
    assert any(step >= 0 for step in agent.memory.visited_step)


def test_the_candidate_only_reads_observations_in_a_noisy_world():
    """Rebuilt ``Observation`` objects drive the same decisions under p_vision."""
    config = perturbed_world("p_vision", seed_band("p_vision")[1])
    agent = build_candidate(config)
    trace = _drive(agent, config, 60)
    twin = build_candidate(config)

    assert trace
    for observation, action, result in trace:
        assert twin.act(_rebuild(observation)) == action
        twin.learn(
            _rebuild(observation), action, 0.0, _rebuild(result.observation), result.done
        )


def test_the_memory_averages_noisy_sightings_instead_of_believing_one():
    """v2 replaces "remember the raw sighting" with "average the sightings".

    docs/10 §4.2 measured why this held the candidate against the wall under
    ``p_vision``: with noise 0.6 and interaction radius 1.0 a single sighting puts
    the remembered meal about 0.85 units from where it really is, so the map
    pointed at places where there was nothing to eat. The belief must now be the
    mean of every sighting of that entity — exactly, because the memory is
    supposed to be a pure function of the observation sequence — and it must no
    longer be the last raw sighting, which is what v1 stored.
    """
    config = perturbed_world("p_vision", seed_band("p_vision")[0])
    agent = build_candidate(config)
    trace = _drive(agent, config, 40)

    shown: dict[str, list[tuple[float, float]]] = {}
    for observation, _, _ in trace:
        for entity in tuple(observation.visible_resources) + tuple(observation.visible_hazards):
            shown.setdefault(entity.entity_id, []).append((entity.x, entity.y))

    assert shown, "the candidate never sensed a resource"
    assert agent.memory.sightings, "the candidate tracked no entity"
    for entity_id, window in agent.memory.sightings.items():
        assert entity_id in shown, f"tracked {entity_id}, which was never in view"
        assert [round(item[1], 12) for item in window] == [
            round(item[0], 12) for item in shown[entity_id][-BELIEF_WINDOW:]
        ]

    repeated = [key for key, value in shown.items() if len(value) >= 2]
    assert repeated, "nothing was seen twice, so averaging was never exercised"
    entity_id = repeated[0]
    # Query at the step of the last sighting, not at a count of sightings:
    # stamping the query earlier than the evidence would ask the memory to use
    # observations from the future, which it now refuses.
    step = agent.memory.sightings[entity_id][-1][0]
    x, y, count = agent.memory.belief(entity_id, *shown[entity_id][-1], step)
    assert count >= 2
    assert (x, y) != shown[entity_id][-1], "the belief is the last noisy sighting again"


def test_the_suite_metric_agrees_with_the_rollout_and_the_log(tmp_path):
    """Requirement (5): suite numbers == rollout numbers == numbers in the log."""
    path = tmp_path / "cell" / "reflex-seed50000.jsonl"

    agent = build_agent("reflex", "p_scarcity", 50_000, {})
    record = suite_run_one(agent, "p_scarcity", 50_000, 300, path)

    config = perturbed_world("p_scarcity", 50_000)
    reference = run_episode(
        ViabilityEnv(config), build_controller("reflex", config, seed=0), 300
    )
    assert record["steps"] == reference.steps
    assert record["survived"] == reference.survived
    assert record["energy_gained"] == pytest.approx(reference.energy_gained)
    assert record["damage_taken"] == pytest.approx(reference.damage_taken)

    records = JsonlEventLog(path).read()
    assert record["distinct_resources"] == len({
        item["payload"]["info"]["consumed_resource_id"]
        for item in records
        if item["event_type"] == "step"
        and item["payload"]["info"]["consumed_resource_id"] is not None
    })
    metrics = recovery_metrics(records, 300)
    assert record["first_forage_step"] == metrics["first_forage_step"]
    assert record["forages_first_50"] == metrics["forages_first_50"]
    assert record["energy_at_step_50"] == metrics["energy_at_step_50"]
    assert record["log_verified"] is True
