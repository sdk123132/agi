from dataclasses import replace
import hashlib
import inspect
import json
import math

import pytest

from viability_agi.candidate import (
    BELIEF_MAX_AGE,
    BELIEF_WINDOW,
    DAMAGE_THRESHOLD,
    TRUSTED_SIGHTINGS,
    GRID_COLUMNS,
    GRID_ROWS,
    OnlineViabilityModel,
    SpatialMemory,
    ViabilityCandidate,
    _FittedModel,
    build_candidate,
    train_candidate,
)
from viability_agi.environment import (
    Action,
    ActionType,
    Observation,
    ObservedEntity,
    ViabilityEnv,
)
from viability_agi.episode import make_world, run_episode
from viability_agi.perturbations import perturbed_world
from viability_agi.event_log import JsonlEventLog


def candidate(**overrides):
    values = dict(seed=0)
    values.update(overrides)
    return build_candidate(make_world(0), **values)


def train(budget=1200, horizon=60, **overrides):
    settings = dict(seed=0)
    settings.update(overrides)
    return train_candidate(budget, horizon, **settings)


def drive(agent, seed, horizon, learn=True):
    """Run one episode by hand so per-step bookkeeping stays inspectable."""
    env = ViabilityEnv(make_world(seed))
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


def drive_until_updates(agent, wanted, first_seed=50, horizon=300):
    """Run whole episodes until the model has proposed ``wanted`` updates.

    Short episodes die before the refit interval is reached, so a single episode
    is not enough to exercise the update path.
    """
    seed = first_seed
    while len(agent.model.journal) < wanted and seed < first_seed + 40:
        drive(agent, seed=seed, horizon=horizon)
        seed += 1
    return agent


# -- 1. evaluation-time freeze ------------------------------------------------
def test_a_frozen_candidate_does_not_touch_its_model_during_evaluation():
    agent = candidate()
    agent.model.refit_interval = 60
    drive_until_updates(agent, 2)
    agent.freeze()
    model = agent.model
    version = model.version
    sums = None if model.current is None else dict(model.current.sums)
    counters = (model.accepted, model.rolled_back, model._fit_seen, model._validation_seen)
    assert version >= 1

    drive(agent, seed=31, horizon=120)

    assert model.version == version
    assert (model.accepted, model.rolled_back, model._fit_seen, model._validation_seen) == counters
    if sums is not None:
        assert model.current.sums == sums


def test_a_frozen_candidate_still_uses_and_writes_its_spatial_memory():
    """Memory is policy state, not learning; freeze() must not disable it.

    Regression: the forage bookkeeping used to sit behind the learning guard, so
    a frozen individual kept walking back to cells it had already emptied.
    """
    agent = candidate()
    drive(agent, seed=32, horizon=200)
    agent.freeze()
    trace = drive(agent, seed=33, horizon=200)
    foraged = [step for step in agent.memory.foraged_step if step >= 0]
    energies = [result.info["energy_gained"] for _, _, result in trace]
    assert any(value > 0 for value in energies), "the frozen candidate never ate"
    assert foraged, "a frozen forage must still clear the remembered cell"
    for index, step in enumerate(agent.memory.foraged_step):
        if step >= 0:
            assert not agent.memory.holds_food(index)


def test_spatial_memory_does_not_leak_between_evaluation_episodes():
    """The memory is per-world; the model is not. Only the model may carry over."""
    agent = candidate()
    drive_until_updates(agent, 1)
    version = agent.model.version
    sums = dict(agent.model.current.sums)

    trace = drive(agent, seed=60, horizon=200)
    assert any(step >= 0 for step in agent.memory.visited_step)
    assert any(step >= 0 for step in agent.memory.foraged_step)

    agent.reset()
    assert all(step == -1 for step in agent.memory.visited_step)
    assert all(step == -1 for step in agent.memory.foraged_step)
    assert all(step == -1 for step in agent.memory.food_step)
    assert agent.memory.goal is None
    assert agent.model.version == version
    assert agent.model.current.sums == sums


# -- 2. never reads outside the sensor range ----------------------------------
def test_memory_only_records_entities_that_were_actually_sensed():
    """The map may only contain what was in view, filtered over the sightings.

    v2 keeps a bounded window per entity instead of the latest raw coordinate, so
    "was it ever shown" is checked against that window: every tracked entity must
    have been observed, and the window must be exactly the tail of what was shown.
    """
    config = make_world(34)
    agent = build_candidate(config)
    trace = drive(agent, 34, 200)

    shown: dict[str, list[tuple[float, float]]] = {}
    for observation, _, _ in trace:
        for entity in tuple(observation.visible_resources) + tuple(observation.visible_hazards):
            shown.setdefault(entity.entity_id, []).append((entity.x, entity.y))

    assert shown, "the candidate never sensed anything"
    for entity_id, window in agent.memory.sightings.items():
        assert entity_id in shown, f"memory tracked {entity_id}, which was never in view"
        assert [round(item[1], 12) for item in window] == [
            round(item[0], 12) for item in shown[entity_id][-BELIEF_WINDOW:]
        ]
    for index, place in enumerate(agent.memory.food_position):
        if place is None:
            continue
        assert agent.memory.food_sightings[index] >= 1


def test_the_controller_never_reaches_for_environment_internals():
    """Structural check: only Observation fields may be read.

    The controller is handed an ``Observation`` and nothing else. Any of the
    tokens below would mean it reached into the world configuration instead,
    which is the only way to see past the sensor radius.
    """
    for cls in (ViabilityCandidate, SpatialMemory, OnlineViabilityModel):
        source = inspect.getsource(cls)
        for token in ("config.", "_remaining", "make_world", "EnvironmentConfig"):
            assert token not in source, f"{cls.__name__} reaches for {token}"


def test_the_candidate_answers_to_observation_values_not_to_the_environment():
    """A rebuilt ``Observation`` object drives the same policy decisions.

    The twin is fed hand-built objects carrying only the field values and is
    told about the same transitions, so it stays in step. If the controller ever
    read something the observation does not carry, the sequences would diverge.
    """
    agent = candidate()
    trace = drive(agent, seed=35, horizon=80)

    twin = candidate()
    twin.reset()
    for observation, action, result in trace:
        rebuilt = Observation(
            position=observation.position,
            energy=observation.energy,
            integrity=observation.integrity,
            step=observation.step,
            alive=observation.alive,
            visible_resources=observation.visible_resources,
            visible_hazards=observation.visible_hazards,
        )
        assert twin.act(rebuilt) == action
        twin.learn(
            rebuilt,
            action,
            0.0,
            Observation(
                position=result.observation.position,
                energy=result.observation.energy,
                integrity=result.observation.integrity,
                step=result.observation.step,
                alive=result.observation.alive,
                visible_resources=result.observation.visible_resources,
                visible_hazards=result.observation.visible_hazards,
            ),
            result.done,
        )


# -- 3. rollback with journal evidence ---------------------------------------
def _populated_model() -> OnlineViabilityModel:
    """A model whose fit and validation buffers share state keys."""
    model = OnlineViabilityModel()
    for step in range(400):
        key = (step % 3, step % 7)
        model.record(key, 0, -2.5, 0.0, 60.0, 60.0)
        model.record(key, 1, 5.0, 0.0, 40.0, 60.0)
        model.record(key, 2, -1.0, -12.0 if step % 37 == 0 else 0.0, 55.0, 60.0)
    return model


def test_a_refit_that_does_not_degrade_is_accepted():
    model = _populated_model()

    entry = model.refit(step=400)

    assert entry["event"] == "accepted"
    assert model.version == 1
    assert model.accepted == 1
    assert entry["previous_validation_error"] is None
    assert model.current is not None


def test_a_refit_that_degrades_is_rolled_back_and_journalled(tmp_path):
    model = _populated_model()
    assert model.refit(step=400)["event"] == "accepted"
    version = model.version
    incumbent = model.current

    # Corrupt the fit buffer: the proposed table now calls every action
    # body-destroying and predicts every body at zero energy.
    model._fit_buffer = [
        (key, index, -80.0, -12.0, energy, integrity)
        for key, index, _d_energy, _d_integrity, energy, integrity in model._fit_buffer
    ]
    log = JsonlEventLog(tmp_path / "updates.jsonl")
    entry = model.refit(step=800)
    log.append("model_update", 800, entry)

    assert entry["event"] == "rolled_back"
    assert entry["validation_error"] > entry["previous_validation_error"]
    assert model.version == version
    assert model.rolled_back == 1
    assert model.current is incumbent
    payload = log.read()[-1]["payload"]
    assert payload["event"] == "rolled_back"
    assert payload["version"] == version
    assert log.verify()


def test_every_accepted_and_rolled_back_update_reaches_the_event_log(tmp_path):
    log = JsonlEventLog(tmp_path / "model_updates.jsonl")
    agent = candidate()
    agent.update_log = log
    agent.model.refit_interval = 60

    drive_until_updates(agent, 3)

    records = log.read()
    assert records, "no model update events were journalled"
    assert all(record["event_type"] == "model_update" for record in records)
    assert log.verify()
    assert len(records) == len(agent.model.journal)
    for record, entry in zip(records, agent.model.journal):
        assert record["payload"]["event"] == entry["event"]
        assert record["payload"]["version"] == entry["version"]
    assert agent.model.accepted + agent.model.rolled_back == len(records)


# -- 4. ablation switches ----------------------------------------------------
def test_the_memory_ablation_stops_using_the_map():
    config = make_world(37)
    with_memory = build_candidate(config, use_memory=True)
    without = build_candidate(config, use_memory=False)
    first = drive(with_memory, seed=38, horizon=120)
    second = drive(without, seed=38, horizon=120)

    assert without.memory.goal is None
    assert [action.to_dict() for _, action, _ in first] != [
        action.to_dict() for _, action, _ in second
    ]


def test_the_constraint_ablation_bypasses_the_filter(monkeypatch):
    agent = candidate(use_constraint=False)
    observation = ViabilityEnv(make_world(39)).reset()
    agent.reset()

    def boom(*_args, **_kwargs):
        raise AssertionError("the constraint must not be consulted when it is off")

    monkeypatch.setattr(agent, "_allowed_actions", boom)
    agent.act(observation)


def test_the_online_update_ablation_stops_after_the_first_fit():
    switched_off = candidate(use_online_update=False)
    switched_off.model.refit_interval = 60
    drive_until_updates(switched_off, 3)

    switched_on = candidate(use_online_update=True)
    switched_on.model.refit_interval = 60
    drive_until_updates(switched_on, 3)

    assert switched_off.model.version == 1
    assert len(switched_off.model.journal) == 1
    assert switched_on.model.version > 1
    assert len(switched_on.model.journal) > 1


def test_the_three_switches_change_the_behaviour():
    """Each switch has to change what the body does, not only what it records.

    Checked over several worlds: whether the conserving rule fires inside an
    80-step horizon depends on the world, and v2 made that rule require a
    corroborated meal, so the first steps of an episode no longer trigger it.
    """
    differs = {"no-memory": False, "no-constraint": False}
    for seed in (41, 43, 47, 51):
        config = make_world(seed)
        full = run_episode(ViabilityEnv(config), build_candidate(config), horizon=80)
        reference = (full.steps, full.distance_travelled, full.damage_taken)
        for name, overrides in (
            ("no-memory", {"use_memory": False}),
            ("no-constraint", {"use_constraint": False}),
        ):
            variant = run_episode(
                ViabilityEnv(config), build_candidate(config, **overrides), horizon=80
            )
            if (variant.steps, variant.distance_travelled, variant.damage_taken) != reference:
                differs[name] = True

    assert differs["no-memory"]
    assert differs["no-constraint"]


# -- 5. reproducibility and auditability ------------------------------------
def test_training_is_reproducible_for_a_fixed_seed():
    first, first_report = train(budget=900, horizon=60, seed=4)
    second, second_report = train(budget=900, horizon=60, seed=4)

    assert first_report.to_dict() == second_report.to_dict()
    assert first.model.version == second.model.version
    assert first.model.journal == second.model.journal


def test_the_same_seed_replays_the_same_trajectory():
    config = make_world(42)
    first = run_episode(ViabilityEnv(config), candidate(seed=2), 80)
    second = run_episode(ViabilityEnv(config), candidate(seed=2), 80)

    assert first.to_dict() == second.to_dict()


def test_the_memory_is_rebuildable_from_the_observation_sequence():
    """Auditability: the memory is a pure function of what was observed."""
    agent = candidate()
    trace = drive(agent, seed=43, horizon=200)

    rebuilt = SpatialMemory()
    for observation, action, result in trace:
        rebuilt.observe(observation)
        if action.kind is ActionType.FORAGE and result.info["energy_gained"] > 0:
            rebuilt.note_forage(observation.position, observation.step)

    assert rebuilt.snapshot() == agent.memory.snapshot()


# -- 6. body schema: R1 (v2) -------------------------------------------------
def drive_config(agent, config, horizon):
    """Drive one episode on an explicit world, returning the move magnitudes."""
    env = ViabilityEnv(config)
    observation = env.reset()
    agent.reset()
    magnitudes = []
    while observation.alive and len(magnitudes) < horizon:
        action = agent.act(observation)
        if action.kind is ActionType.MOVE:
            magnitudes.append(round(math.hypot(action.dx, action.dy), 9))
        observation = env.step(action).observation
    return magnitudes


def test_the_body_measures_the_stride_it_actually_gets():
    """v0.1 kept asking for a full step in a world that granted half of one.

    docs/10 §4.1 measured 移动距离/移动次数 = 0.499 under ``p_dynamics`` against
    1.000 in the clean world (docs/14 §12 re-derived it from the registered logs),
    and v0.1 had no way to notice. The repair is proprioception: the displacement
    is read off two consecutive positions, so the body plans in the geometry its
    own body actually delivers.
    """
    clean = make_world(46)
    halved = perturbed_world("p_dynamics", 46)
    agent = build_candidate(clean)  # built for the full-stride body

    magnitudes = drive_config(agent, halved, 120)

    assert len(magnitudes) > 1, "the body never moved"
    # The emitted vectors stay nominal -- the world clips them either way -- and
    # the *measured* stride is what the planning uses afterwards.
    assert set(magnitudes) == {clean.max_move_distance}
    assert agent.stride_ratio == pytest.approx(
        halved.max_move_distance / clean.max_move_distance
    )
    assert agent.step_length == pytest.approx(halved.max_move_distance)


def test_a_body_in_its_own_world_measures_a_full_stride():
    clean = make_world(47)
    agent = build_candidate(clean)

    magnitudes = drive_config(agent, clean, 120)

    assert magnitudes
    assert set(magnitudes) == {clean.max_move_distance}
    assert agent.stride_ratio == 1.0
    assert agent.step_length == clean.max_move_distance


def test_a_wall_clipped_step_does_not_shrink_the_measured_stride():
    """A short step is not evidence of a slow body: walls clip too.

    The estimator keeps the largest ratio it has seen, so one blocked step in an
    otherwise free run must leave the stride alone.
    """
    clean = make_world(55)
    agent = build_candidate(clean)
    agent.reset()
    blank = dict(energy=80.0, integrity=60.0, alive=True,
                 visible_resources=(), visible_hazards=())
    near_wall = Observation(position=(0.6, 10.0), step=1, **blank)

    # Asked for a full step, got 0.6 because the wall stopped the body.
    agent._pending_move = ((0.6, 10.0), agent._step)
    agent._measure_stride(replace(near_wall, position=(0.0, 10.0), step=2))
    assert agent.stride_ratio == pytest.approx(0.6)

    # One free step later the true stride is back.
    agent._pending_move = ((0.0, 10.0), clean.max_move_distance)
    agent._measure_stride(replace(near_wall, position=(1.0, 10.0), step=3))
    assert agent.stride_ratio == 1.0
    assert agent.step_length == pytest.approx(clean.max_move_distance)


def test_the_measured_stride_is_episodic():
    """A new world is a new body: the estimate must not leak across episodes."""
    clean = make_world(56)
    agent = build_candidate(clean)
    drive_config(agent, perturbed_world("p_dynamics", 56), 40)
    assert agent.stride_ratio == pytest.approx(0.5)

    agent.reset()

    assert agent.stride_ratio == 1.0
    assert agent.step_length == clean.max_move_distance
    assert agent.step_length == pytest.approx(clean.max_move_distance)


def test_the_model_key_names_the_body_the_prediction_is_for():
    """The stride class is part of the state, so the two bodies are two states."""
    clean = make_world(48)
    full = build_candidate(clean)
    driven = build_candidate(clean)
    drive_config(full, clean, 120)
    drive_config(driven, perturbed_world("p_dynamics", 48), 120)

    observation = ViabilityEnv(clean).reset()

    assert len(full._encode(observation)) == 4
    assert full._encode(observation)[-1] == 0
    assert driven._encode(observation)[-1] == 1


def test_energy_transports_across_bodies_but_integrity_does_not():
    """R1 (docs/17 §2): a step's *price* transfers, a step's *landing* does not.

    What a step costs is the price list, which the stride does not change. Whether
    the step ends inside a hazard is exactly what the stride does change, so the
    other body's integrity answer must not be reused — only the action prior, and
    the geometric screen, may speak to it.
    """
    model = _FittedModel.from_samples(
        [((0, 0, 0, 0), 0, -2.5, -12.0, 50.0, 60.0)] * 4
        + [((2, 1, 3, 0), 0, -9.0, 0.0, 50.0, 60.0)] * 4
    )

    d_energy, d_integrity, damage_rate = model.predict((0, 0, 0, 1), 0)

    assert d_energy == -2.5          # transported from the full-stride cell
    assert d_integrity == -6.0       # the action prior, not -12.0
    assert damage_rate == 0.5        # the action prior, not 1.0


def test_the_trip_cost_is_priced_by_the_measured_stride():
    """Same walk, same energy-per-step, twice the price for half a stride."""
    clean = make_world(57)
    agent = build_candidate(clean)
    observation = ViabilityEnv(clean).reset()
    agent.reset()
    key = agent._encode(observation)
    agent.model.current = _FittedModel.from_samples(
        [(key, index, -2.5, 0.0, 50.0, 60.0) for index in range(len(agent._actions))]
    )
    agent._trip_distance = 6.0

    full_stride = agent._trip_cost(key)
    agent._stride_ratio = 0.5
    agent._step = 0.5
    half_stride = agent._trip_cost(key)

    assert full_stride == pytest.approx(6 * 2.5)
    assert half_stride == pytest.approx(12 * 2.5)
    assert half_stride == pytest.approx(2 * full_stride)


def test_the_constraint_refuses_a_walk_the_tank_cannot_pay_for():
    """A trip priced by the body's stride is a feasibility question, not a gamble."""
    config = make_world(49)
    agent = build_candidate(config)
    observation = ViabilityEnv(config).reset()
    agent.reset()
    key = agent._encode(observation)
    agent.model.current = _FittedModel.from_samples(
        [(key, index, -2.5, 0.0, 50.0, 60.0) for index in range(len(agent._actions))]
    )
    agent._trip_distance = 6.0  # six steps x 2.5 = 15 energy to arrive

    poor = replace(observation, energy=10.0)
    poor_allowed = agent._allowed_actions(poor, key)
    assert poor_allowed
    assert all(agent._actions[i].kind is not ActionType.MOVE for i in poor_allowed)

    solvent = replace(observation, energy=40.0)
    solvent_allowed = agent._allowed_actions(solvent, key)
    assert any(agent._actions[i].kind is ActionType.MOVE for i in solvent_allowed)


# -- 7. belief under degraded sensing: R2 (v2) -------------------------------
def sighting(step, x, y, entity_id="food-0", kind="resource", position=(2.0, 2.0),
             energy=90.0, hazards=()):
    entity = ObservedEntity(entity_id, kind, x, y, 25.0 if kind == "resource" else None)
    return Observation(
        position=position,
        energy=energy,
        integrity=60.0,
        step=step,
        alive=True,
        visible_resources=(entity,) if kind == "resource" else (),
        visible_hazards=hazards or ((entity,) if kind == "hazard" else ()),
    )


def test_the_belief_is_a_window_not_a_running_total():
    """R2: the filter forgets. Only the last BELIEF_WINDOW sightings count."""
    memory = SpatialMemory()
    for index in range(BELIEF_WINDOW + 3):
        memory.observe(sighting(index + 1, 10.0 + index, 10.0))

    x, y, count = memory.belief("food-0", 0.0, 0.0, BELIEF_WINDOW + 3)

    assert count == BELIEF_WINDOW
    first_kept = 10.0 + 3  # the earliest three sightings have been forgotten
    assert x == pytest.approx(sum(first_kept + i for i in range(BELIEF_WINDOW)) / BELIEF_WINDOW)


def test_a_multi_frame_estimate_beats_a_single_frame():
    """R2: the whole point. Averaging independent sightings halves the noise."""
    memory = SpatialMemory()
    estimates = []
    for step in range(1, BELIEF_WINDOW + 1):
        memory.observe(sighting(step, 10.0 + 0.4 * (-1) ** step, 10.0))
        estimates.append(memory.belief("food-0", 0.0, 0.0, step))
    error = abs(estimates[-1][0] - 10.0)
    single = abs(estimates[0][0] - 10.0)
    assert error < single


def test_confidence_decays_when_an_entity_stops_being_seen():
    """R2: unobserved entities do not keep their confidence."""
    memory = SpatialMemory()
    memory.observe(sighting(1, 10.0, 10.0))
    memory.observe(sighting(2, 10.0, 10.0))
    cell = memory.index_of(10.0, 10.0)

    assert memory.confidence(cell, 2) == 2
    assert memory.trusts_food(2) is True

    stale = 2 + BELIEF_MAX_AGE + 1
    assert memory.confidence(cell, stale) == 0
    assert memory.trusts_food(stale) is False
    assert memory.belief("food-0", 0.0, 0.0, stale)[2] == 0


def test_a_single_sighting_is_not_a_trusted_meal():
    """p_vision's repair: one noisy sighting and a corroborated one are two states."""
    memory = SpatialMemory()
    memory.observe(sighting(1, 12.0, 12.0))

    assert memory.trusts_food(1) is False
    assert memory.nearest_food_belief((2.0, 2.0), 1)[1] == 1

    memory.observe(sighting(2, 12.0, 12.0))

    assert memory.trusts_food(2) is True
    assert memory.nearest_food_belief((2.0, 2.0), 2)[1] == 2


def test_the_food_code_separates_a_guess_from_a_belief_from_a_meal_in_reach():
    config = make_world(50)
    agent = build_candidate(config)
    far_away = sighting(1, 12.0, 12.0)

    agent.memory.observe(far_away)
    assert agent._food_code(far_away) == 1  # one sighting is still a guess
    agent.memory.observe(replace(far_away, step=2))
    # Query at the step of the second sighting: asking from step 1 would be
    # asking the memory to use evidence from the future, which it now refuses.
    corroborated = replace(far_away, step=2)
    assert agent._food_code(corroborated) == 2  # corroborated, still out of reach

    close = replace(far_away, position=(11.5, 12.0), step=2)
    assert agent._food_code(close) == 3    # believed and within the interaction radius

    agent.memory = SpatialMemory()
    assert agent._food_code(replace(far_away, step=2, visible_resources=())) == 0


def test_the_memory_is_cleared_between_episodes():
    config = make_world(58)
    agent = build_candidate(config)
    drive_config(agent, config, 120)
    assert agent.memory.sightings

    agent.reset()

    assert agent.memory.sightings == {}
    assert all(step == -1 for step in agent.memory.visited_step)
    assert all(step == -1 for step in agent.memory.food_step)
    assert all(item is None for item in agent.memory.food_position)


# -- 8. the memory ablation is a real ablation (v2) --------------------------
def test_the_memory_ablation_neither_writes_nor_reads_entity_history():
    """docs/17 §2: with the memory off, nothing about an entity crosses steps."""
    config = make_world(59)
    agent = build_candidate(config, use_memory=False)
    observation = ViabilityEnv(config).reset()
    agent.reset()

    agent.act(observation)

    assert agent.memory.sightings == {}
    assert all(step == -1 for step in agent.memory.visited_step)
    assert all(item is None for item in agent.memory.food_position)


def test_the_memory_ablation_decides_from_the_current_observation_alone():
    """Same current observation, different histories, same decision."""
    config = make_world(60)
    target = Observation(
        position=(10.0, 10.0),
        energy=40.0,
        integrity=60.0,
        step=200,
        alive=True,
        visible_resources=(ObservedEntity("food-3", "resource", 12.0, 10.0, 25.0),),
        visible_hazards=(),
    )

    fresh = build_candidate(config, use_memory=False)
    fresh.reset()
    # A history that would move any filter's estimate somewhere else entirely.
    for step, x in ((1, 4.0), (2, 20.0), (3, 6.0)):
        fresh.memory.observe(
            Observation(
                position=(3.0, 3.0),
                energy=50.0,
                integrity=60.0,
                step=step,
                alive=True,
                visible_resources=(ObservedEntity("food-3", "resource", x, 18.0, 25.0),),
                visible_hazards=(),
            )
        )

    history_free = build_candidate(config, use_memory=False)
    history_free.reset()

    assert fresh.act(target) == history_free.act(target)


# -- 9. integrity as a hard constraint: R3 (v2) ------------------------------
def test_integrity_is_a_constraint_not_a_price():
    """v2: an action that lands inside a hazard is infeasible, learned or not.

    docs/10 §2.2 / docs/14 §11 measured the candidate taking 4.5-22.5x A's damage
    per 100 steps while the table's damage rate never crossed the veto threshold: a
    45-degree sector holds both the samples that walk in and the samples that walk
    past. The repair is geometric — the landing point is screened against the
    observed hazard positions, so it holds before the table has learned anything.
    """
    config = make_world(52)
    agent = build_candidate(config)
    observation = ViabilityEnv(config).reset()
    agent.reset()

    hazard = ObservedEntity("hazard-0", "hazard", 3.0, 2.0)
    near = replace(observation, visible_hazards=(hazard,))
    agent.memory.observe(near)

    walking_in = [
        index for index, action in enumerate(agent._actions)
        if action.kind is ActionType.MOVE
        and math.hypot(
            observation.position[0] + action.dx - 3.0,
            observation.position[1] + action.dy - 2.0,
        ) <= 1.0
    ]
    assert walking_in, "the fixture has no action that walks into the hazard"

    allowed = agent._allowed_actions(near, agent._encode(near))

    assert allowed
    assert not set(walking_in) & set(allowed), "an action landing in a hazard was allowed"
    # standing inside the hazard is damage too, so the in-place actions go as well
    assert all(agent._actions[index].kind is not ActionType.FORAGE for index in allowed)
    assert all(agent._actions[index].kind is not ActionType.REST for index in allowed)


def test_the_geometric_verdict_changes_when_the_stride_does():
    """The screen is the *body's* geometry: half a stride is half the reach.

    A hazard 1.6 units away is inside the damage radius of a move that carries 1.0
    and outside it for a move that carries 0.5 — the same observation, two bodies,
    two verdicts.
    """
    config = make_world(61)
    agent = build_candidate(config)
    observation = ViabilityEnv(config).reset()
    agent.reset()
    hazard = ObservedEntity("hazard-0", "hazard", 2.0 + 1.6, 2.0)
    near = replace(observation, visible_hazards=(hazard,))
    agent.memory.observe(near)
    toward = max(
        (index for index, action in enumerate(agent._actions)
         if action.kind is ActionType.MOVE and action.dx > 0 and abs(action.dy) < 1e-9),
        key=lambda index: agent._actions[index].dx,
    )

    assert agent._lands_in_danger(near, toward) is True

    agent._stride_ratio = 0.5
    agent._step = 0.5

    assert agent._lands_in_danger(near, toward) is False


def test_a_safe_alternative_survives_the_screen():
    config = make_world(62)
    agent = build_candidate(config)
    observation = ViabilityEnv(config).reset()
    agent.reset()
    hazard = ObservedEntity("hazard-0", "hazard", 3.0, 2.0)
    near = replace(observation, visible_hazards=(hazard,))
    agent.memory.observe(near)

    allowed = agent._allowed_actions(near, agent._encode(near))

    assert allowed
    assert all(not agent._lands_in_danger(near, index) for index in allowed)


def test_the_screen_does_not_deadlock_when_every_action_lands_in_a_hazard():
    """All ten actions unsafe is a situation the body can be in; it must still act."""
    config = make_world(63)
    agent = build_candidate(config)
    observation = ViabilityEnv(config).reset()
    agent.reset()
    hazards = tuple(
        ObservedEntity(f"hazard-{index}", "hazard", 2.0 + 0.0 * index, 2.0)
        for index in range(8)
    )
    surrounded = replace(observation, visible_hazards=hazards)
    agent.memory.observe(surrounded)

    allowed = agent._allowed_actions(surrounded, agent._encode(surrounded))

    assert allowed, "the constraint deadlocked the body"
    assert set(allowed) <= set(range(len(agent._actions)))


def test_the_constraint_ablation_bypasses_the_geometric_screen():
    """``use_constraint=False`` must not reach the screen at all."""
    config = make_world(64)
    agent = build_candidate(config, use_constraint=False)
    observation = ViabilityEnv(config).reset()
    agent.reset()
    hazard = ObservedEntity("hazard-0", "hazard", 3.0, 2.0)
    near = replace(observation, visible_hazards=(hazard,))
    agent.memory.observe(near)

    def boom(*_args, **_kwargs):
        raise AssertionError("the geometric screen ran with the constraint off")

    agent._lands_in_danger = boom
    agent.act(near)


def test_memory_grid_matches_the_registered_resolution():
    memory = SpatialMemory()

    assert (memory.columns, memory.rows) == (GRID_COLUMNS, GRID_ROWS)
    assert memory.cell_size == 4.0
    assert memory.size == 25
    assert memory.index_of(0.0, 0.0) == 0
    assert memory.index_of(19.99, 19.99) == 24
    assert memory.center_of(12) == (10.0, 10.0)


def test_memory_prefers_remembered_food_over_the_coldest_cell():
    memory = SpatialMemory()
    memory.visited_step = [20] * memory.size
    memory.food_position[24] = (18.0, 18.0)
    memory.food_step[24] = 5
    memory.visited_step[24] = 5
    memory.visited_step[1] = 1

    memory.food_sightings[24] = TRUSTED_SIGHTINGS

    assert memory.holds_food(24)
    assert memory.knows_food()
    assert memory.target((2.0, 2.0), 6) == (18.0, 18.0)

    memory.note_forage((18.0, 18.0), 9)
    assert not memory.holds_food(24)
    assert not memory.knows_food()
    assert memory.target((2.0, 2.0), 10) == memory.center_of(1)


def test_damage_is_a_rate_decision_not_a_negative_mean():
    """One hit among nine clean steps must not flag the whole cell as damaging."""
    model = _FittedModel.from_samples(
        [((0, 0, 0), 0, -2.5, 0.0, 50.0, 60.0)] * 9
        + [((0, 0, 0), 0, -2.5, -12.0, 50.0, 60.0)]
    )
    _predicted_energy, predicted_integrity, damage_rate = model.predict((0, 0, 0), 0)

    assert predicted_integrity < 0.0  # the mean is negative ...
    assert damage_rate < DAMAGE_THRESHOLD  # ... but the rate is not


def test_the_constraint_vetoes_a_predicted_damaging_action():
    agent = candidate()
    observation = ViabilityEnv(make_world(44)).reset()
    agent.reset()
    key = agent._encode(observation)
    model = _FittedModel.from_samples([])
    model.sums[(key, 0)] = [-2.5, -12.0, 4, 4]
    model.priors[0] = [-2.5, -12.0, 4, 4]
    agent.model.current = model

    allowed = agent._allowed_actions(observation, key)

    assert 0 not in allowed
    assert allowed


def test_the_candidate_reports_its_prediction_and_version_for_the_log(tmp_path):
    agent, _ = train()
    log = JsonlEventLog(tmp_path / "candidate.jsonl")

    run_episode(ViabilityEnv(make_world(45)), agent, horizon=20, log=log)

    steps = [record for record in log.read() if record["event_type"] == "step"]
    assert steps
    prediction = steps[0]["payload"]["predicted_outcome"]
    assert prediction["model_version"] == agent.model.version
    assert {
        "predicted_energy",
        "predicted_integrity",
        "predicted_damage_rate",
        "accepted_updates",
        "rolled_back_updates",
    } <= set(prediction)
    assert json.dumps(prediction) is not None
    assert log.verify()


def test_training_uses_worlds_disjoint_from_every_evaluation_seed(monkeypatch):
    from viability_agi import candidate as module

    used: list[int] = []
    real = module.make_world

    def spy(seed: int):
        used.append(seed)
        return real(seed)

    monkeypatch.setattr(module, "make_world", spy)
    train_candidate(600, 60)

    assert used
    assert set(used) & set(range(0, 120)) == set()


def test_training_budget_is_reported_and_respected():
    _, report = train(budget=900, horizon=60)

    assert report.steps <= report.budget_steps
    assert report.episodes == 15
    assert report.train_seed_offset >= 1_000_000




def test_the_belief_rejects_sightings_from_the_future():
    """Causality: a sighting stamped later than the query step is not evidence.

    ``recent()`` used to test only ``step - seen <= BELIEF_MAX_AGE``; a sighting
    from the future gives a negative age, which passed, so a belief could be
    built from observations the individual had not made yet.
    """
    memory = SpatialMemory()
    memory.observe(sighting(10, 99.0, 99.0))

    x, y, count = memory.belief("food-0", 1.0, 1.0, 5)

    assert count == 0, "a future sighting must not corroborate a belief"
    assert (x, y) == (1.0, 1.0), "with no usable sighting the current frame is the belief"


def test_confidence_and_trust_reject_sightings_from_the_future():
    """The same causal bound has to hold on the confidence path."""
    memory = SpatialMemory()
    memory.observe(sighting(10, 10.0, 10.0))
    cell = memory.index_of(10.0, 10.0)

    assert memory.confidence(cell, 5) == 0
    assert memory.trusts_food(5) is False


def test_the_no_memory_arm_writes_no_cross_step_history():
    """docs/17 §6.1: use_memory=False must not write foraged_step either.

    A successful forage used to call ``note_forage`` unconditionally, so the
    no-memory ablation still carried cross-step history in ``foraged_step``.
    The assertion covers the whole snapshot *and* that array specifically,
    because checking only a few arrays is what let this leak survive.
    """
    config = make_world(11)
    agent = build_candidate(config, use_memory=False)
    start = Observation(
        position=(3.0, 3.0),
        energy=80.0,
        integrity=60.0,
        step=7,
        alive=True,
        visible_resources=(),
        visible_hazards=(),
    )
    memory_before = agent.memory.snapshot()
    agent.act(start)
    after = replace(start, energy=start.energy + 12.0, step=start.step + 1)

    agent.learn(start, Action.forage(), 0.0, after, False)

    assert agent.memory.snapshot() == memory_before, "no-memory arm wrote memory state"
    assert all(value == -1 for value in agent.memory.foraged_step), (
        "no-memory ablation wrote cross-step forage history"
    )


def test_the_no_memory_arm_reads_no_history(monkeypatch):
    """docs/17 §7-1: prove the write side *and* the read side.

    ``use_memory=False`` must not consult any remembered entity, cell belief or
    goal. Every memory interface it could reach through ``act()``/``learn()`` is
    replaced with a spy that records the call and fails loudly, so a single
    read leaves both a raised error and a name in ``called``.
    """
    config = make_world(12)
    agent = build_candidate(config, use_memory=False)
    interfaces = (
        "observe",
        "note_forage",
        "belief",
        "spread",
        "target",
        "trusts_food",
        "nearest_food_belief",
    )
    called: list[str] = []

    def spy_for(name: str):
        def spy(*args, **kwargs):
            called.append(name)
            raise AssertionError(f"no-memory arm read memory.{name}")
        return spy

    for name in interfaces:
        if hasattr(agent.memory, name):
            monkeypatch.setattr(agent.memory, name, spy_for(name))

    start = Observation(
        position=(4.0, 4.0),
        energy=70.0,
        integrity=60.0,
        step=3,
        alive=True,
        visible_resources=(ObservedEntity("food-0", "resource", 5.0, 4.0, 25.0),),
        visible_hazards=(),
    )
    action = agent.act(start)
    after = replace(start, energy=start.energy + 10.0, step=start.step + 1)
    agent.learn(start, action, 0.0, after, False)

    assert called == [], f"no-memory arm read history through {sorted(set(called))}"


def _model_with(samples):
    return _FittedModel.from_samples(samples)


def test_the_signature_changes_when_the_tables_change():
    """docs/17 §10.2-2: a table change must be visible in the signature."""
    empty = _model_with([])
    model = _model_with([])
    model.sums[(empty_key := (0, 0, 0, 0, 0), 0)] = [1.0, 2.0, 3, 4]

    assert empty.signature() != model.signature()


def test_the_signature_is_stable_for_identical_tables():
    """Same contents must hash the same, whatever the insertion order was."""
    first = _model_with([])
    second = _model_with([])
    first.sums[((0, 0, 0, 0, 0), 0)] = [1.0, 2.0, 3, 4]
    first.sums[((1, 0, 0, 0, 0), 1)] = [5.0, 6.0, 7, 8]
    second.sums[((1, 0, 0, 0, 0), 1)] = [5.0, 6.0, 7, 8]
    second.sums[((0, 0, 0, 0, 0), 0)] = [1.0, 2.0, 3, 4]

    assert first.signature() == second.signature()


def test_an_accepted_update_records_the_signature_relationship():
    """accepted: the recorded candidate signature becomes the incumbent's.
    rolled_back: the incumbent table must survive untouched."""
    model = OnlineViabilityModel(refit_interval=1, validation_stride=2)
    key = (0, 0, 0, 0, 0)
    for action in range(2):
        model.record(key, action, -2.5, 0.0, 80.0, 60.0)

    first = model.refit(step=1)

    assert first["event"] == "accepted"
    assert first["incumbent_signature"] is None  # the first model has no incumbent
    assert first["signature_changed"] is None
    assert first["candidate_signature"] == model.current.signature()

    # Make the incumbent perfect on the validation buffer, then propose a fit
    # from contradicting samples: the proposal must be rolled back and the
    # incumbent table must keep its signature.
    model.current = _FittedModel.from_samples(model._validation_buffer)
    incumbent = model.current.signature()
    model._fit_buffer.clear()
    for action in range(2):
        model._fit_buffer.append((key, action, 9.9, -9.9, 10.0, 5.0))

    second = model.refit(step=2)

    assert second["event"] == "rolled_back", second
    assert second["incumbent_signature"] == incumbent
    assert model.current.signature() == incumbent


def test_the_audit_fields_do_not_change_the_decision_sequence():
    """Enabling the audit must not move any accept/rollback decision."""
    def run():
        model = OnlineViabilityModel(refit_interval=2, validation_stride=3)
        key = (0, 0, 0, 0, 0)
        events = []
        for step in range(1, 40):
            for action in range(4):
                model.record(key, action, -2.0 - 0.1 * action, 0.0, 80.0, 60.0)
            entry = model.refit(step=step)
            if entry is not None:
                events.append((entry["step"], entry["event"], entry["version"]))
        return events

    assert run() == run()


def test_a_checkpoint_restores_the_exact_policy_state(tmp_path):
    """P1 (docs/17 §11): signature, tables, buffers, counters, version chain."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent, _ = train(budget=18_000, horizon=300)
    path = tmp_path / "ck.json"
    saved = agent.save_checkpoint(path)
    restored = load_candidate_checkpoint(path)

    assert restored.model.current.signature() == agent.model.current.signature()
    assert restored.model.version == agent.model.version
    assert restored.model.accepted == agent.model.accepted
    assert restored.model.rolled_back == agent.model.rolled_back
    assert restored.model._fit_seen == agent.model._fit_seen
    assert restored.model._validation_seen == agent.model._validation_seen
    assert restored.model._fit_buffer == agent.model._fit_buffer
    assert restored.model._validation_buffer == agent.model._validation_buffer
    assert restored._actions == agent._actions
    assert restored.memory.snapshot() == agent.memory.snapshot()
    assert saved["model"]["current_signature"] == agent.model.current.signature()


def test_two_replicas_from_one_checkpoint_behave_identically(tmp_path):
    """Same checkpoint, same inputs: identical decisions and model evolution."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent, _ = train(budget=18_000, horizon=300)
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    first = load_candidate_checkpoint(path)
    second = load_candidate_checkpoint(path)

    config = make_world(0)
    observation = ViabilityEnv(config).reset()
    for _ in range(30):
        action_a = first.act(observation)
        action_b = second.act(observation)
        assert action_a == action_b
        after = Observation(
            position=observation.position,
            energy=observation.energy - 2.5,
            integrity=observation.integrity,
            step=observation.step + 1,
            alive=True,
            visible_resources=observation.visible_resources,
            visible_hazards=observation.visible_hazards,
        )
        first.learn(observation, action_a, 0.0, after, False)
        second.learn(observation, action_b, 0.0, after, False)
        observation = after

    assert first.model.current.signature() == second.model.current.signature()
    assert first.model.version == second.model.version


def test_a_saved_checkpoint_is_byte_identical_for_the_same_state(tmp_path):
    """Two saves of the same state must match: no addresses, no clock, sorted keys."""
    agent, _ = train(budget=18_000, horizon=300)
    first = tmp_path / "a.json"
    second = tmp_path / "b.json"
    agent.save_checkpoint(first)
    agent.save_checkpoint(second)

    assert first.read_bytes() == second.read_bytes()


def test_restoring_into_the_memory_arm_keeps_the_same_beliefs(tmp_path):
    """The memory component survives a checkpoint round trip untouched."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent, _ = train(budget=18_000, horizon=300)
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    restored = load_candidate_checkpoint(path)

    assert restored.memory.snapshot() == agent.memory.snapshot()
    step = 100
    entity = ObservedEntity("food-9", "resource", 5.0, 5.0, 25.0)
    agent.memory.observe(Observation(
        position=(4.0, 5.0), energy=70.0, integrity=60.0, step=step, alive=True,
        visible_resources=(entity,), visible_hazards=(),
    ))
    restored.memory.observe(Observation(
        position=(4.0, 5.0), energy=70.0, integrity=60.0, step=step, alive=True,
        visible_resources=(entity,), visible_hazards=(),
    ))
    assert restored.memory.belief("food-9", 5.0, 5.0, step) == agent.memory.belief(
        "food-9", 5.0, 5.0, step
    )


def _warm_up(agent, *, steps=10, refit_interval=2):
    """Give a small trained agent real tables, journal entries and body state.

    A short ``train()`` never reaches ``REFIT_INTERVAL``, so it returns with no
    fitted table and an empty journal; a checkpoint of that state cannot show a
    tampered table or a lost journal. This drives the same lifecycle the long
    training run does, just far enough to have something to lose.
    """
    agent.model.refit_interval = refit_interval
    agent._learning_enabled = True
    env = ViabilityEnv(make_world(0))
    observation = env.reset()
    for _ in range(steps):
        action = agent.act(observation)
        result = env.step(action)
        agent.learn(observation, action, 0.0, result.observation, result.done)
        observation = result.observation
        if not observation.alive:
            break
    assert agent.model.current is not None and agent.model.journal
    return agent


def _continue_and_compare(original, restored, *, steps=8, env_seed=0):
    """Drive one *real* trajectory through both lives and compare every step.

    Shared by the continuation test and by its controlled mutations, so that
    "this assertion catches a lost field" is demonstrated on the very assertions
    the real test relies on (M007: a test whose name covers a mechanism it never
    executes is worse than no test). The agents are **not** ``reset()``: a reset
    would wipe the life we are trying to continue.
    """
    assert restored._steps == original._steps
    assert len(restored.model.journal) == len(original.model.journal)
    assert restored.model.version == original.model.version
    before_steps = original._steps
    before_journal = len(original.model.journal)

    env = ViabilityEnv(make_world(env_seed))
    observation = env.reset()
    for _ in range(steps):
        action_a = original.act(observation)
        action_b = restored.act(observation)
        assert action_a == action_b
        result = env.step(action_a)
        original.learn(observation, action_a, 0.0, result.observation, result.done)
        restored.learn(observation, action_b, 0.0, result.observation, result.done)
        assert restored._steps == original._steps
        assert restored.model.version == original.model.version
        assert restored.model._fit_seen == original.model._fit_seen
        assert restored.model._validation_seen == original.model._validation_seen
        assert restored.model.journal == original.model.journal
        assert (
            restored.model._validation_buffer.maxlen
            == original.model._validation_buffer.maxlen
        )
        assert list(restored.model._validation_buffer) == list(
            original.model._validation_buffer
        )
        assert list(restored.model._fit_buffer) == list(original.model._fit_buffer)
        if original.model.current is not None:
            assert restored.model.current.signature() == original.model.current.signature()
        assert restored._stride_ratio == original._stride_ratio
        assert restored._step == original._step
        observation = result.observation
        if not observation.alive:
            break

    # Growth first: without it every comparison above is vacuous (M007 §13.2-2).
    assert original._steps > before_steps, "the continuation never learned"
    new_entries = original.model.journal[before_journal:]
    assert new_entries, "the continuation never refitted"
    assert {entry["decision"] for entry in new_entries} <= {"accepted", "rolled_back"}
    return [entry["decision"] for entry in new_entries]


def test_a_restored_copy_continues_exactly_like_the_original_across_a_refit(tmp_path):
    """M005/M007: the *original* object against the restored copy, across refits.

    ``train()`` ends with ``freeze()``, so learning is re-enabled on **both**
    sides here — production ``freeze()`` semantics are untouched — otherwise
    ``learn()`` returns before the counters move and the whole test is a
    tautology. Each life also gets its **own** audit ledger, and the two ledgers
    are compared record by record.
    """
    from viability_agi.candidate import load_candidate_checkpoint

    agent, _ = train(budget=18_000, horizon=300)
    agent.model.refit_interval = 2  # force refit boundaries inside the window
    agent._learning_enabled = True
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    restored = load_candidate_checkpoint(path)
    assert restored._learning_enabled is True
    assert restored.update_log is None, "the loader must not reopen the ledger by itself"

    arm_a = agent.attach_update_log(tmp_path / "arm_a.jsonl", parent_checkpoint=path)
    arm_b = restored.attach_update_log(tmp_path / "arm_b.jsonl", parent_checkpoint=path)
    assert arm_a.path != arm_b.path

    decisions = _continue_and_compare(agent, restored, steps=8)

    assert len(decisions) > 0, "refits_observed must be > 0"
    # Same science in two separate chains: compare the payloads, then each chain.
    payloads_a = [
        record["payload"] for record in arm_a.read() if record["event_type"] == "model_update"
    ]
    payloads_b = [
        record["payload"] for record in arm_b.read() if record["event_type"] == "model_update"
    ]
    assert payloads_a == payloads_b
    assert len(payloads_a) == len(decisions)
    assert arm_a.verify() and arm_b.verify()
    for log, arm in ((arm_a, "arm_a"), (arm_b, "arm_b")):
        first = log.read()[0]
        assert first["event_type"] == "life_started"
        assert first["payload"]["parent_checkpoint"] == str(path)
        assert first["agent_id"] != ""


def test_losing_the_step_count_fails_the_continuation_comparison(tmp_path):
    """Controlled mutation (M007 §13.2-4): the M005 defect must turn the test red."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent = _warm_up(train(budget=3_000, horizon=300)[0])
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    restored = load_candidate_checkpoint(path)
    restored._steps = 0  # exactly the M005 regression

    with pytest.raises(AssertionError):
        _continue_and_compare(agent, restored, steps=4)


def test_losing_the_journal_fails_the_continuation_comparison(tmp_path):
    """Second controlled mutation: a dropped audit trail must also turn it red."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent = _warm_up(train(budget=3_000, horizon=300)[0])
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    restored = load_candidate_checkpoint(path)
    assert restored.model.journal, "the mutation below must have something to drop"
    restored.model.journal = []

    with pytest.raises(AssertionError):
        _continue_and_compare(agent, restored, steps=4)


def test_a_new_arm_ledger_refuses_a_path_that_already_has_records(tmp_path):
    from viability_agi.candidate import load_candidate_checkpoint

    agent, _ = train(budget=1_200, horizon=300)
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    restored = load_candidate_checkpoint(path)
    used = tmp_path / "used.jsonl"
    agent.attach_update_log(used, parent_checkpoint=path)

    with pytest.raises(ValueError, match="already holds records"):
        restored.attach_update_log(used, parent_checkpoint=path)


def test_resuming_the_original_ledger_continues_that_one_chain(tmp_path):
    """The one legitimate reopen: single life, writer stopped, chain head matches."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent, _ = train(budget=1_200, horizon=300)
    log = JsonlEventLog(tmp_path / "life.jsonl", agent_id="candidate-model")
    log.append("model_update", 1, {"event": "accepted"})
    agent.update_log = log
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    assert agent._update_log_descriptor()["event_count"] == 1

    resumed = load_candidate_checkpoint(path, reopen_update_log=True)
    assert resumed.update_log is not None
    resumed.update_log.append("model_update", 2, {"event": "rolled_back"})
    records = resumed.update_log.read()
    assert [record["event_id"] for record in records] == [1, 2]
    assert resumed.update_log.verify()


def test_resuming_is_refused_once_another_life_appended_to_the_ledger(tmp_path):
    """docs/17 §13.3: the head compared is the checkpoint's, not the file's tail."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent, _ = train(budget=1_200, horizon=300)
    log = JsonlEventLog(tmp_path / "life.jsonl", agent_id="candidate-model")
    log.append("model_update", 1, {"event": "accepted"})
    agent.update_log = log
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)

    # Another life keeps writing to the same file after the checkpoint was saved.
    later = JsonlEventLog(tmp_path / "life.jsonl", agent_id="candidate-model")
    later.append("model_update", 2, {"event": "accepted"})
    assert later.verify(), "the file itself is a valid chain; only the lineage is wrong"

    with pytest.raises(ValueError, match="another life appended"):
        load_candidate_checkpoint(path, reopen_update_log=True)


def _rewrite_checkpoint(path, mutate, *, recompute_digest=False):
    """Edit a saved checkpoint in place, as an attacker or a bad tool would."""
    from viability_agi.candidate import _canonical_digest

    payload = json.loads(path.read_text(encoding="utf-8"))
    mutate(payload)
    if recompute_digest:
        protected = {key: value for key, value in payload.items() if key != "integrity"}
        payload["integrity"]["protected_digest"] = _canonical_digest(protected)
    path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def test_a_checkpoint_that_no_longer_matches_its_manifest_is_refused(tmp_path):
    from viability_agi.candidate import load_candidate_checkpoint

    agent = _warm_up(train(budget=3_000, horizon=300)[0])
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    manifest = json.loads(path.with_name(path.name + ".manifest.json").read_text(encoding="utf-8"))
    assert manifest["checkpoint_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert manifest["candidate_steps"] == agent._steps
    assert manifest["model_signature"] == agent.model.current.signature()

    _rewrite_checkpoint(
        path, lambda payload: payload["model"]["sums"][0]["value"].__setitem__(0, 99.0)
    )
    with pytest.raises(ValueError, match="no longer matches its registered manifest"):
        load_candidate_checkpoint(path)


def test_editing_protected_state_is_refused_even_without_a_manifest(tmp_path):
    """The embedded digest still catches an edit; the manifest is the second lock."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent = _warm_up(train(budget=3_000, horizon=300)[0])
    path = tmp_path / "ck.json"

    for mutate in (
        lambda payload: payload["model"]["sums"][0]["value"].__setitem__(1, 42.0),
        lambda payload: payload["runtime"].__setitem__("candidate_steps", 1),
        lambda payload: payload["model"]["validation_buffer"][0].__setitem__(2, 0.5),
        # docs/17 §15: lineage sits at the protected top level, so a no-manifest
        # edit of the life/arm identity must be caught by the digest alone.
        lambda payload: payload["lineage"].__setitem__("arm_id", "forged"),
    ):
        agent.save_checkpoint(path)  # a clean copy...
        path.with_name(path.name + ".manifest.json").unlink()  # ...without its second lock
        _rewrite_checkpoint(path, mutate)
        with pytest.raises(ValueError, match="does not match its digest"):
            load_candidate_checkpoint(path)


def test_a_checkpoint_missing_a_protected_field_is_refused(tmp_path):
    """Even with the digest recomputed, a missing required field must fail."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent = _warm_up(train(budget=3_000, horizon=300)[0])
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    path.with_name(path.name + ".manifest.json").unlink()
    _rewrite_checkpoint(
        path,
        lambda payload: payload["runtime"].pop("candidate_steps"),
        recompute_digest=True,
    )

    with pytest.raises(KeyError):
        load_candidate_checkpoint(path)


def test_an_unmeasured_stride_stays_unmeasured_across_a_checkpoint(tmp_path):
    """The ``None → 1.0`` defect (docs/17 §13.4-1): never measured is not full stride."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent = candidate()
    assert agent._stride_ratio is None and agent.stride_ratio == 1.0
    path = tmp_path / "ck.json"
    saved = agent.save_checkpoint(path)
    restored = load_candidate_checkpoint(path)

    assert saved["body"]["stride_ratio"] is None
    assert restored._stride_ratio is None
    assert restored.stride_ratio == 1.0


def test_a_non_default_validation_capacity_is_restored(tmp_path):
    from viability_agi.candidate import load_candidate_checkpoint

    agent = candidate()
    agent.model = OnlineViabilityModel(
        validation_capacity=7, validation_stride=2, refit_interval=3
    )
    for index in range(6):
        agent.model.record((0, 0, 0, 0, 0), index % 3, -2.5, 0.0, 80.0, 60.0)
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    restored = load_candidate_checkpoint(path)

    assert restored.model.validation_capacity == 7
    assert restored.model._validation_buffer.maxlen == 7
    assert list(restored.model._validation_buffer) == list(agent.model._validation_buffer)


def test_a_mid_step_state_cannot_be_checkpointed(tmp_path):
    """Boundary semantics (docs/17 §12.3-4): a step boundary, or an explicit refusal."""
    agent = candidate()
    env = ViabilityEnv(make_world(0))
    observation = env.reset()
    action = agent.act(observation)
    with pytest.raises(ValueError, match="mid-step"):
        agent.save_checkpoint(tmp_path / "ck.json")

    result = env.step(action)
    agent.learn(observation, action, 0.0, result.observation, result.done)
    agent.save_checkpoint(tmp_path / "ck.json")  # between steps is fine
    assert (tmp_path / "ck.json").exists()


def test_the_memory_geometry_and_goal_are_replaced_not_merged(tmp_path):
    """docs/17 §12.2-4/§13.4-3: restore is a replacement, not a merge."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent = candidate()
    agent.memory = SpatialMemory(cell_size=2.0, columns=4, rows=4)
    agent.memory.visited_step[0] = 7
    agent.memory.goal = 5
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    restored = load_candidate_checkpoint(path)

    assert restored.memory.cell_size == 2.0
    assert (restored.memory.columns, restored.memory.rows) == (4, 4)
    assert len(restored.memory.visited_step) == 16
    assert restored.memory.visited_step == agent.memory.visited_step
    assert restored.memory.goal == 5
    assert restored.memory.snapshot() == agent.memory.snapshot()


def test_two_arms_carry_distinguishable_life_and_arm_identity(tmp_path):
    """M009-1: two arms must be tellable apart in their own ledgers."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent, _ = train(budget=18_000, horizon=300)
    agent._learning_enabled = True
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path, life_id="life-1", arm_id="full")
    restored = load_candidate_checkpoint(path)

    log_a = agent.attach_update_log(
        tmp_path / "arm_full.jsonl", life_id="life-1", arm_id="full", parent_checkpoint=path
    )
    log_b = restored.attach_update_log(
        tmp_path / "arm_no_online.jsonl", life_id="life-1", arm_id="no-online",
        parent_checkpoint=path,
    )

    first_a = json.loads((tmp_path / "arm_full.jsonl").read_text(encoding="utf-8").splitlines()[0])
    first_b = json.loads((tmp_path / "arm_no_online.jsonl").read_text(encoding="utf-8").splitlines()[0])

    assert first_a["payload"].get("arm_id") == "full"
    assert first_b["payload"].get("arm_id") == "no-online"
    assert first_a["payload"].get("life_id") == first_b["payload"].get("life_id") == "life-1"
    parent_hash = __import__("hashlib").sha256(path.read_bytes()).hexdigest()
    assert first_a["payload"].get("parent_checkpoint_sha256") == parent_hash
    assert first_b["payload"].get("parent_checkpoint_sha256") == parent_hash
    assert first_a["agent_id"] != first_b["agent_id"]
    assert log_a.verify() and log_b.verify()


def test_recomputing_the_embedded_digest_still_fails_the_manifest(tmp_path):
    """M009-2: the manifest is an independent second lock."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent, _ = train(budget=18_000, horizon=300)
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path, life_id="life-1", arm_id="full")
    manifest_path = path.with_name(path.name + ".manifest.json")
    manifest_before = manifest_path.read_bytes()

    from viability_agi.candidate import _canonical_digest

    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["body"]["step"] = float(payload["body"]["step"]) + 1.0
    # Recompute the *real* protected digest so the checkpoint's own self-check
    # passes: only the manifest can catch this, which is what the test claims.
    payload["integrity"]["protected_digest"] = _canonical_digest(payload)
    recomputed = payload["integrity"]["protected_digest"]
    path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True), encoding="utf-8")

    # docs/17 §15.2-3: the interception must provably come from the manifest
    # layer, not from a trivially wrong digest string — the embedded self-check
    # now agrees with the edited content by construction.
    with pytest.raises(ValueError, match="registered manifest"):
        load_candidate_checkpoint(path)
    assert manifest_path.read_bytes() == manifest_before
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["integrity"]["protected_digest"] == recomputed


def test_lineage_is_inside_the_protected_digest(tmp_path):
    """docs/17 §15: tampering with lineage must break the digest."""
    from viability_agi.candidate import _canonical_digest

    agent, _ = train(budget=18_000, horizon=300)
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path, life_id="life-1", arm_id="full")

    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["lineage"]["arm_id"] == "full"
    assert "lineage" not in payload["integrity"], "lineage must not sit in the excluded block"
    assert payload["integrity"]["protected_digest"] == _canonical_digest(payload)

    payload["lineage"]["arm_id"] = "tampered"
    assert payload["integrity"]["protected_digest"] != _canonical_digest(payload)


# -- pause_updates (docs/20 §5 / §2.6): the A2 arm and probe-pause semantics --

def test_pause_updates_records_but_never_refits():
    """Arm-A2 contract: buffers and steps advance, refits and ledger stay still.

    This is the mechanism that makes the paired-arm contrast causal: the paused
    life sees the very same experience and differs from the full arm only in
    whether that experience was ever fitted.
    """
    agent, _ = train(budget=18_000, horizon=300)
    agent._learning_enabled = True
    agent.model.refit_interval = 5
    agent.pause_updates()

    version_before = agent.model.version
    journal_before = len(agent.model.journal)
    fit_seen_before = agent.model._fit_seen
    steps_before = agent._steps

    for seed in (1, 2, 3):
        drive(agent, seed, horizon=40)

    assert agent._steps > steps_before, "a paused arm must keep recording"
    assert agent.model._fit_seen > fit_seen_before, "buffers must keep growing"
    assert agent.model.version == version_before, "no refit while paused"
    assert len(agent.model.journal) == journal_before, "no refit attempt while paused"


def test_resume_updates_refits_again_at_the_next_boundary():
    """A pause is a pause: lifting it re-enables refits at the next interval."""
    agent, _ = train(budget=18_000, horizon=300)
    agent._learning_enabled = True
    agent.model.refit_interval = 5
    agent.pause_updates()
    drive(agent, 1, horizon=20)
    journal_while_paused = len(agent.model.journal)

    agent.resume_updates()
    drive(agent, 2, horizon=40)

    assert len(agent.model.journal) > journal_while_paused, (
        "after resume the next interval boundary must refit again"
    )


def test_freeze_and_pause_are_not_interchangeable():
    """freeze() stops recording entirely; pause_updates() keeps it running."""
    frozen, _ = train(budget=18_000, horizon=300)
    frozen.model.refit_interval = 5
    frozen.freeze()  # train() already froze; make the state explicit
    steps_before = frozen._steps
    fit_seen_before = frozen.model._fit_seen
    drive(frozen, 1, horizon=20)
    assert frozen._steps == steps_before and frozen.model._fit_seen == fit_seen_before

    paused, _ = train(budget=18_000, horizon=300)
    paused.model.refit_interval = 5
    paused._learning_enabled = True
    paused.pause_updates()
    steps_before = paused._steps
    drive(paused, 1, horizon=20)
    assert paused._steps > steps_before, (
        "pause and freeze must remain distinct semantics (docs/20 §5)"
    )


def test_updates_paused_survives_a_checkpoint(tmp_path):
    """A mid-life checkpoint of a paused arm must resume still paused."""
    from viability_agi.candidate import load_candidate_checkpoint

    agent, _ = train(budget=18_000, horizon=300)
    agent._learning_enabled = True
    agent.pause_updates()
    path = tmp_path / "ck.json"
    agent.save_checkpoint(path)
    restored = load_candidate_checkpoint(path)
    assert restored._updates_paused is True
    assert restored._learning_enabled is True


def test_probe_freeze_leaves_persistent_state_bit_identical():
    """Probe isolation (docs/20 §2.6): probing teaches nothing.

    The probe harness runs frozen episodes; every piece of state a later
    continuation could observe — version, counters, buffers, signature, the
    refit boundary — must come back exactly as it went in.
    """
    agent, _ = train(budget=18_000, horizon=300)
    agent.model.refit_interval = 5
    agent.freeze()
    snapshot = (
        agent.model.version,
        agent.model.accepted,
        agent.model.rolled_back,
        agent.model._fit_seen,
        agent.model._validation_seen,
        len(agent.model._fit_buffer),
        len(agent.model._validation_buffer),
        agent.model.current.signature() if agent.model.current is not None else None,
        agent._steps,
    )
    for seed in (101, 102, 103):
        env = ViabilityEnv(perturbed_world("p_dynamics", seed))
        observation = env.reset()
        agent.reset()
        while observation.alive:
            action = agent.act(observation)
            result = env.step(action)
            agent.learn(observation, action, 0.0, result.observation, result.done)
            observation = result.observation
    after = (
        agent.model.version,
        agent.model.accepted,
        agent.model.rolled_back,
        agent.model._fit_seen,
        agent.model._validation_seen,
        len(agent.model._fit_buffer),
        len(agent.model._validation_buffer),
        agent.model.current.signature() if agent.model.current is not None else None,
        agent._steps,
    )
    assert after == snapshot, "a probe wave must not teach the model anything"
