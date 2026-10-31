import pytest

from viability_agi.agents import (
    RandomController,
    ReflexController,
    build_controller,
)
from viability_agi.environment import (
    Action,
    ActionType,
    EnvironmentConfig,
    Observation,
    ObservedEntity,
    Resource,
    ViabilityEnv,
)
from viability_agi.episode import make_world, run_episode
from viability_agi.event_log import JsonlEventLog


def observation(
    position=(5.0, 5.0),
    energy=50.0,
    integrity=60.0,
    resources=(),
    hazards=(),
    step=0,
):
    return Observation(
        position=position,
        energy=energy,
        integrity=integrity,
        step=step,
        alive=True,
        visible_resources=resources,
        visible_hazards=hazards,
    )


def reflex(**overrides):
    values = dict(max_move=1.0, interaction_radius=1.0)
    values.update(overrides)
    return ReflexController(**values)


def small_config(**overrides):
    values = dict(
        width=10.0,
        height=10.0,
        initial_position=(1.0, 1.0),
        initial_energy=20.0,
        max_energy=100.0,
        initial_integrity=60.0,
        max_integrity=100.0,
        passive_energy_cost=1.0,
        move_energy_cost=1.5,
        rest_energy_gain=0.0,
        forage_energy_gain=10.0,
        hazard_damage=12.0,
        interaction_radius=1.0,
        sensor_radius=4.0,
        sensor_noise_std=0.0,
        max_move_distance=1.0,
        resources=(Resource("food", 2.0, 1.0, energy=10.0),),
        hazards=(),
        seed=3,
    )
    values.update(overrides)
    return EnvironmentConfig(**values)


def test_reflex_forages_on_contact():
    controller = reflex()
    food = ObservedEntity("food", "resource", 5.5, 5.0, 10.0)

    action = controller.act(observation(resources=(food,)))

    assert action.kind is ActionType.FORAGE


def test_reflex_moves_toward_visible_resource():
    controller = reflex()
    food = ObservedEntity("food", "resource", 7.0, 5.0, 10.0)

    action = controller.act(observation(resources=(food,)))

    assert action.kind is ActionType.MOVE
    assert (action.dx, action.dy) == pytest.approx((1.0, 0.0))


def test_reflex_flees_a_hazard_that_would_damage_next_step():
    controller = reflex()
    hazard = ObservedEntity("hot", "hazard", 6.0, 5.0)

    action = controller.act(observation(hazards=(hazard,)))

    assert action.kind is ActionType.MOVE
    assert (action.dx, action.dy) == pytest.approx((-1.0, 0.0))


def test_hazard_outside_flee_radius_does_not_override_foraging():
    controller = reflex()
    hazard = ObservedEntity("hot", "hazard", 9.0, 5.0)
    food = ObservedEntity("food", "resource", 5.5, 5.0, 10.0)

    action = controller.act(observation(resources=(food,), hazards=(hazard,)))

    assert action.kind is ActionType.FORAGE


def test_reflex_keeps_moving_even_when_starving_and_blind():
    """Resting recovers nothing in this world, so it must never be chosen."""
    controller = reflex()

    action = controller.act(observation(energy=5.0))

    assert action.kind is ActionType.MOVE


def test_foraging_does_not_look_like_a_blocked_move():
    """A non-moving action must not rotate the search heading.

    Regression for the bug where a stale ``_intended_step`` made every forage
    look like a collision, so the controller turned 90 degrees for no reason.
    """
    controller = reflex()
    food = ObservedEntity("food", "resource", 5.5, 5.0, 10.0)
    first = controller.act(observation(position=(5.0, 5.0)))
    controller.act(observation(position=(5.0, 5.0), resources=(food,), step=1))
    third = controller.act(observation(position=(5.0, 5.0), step=2))

    assert (first.dx, first.dy) == pytest.approx((1.0, 0.0))
    assert (third.dx, third.dy) == pytest.approx((1.0, 0.0))


def test_reflex_rotates_search_heading_when_a_wall_blocks_the_move():
    controller = reflex()
    controller.act(observation(position=(10.0, 5.0)))
    action = controller.act(observation(position=(10.0, 5.0), step=1))

    assert action.kind is ActionType.MOVE
    assert (action.dx, action.dy) == pytest.approx((0.0, 1.0))


def test_reflex_is_deterministic_for_the_same_observation_sequence():
    sequence = [observation(), observation(position=(5.0, 6.0), step=1)]
    first, second = reflex(), reflex()

    assert [first.act(item).to_dict() for item in sequence] == [
        second.act(item).to_dict() for item in sequence
    ]


def test_random_controller_is_reproducible_and_uses_the_observation_blindly():
    first = RandomController(seed=11)
    second = RandomController(seed=11)
    actions = [first.act(observation()).to_dict() for _ in range(20)]

    assert actions == [second.act(observation()).to_dict() for _ in range(20)]
    assert len({action["kind"] for action in actions}) > 1


def test_build_controller_rejects_unknown_names():
    with pytest.raises(ValueError, match="unknown controller"):
        build_controller("oracle", small_config())


def test_run_episode_records_metrics_and_writes_a_verifiable_log(tmp_path):
    config = small_config(resources=(Resource("food", 2.0, 1.0, energy=10.0),))
    env = ViabilityEnv(config)
    log = JsonlEventLog(tmp_path / "episode.jsonl")

    result = run_episode(env, reflex(), horizon=4, log=log)

    assert result.steps == 4
    assert result.survived
    assert result.resources_consumed == 1
    assert result.energy_gained == pytest.approx(10.0)
    assert sum(result.action_counts.values()) == 4
    assert log.verify()


def test_run_episode_stops_at_death():
    config = small_config(initial_energy=2.0, resources=())
    env = ViabilityEnv(config)

    result = run_episode(env, reflex(), horizon=50)

    assert result.steps == 1
    assert not result.survived
    assert result.energy == pytest.approx(0.0)


def test_world_is_reproducible_and_seed_dependent():
    assert make_world(4) == make_world(4)
    assert make_world(4).resources != make_world(5).resources


def test_stasis_is_not_viable_in_the_frozen_world():
    """Resting forever must not reach the horizon, or survival is a free metric."""

    class RestOnly:
        name = "rest-only"

        def act(self, _observation):
            return Action.rest()

    config = make_world(0)
    result = run_episode(ViabilityEnv(config), RestOnly(), horizon=300)

    # 50 energy / 1.0 passive cost per step: standing still buys exactly 50 steps.
    assert not result.survived
    assert result.steps == pytest.approx(50)
    assert result.resources_consumed == 0


def test_frozen_world_constants_match_the_registered_values():
    """docs/04 §2 is a pre-registered table; drift here invalidates every number."""
    config = make_world(0)

    assert (config.width, config.height) == (20.0, 20.0)
    assert config.initial_position == (2.0, 2.0)
    assert (config.initial_energy, config.max_energy) == (50.0, 100.0)
    assert (config.initial_integrity, config.max_integrity) == (60.0, 100.0)
    assert config.passive_energy_cost == 1.0
    assert config.move_energy_cost == 1.5
    assert config.rest_energy_gain == 0.0
    assert config.forage_energy_gain == 25.0
    assert config.hazard_damage == 12.0
    assert (config.interaction_radius, config.sensor_radius) == (1.0, 4.0)
    assert config.sensor_noise_std == 0.2
    assert config.max_move_distance == 1.0
    assert len(config.resources) == 24
    assert {resource.energy for resource in config.resources} == {25.0}
    assert len(config.hazards) == 8
    assert len({(resource.x, resource.y) for resource in config.resources}) == 24


def test_zero_gain_forage_is_not_counted_as_consumption():
    """A forage that moves no energy consumed no resource."""
    from viability_agi.environment import Resource as EnvResource

    config = small_config(
        initial_energy=100.0,
        passive_energy_cost=0.0,
        resources=(EnvResource("food", 1.0, 1.0, energy=10.0),),
    )
    env = ViabilityEnv(config)
    env.reset()

    result = env.step(Action.forage())

    assert result.info["energy_gained"] == pytest.approx(0.0)
    assert result.info["consumed_resource_id"] is None
    assert env.resource_remaining("food") == pytest.approx(10.0)


def test_observation_noise_does_not_depend_on_how_many_entities_are_visible():
    """Two agents that see different entity counts must agree on shared entities."""
    from viability_agi.environment import Hazard as EnvHazard
    from viability_agi.environment import ObservedEntity as EnvObserved

    shared_food = Resource("food", 2.0, 1.0, energy=10.0)
    extra_food = Resource("food-2", 1.5, 1.5, energy=10.0)
    lonely = ViabilityEnv(
        small_config(resources=(shared_food,), sensor_noise_std=0.5)
    ).reset()
    crowded = ViabilityEnv(
        small_config(
            resources=(shared_food, extra_food),
            hazards=(EnvHazard("hot", 3.0, 1.0),),
            sensor_noise_std=0.5,
        )
    ).reset()

    shared_in_lonely = next(item for item in lonely.visible_resources if item.entity_id == "food")
    shared_in_crowded = next(item for item in crowded.visible_resources if item.entity_id == "food")

    assert (shared_in_lonely.x, shared_in_lonely.y) == pytest.approx(
        (shared_in_crowded.x, shared_in_crowded.y)
    )
    assert isinstance(shared_in_lonely, EnvObserved)
