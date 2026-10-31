import pytest

from viability_agi.environment import (
    Action,
    ActionType,
    EnvironmentConfig,
    Hazard,
    Resource,
    ViabilityEnv,
)


def base_config(**overrides):
    values = dict(
        width=10.0,
        height=10.0,
        initial_position=(1.0, 1.0),
        initial_energy=50.0,
        max_energy=100.0,
        initial_integrity=80.0,
        max_integrity=100.0,
        passive_energy_cost=1.0,
        move_energy_cost=2.0,
        rest_energy_gain=3.0,
        forage_energy_gain=20.0,
        hazard_damage=10.0,
        interaction_radius=1.0,
        sensor_radius=3.0,
        sensor_noise_std=0.0,
        max_move_distance=1.0,
        resources=(),
        hazards=(),
        seed=7,
    )
    values.update(overrides)
    return EnvironmentConfig(**values)


def test_move_is_limited_and_charges_energy():
    env = ViabilityEnv(base_config())
    env.reset()

    result = env.step(Action.move(20.0, 0.0))

    assert result.observation.position == pytest.approx((2.0, 1.0))
    assert result.observation.energy == pytest.approx(47.0)
    assert result.observation.step == 1
    assert not result.done


def test_position_is_clamped_to_environment_boundary():
    env = ViabilityEnv(base_config(initial_position=(9.5, 1.0)))
    env.reset()

    result = env.step(Action.move(1.0, 0.0))

    assert result.observation.position == pytest.approx((10.0, 1.0))


def test_rest_recovers_energy_without_exceeding_maximum():
    env = ViabilityEnv(base_config(initial_energy=100.0))
    env.reset()

    result = env.step(Action.rest())

    assert result.observation.energy == pytest.approx(100.0)
    assert result.observation.position == pytest.approx((1.0, 1.0))


def test_forage_consumes_only_nearby_resource():
    near = Resource("near", 1.5, 1.0, energy=5.0)
    far = Resource("far", 8.0, 8.0, energy=20.0)
    env = ViabilityEnv(base_config(resources=(near, far), forage_energy_gain=20.0))
    env.reset()

    result = env.step(Action.forage())

    assert result.observation.energy == pytest.approx(54.0)
    assert result.info["consumed_resource_id"] == "near"
    assert env.resource_remaining("near") == pytest.approx(0.0)
    assert env.resource_remaining("far") == pytest.approx(20.0)


def test_depleted_resource_disappears_from_observation():
    resource = Resource("food", 1.0, 1.0, energy=5.0)
    env = ViabilityEnv(base_config(resources=(resource,)))
    env.reset()
    env.step(Action.forage())

    result = env.step(Action.sense())

    assert result.observation.visible_resources == ()


def test_hazard_damage_can_kill_agent_and_prevents_more_actions():
    hazard = Hazard("hot", 1.0, 1.0)
    env = ViabilityEnv(base_config(hazards=(hazard,), initial_integrity=10.0))
    env.reset()

    result = env.step(Action.rest())

    assert result.done
    assert not result.observation.alive
    assert result.observation.integrity == pytest.approx(0.0)
    with pytest.raises(RuntimeError, match="dead"):
        env.step(Action.rest())


def test_energy_depletion_kills_agent():
    env = ViabilityEnv(base_config(initial_energy=1.0))
    env.reset()

    result = env.step(Action.sense())

    assert result.done
    assert not result.observation.alive


def test_observation_excludes_entities_outside_sensor_radius():
    near = Resource("near", 2.0, 1.0, energy=5.0)
    far = Hazard("far", 8.0, 8.0)
    env = ViabilityEnv(base_config(resources=(near,), hazards=(far,)))

    observation = env.reset()

    assert [item.entity_id for item in observation.visible_resources] == ["near"]
    assert observation.visible_hazards == ()


def test_same_seed_and_actions_reproduce_noisy_observations():
    config = base_config(
        resources=(Resource("food", 2.0, 1.0, energy=5.0),),
        sensor_noise_std=0.5,
    )
    first = ViabilityEnv(config)
    second = ViabilityEnv(config)

    assert first.reset() == second.reset()
    assert first.step(Action.sense()) == second.step(Action.sense())
    assert first.reset() == second.reset()


def test_action_rejects_non_finite_movement():
    with pytest.raises(ValueError, match="finite"):
        Action.move(float("nan"), 0.0)


def test_action_type_is_exposed_for_controllers():
    assert Action.rest().kind is ActionType.REST
    assert Action.sense().kind is ActionType.SENSE
    assert Action.forage().kind is ActionType.FORAGE
    assert Action.move(0.1, 0.0).kind is ActionType.MOVE


def test_action_can_be_serialized_for_event_log():
    import json

    payload = Action.move(0.25, -0.5).to_dict()

    assert payload == {"kind": "move", "dx": 0.25, "dy": -0.5}
    assert json.loads(json.dumps(payload)) == payload


def test_config_rejects_invalid_survival_bounds():
    with pytest.raises(ValueError):
        base_config(initial_energy=101.0)
    with pytest.raises(ValueError):
        base_config(sensor_radius=-1.0)
