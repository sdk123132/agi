import pytest

from viability_agi.environment import ActionType, ViabilityEnv
from viability_agi.episode import REWARD_DEATH, make_world, run_episode
from viability_agi.world_model import (
    TRAIN_SEED_OFFSET,
    TabularWorldModel,
    WorldModelPlanner,
    train_world_model,
)


def planner(**overrides):
    values = dict(
        max_energy=100.0,
        max_move=1.0,
        interaction_radius=1.0,
        sensor_radius=4.0,
        depth=2,
        epsilon=0.0,
        seed=0,
    )
    values.update(overrides)
    return WorldModelPlanner(**values)


def indices_of(agent, kind):
    return [index for index, action in enumerate(agent._actions) if action.kind is kind]


def test_model_strips_the_terminal_penalty_from_reward_statistics():
    model = TabularWorldModel()
    state, nxt = (0, 0, 0, 0, 0), (1, 0, 0, 0, 0)

    model.update(state, 0, 1.0 + REWARD_DEATH, nxt, done=True)

    assert model.predict_reward(state, 0) == pytest.approx(1.0)
    assert model.predict_death(state, 0) == pytest.approx(1.0)


def test_model_predicts_the_most_likely_successor():
    model = TabularWorldModel()
    state = (0, 0, 0, 0, 0)
    common, rare = (1, 0, 0, 0, 0), (2, 0, 0, 0, 0)
    model.update(state, 0, 1.0, rare, False)
    model.update(state, 0, 1.0, common, False)
    model.update(state, 0, 1.0, common, False)

    assert model.predict_next(state, 0) == common


def test_unseen_pairs_fall_back_to_the_action_prior_then_to_zero():
    model = TabularWorldModel()
    seen, unseen = (0, 0, 0, 0, 0), (3, 0, 0, 0, 0)
    model.update(seen, 0, 4.0, seen, False)

    assert model.predict_reward(seen, 0) == pytest.approx(4.0)
    assert model.predict_reward(unseen, 0) == pytest.approx(4.0)
    assert model.predict_reward(unseen, 1) == pytest.approx(0.0)
    assert model.predict_next(unseen, 1) is None


def test_planner_prefers_the_action_with_the_better_predicted_future():
    agent = planner(depth=2)
    state, promising = (0, 0, 0, 0, 0), (1, 1, 1, 0, 0)
    approach = indices_of(agent, ActionType.MOVE)[0]
    harvest = indices_of(agent, ActionType.FORAGE)[0]
    agent.model.update(state, approach, 1.0, promising, False)
    agent.model.update(promising, harvest, 5.0, promising, False)

    assert agent._plan(state) == approach


def test_planner_avoids_an_action_predicted_to_kill_it():
    agent = planner(depth=2)
    state, doomed = (0, 0, 0, 0, 0), (2, 2, 2, 0, 0)
    move = indices_of(agent, ActionType.MOVE)[0]
    rest = indices_of(agent, ActionType.REST)[0]
    agent.model.update(state, move, 1.0, doomed, False)
    agent.model.update(doomed, rest, 1.0, doomed, True)

    assert agent._plan(state) != move


def test_planner_rejects_a_nonpositive_depth():
    with pytest.raises(ValueError, match="depth"):
        planner(depth=0)


def test_freeze_disables_model_updates_and_exploration():
    agent = planner(epsilon=1.0)
    observation = ViabilityEnv(make_world(0)).reset()
    action = agent.act(observation)
    agent.freeze()
    agent.learn(observation, action, 1.0, observation, False)

    assert agent.model.visited_pairs == 0
    assert agent.epsilon == 0.0


def test_planning_is_reproducible_for_a_fixed_seed():
    first, first_report = train_world_model(episodes=3, horizon=15, seed=4, depth=2)
    second, second_report = train_world_model(episodes=3, horizon=15, seed=4, depth=2)

    assert first.model.transitions == second.model.transitions
    assert first_report.to_dict() == second_report.to_dict()


def test_training_seeds_are_disjoint_from_baseline_b_and_evaluation(monkeypatch):
    from viability_agi import world_model as plan_module

    used: list[int] = []
    real_make_world = plan_module.make_world

    def spy(seed: int):
        used.append(seed)
        return real_make_world(seed)

    monkeypatch.setattr(plan_module, "make_world", spy)
    train_world_model(episodes=2, horizon=6, collector="uniform")

    from viability_agi.rl_agent import TRAIN_SEED_OFFSET as RL_TRAIN_SEED_OFFSET

    assert len(used) >= 2
    assert set(used) & set(range(10)) == set()
    assert not {seed for seed in used if seed >= RL_TRAIN_SEED_OFFSET and seed < RL_TRAIN_SEED_OFFSET + 8000}


def test_frozen_planner_does_not_update_its_model_during_evaluation():
    agent, _ = train_world_model(episodes=2, horizon=10, depth=2, collector="uniform")
    before = {key: dict(value) for key, value in agent.model.transitions.items()}

    run_episode(ViabilityEnv(make_world(0)), agent, horizon=20)

    assert agent.model.transitions == before
    assert agent.epsilon == 0.0


def test_registered_collector_is_not_the_planner_itself():
    """The baseline definition must not depend on the planner's own survival."""
    _, report = train_world_model(episodes=2, horizon=8, depth=2)

    assert report.collector == "uniform"
    assert report.planned_steps == 0  # a pure collector never plans


def test_planner_collector_is_available_for_the_ablation():
    _, report = train_world_model(episodes=2, horizon=8, depth=2, collector="planner")

    assert report.collector == "planner"
    assert report.planned_steps > 0


def test_uniform_collector_records_every_transition_including_moves():
    """Regression: exact action matching silently dropped every move transition."""
    from viability_agi.world_model import _UniformCollector

    planner = planner_instance()
    collector = _UniformCollector(planner, seed=1)
    observation = ViabilityEnv(make_world(0)).reset()

    for _ in range(80):
        action = collector.act(observation)
        collector.learn(observation, action, 1.0, observation, False)

    assert planner.dropped_transitions == 0
    assert accepted(planner) == 80
    move_indices = set(planner._direction_lookup.values())
    assert {index for (_, index) in planner.model.transitions} & move_indices


def test_foreign_move_is_matched_to_the_same_sector_or_dropped_and_counted():
    from viability_agi.world_model import _CollectorAdapter
    from viability_agi.agents import RandomController

    planner = planner_instance()
    adapter = _CollectorAdapter(RandomController(seed=3, max_move=1.0), planner)
    observation = ViabilityEnv(make_world(0)).reset()

    for _ in range(60):
        action = adapter.act(observation)
        adapter.learn(observation, action, 1.0, observation, False)

    assert planner.dropped_transitions + accepted(planner) == 60
    assert planner.dropped_transitions > 0  # SENSE has no counterpart in C's action set


def accepted(planner) -> int:
    return sum(
        sum(successors.values()) for successors in planner.model.transitions.values()
    )


def test_planner_records_its_prediction_for_the_event_log():
    agent = planner(depth=2)
    observation = ViabilityEnv(make_world(0)).reset()

    agent.act(observation)

    assert agent.last_prediction is not None
    assert set(agent.last_prediction) == {
        "model_version", "next_state", "reward", "death_probability"
    }


def planner_instance(**overrides):
    return planner(**overrides)


def test_trained_planner_records_trajectory_metrics():
    agent, report = train_world_model(episodes=2, horizon=12, depth=2)

    assert report.episodes == 2
    assert report.depth == 2
    assert report.steps > 0
    assert report.visited_state_actions > 0

    result = run_episode(ViabilityEnv(make_world(0)), agent, horizon=12)
    assert result.steps == 12
    assert result.action_counts["forage"] + result.action_counts["move"] > 0


def test_empty_region_makes_every_action_equivalent():
    """Documents baseline C's structural limit.

    The state key holds the agent's internal state and its nearest visible
    entities, but not its own displacement. In a region with nothing visible,
    moving therefore leaves the abstract state unchanged, the model predicts
    the same successor and reward for all ten actions, and the planner has no
    information to prefer any direction. This test pins that behaviour so a
    later "C suddenly got good" change cannot pass unnoticed.
    """
    agent = planner(depth=3)
    empty = (2, 1, 0, 0, 0)
    for index in range(len(agent._actions)):
        agent.model.update(empty, index, 1.0, empty, False)

    values = [agent._action_value(empty, index, 3) for index in range(len(agent._actions))]

    assert len(set(values)) == 1
    assert values[0] == pytest.approx(sum(0.95 ** step for step in range(3)))


def test_action_sector_numbering_is_internally_consistent_and_documented_as_separate():
    """The matcher's sector and the encoder's sector are different conventions.

    ``_direction_lookup`` maps an angle to an action index using
    ``round(theta / (pi/4)) % 8``; ``rl_agent._sector`` uses
    ``int((theta + pi) / (2*pi) * 8) % 8``. They are deliberately independent —
    one labels an action for the model key, the other labels a perception for
    the state key — but each must be self-consistent, and the offset between
    them must stay a constant so nobody silently "fixes" one to match the other.
    """
    import math

    from viability_agi.rl_agent import _sector

    agent = planner()
    offsets = set()
    for unit in range(8):
        angle = unit * math.pi / 4
        point = (math.cos(angle), math.sin(angle))
        assert agent._direction_lookup[unit] is not None
        action = agent._actions[agent._direction_lookup[unit]]
        assert math.hypot(action.dx - point[0], action.dy - point[1]) < 1e-9
        offsets.add((_sector((0.0, 0.0), point) - unit) % 8)

    assert len(offsets) == 1, f"sector conventions drifted: {offsets}"
