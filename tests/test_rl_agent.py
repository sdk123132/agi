import json

import pytest

from viability_agi.environment import Action, ActionType, Observation, ObservedEntity, ViabilityEnv
from viability_agi.episode import (
    REWARD_ALIVE,
    REWARD_DEATH,
    make_world,
    run_episode,
    step_reward,
)
from viability_agi.event_log import JsonlEventLog
from viability_agi.rl_agent import (
    ENERGY_BUCKETS,
    INTEGRITY_BUCKETS,
    TRAIN_SEED_OFFSET,
    QLearningController,
    encode_state,
    optimistic_initial_q,
    train_q_learning,
)


def observation(
    position=(5.0, 5.0), energy=50.0, integrity=60.0, resources=(), hazards=(), step=0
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


def qlearning(**overrides):
    values = dict(
        max_energy=100.0,
        max_move=1.0,
        interaction_radius=1.0,
        sensor_radius=4.0,
        epsilon=0.0,
        seed=0,
    )
    values.update(overrides)
    return QLearningController(**values)


class FakeResult:
    def __init__(self, observation_, energy_gained):
        self.observation = observation_
        self.info = {"energy_gained": energy_gained, "consumed_resource_id": None}


def test_encode_state_is_hashable_and_bounded():
    state = encode_state(
        observation(
            resources=(ObservedEntity("food", "resource", 7.0, 5.0, 10.0),),
            hazards=(ObservedEntity("hot", "hazard", 6.0, 5.0),),
        ),
        max_energy=100.0,
        interaction_radius=1.0,
        sensor_radius=4.0,
        flee_radius=2.0,
    )
    energy_bucket, integrity_bucket, food_code, hazard_code, threatens = state

    assert state == encode_state(
        observation(
            resources=(ObservedEntity("food", "resource", 7.0, 5.0, 10.0),),
            hazards=(ObservedEntity("hot", "hazard", 6.0, 5.0),),
        ),
        100.0, 1.0, 4.0, 2.0,
    )
    assert state != encode_state(observation(), 100.0, 1.0, 4.0, 2.0)
    assert len({state, encode_state(observation(), 100.0, 1.0, 4.0, 2.0)}) == 2
    assert 0 <= energy_bucket < ENERGY_BUCKETS
    assert 0 <= integrity_bucket < INTEGRITY_BUCKETS
    assert food_code != 0 and hazard_code != 0
    assert threatens == 1


def test_encode_state_distinguishes_food_directions():
    east = encode_state(
        observation(resources=(ObservedEntity("f", "resource", 7.0, 5.0, 1.0),)),
        100.0, 1.0, 4.0, 2.0,
    )
    west = encode_state(
        observation(resources=(ObservedEntity("f", "resource", 3.0, 5.0, 1.0),)),
        100.0, 1.0, 4.0, 2.0,
    )

    assert east[2] != west[2]


def test_encode_state_reports_absent_entities_as_zero():
    state = encode_state(observation(), 100.0, 1.0, 4.0, 2.0)

    assert state[2:5] == (0, 0, 0)


def test_learn_updates_only_the_taken_action():
    agent = qlearning()
    taken = agent._actions.index(agent.act(observation()))

    agent.learn(observation(), agent._actions[taken], 5.0, observation(), done=True)

    state = agent._encode(observation())
    assert agent.q[(state, taken)] == pytest.approx(5.0 * 0.2)
    assert all(
        (state, index) not in agent.q for index in range(len(agent._actions)) if index != taken
    )


def test_learner_solves_a_one_step_bandit():
    """The update rule itself must work before any world result is trusted."""
    agent = qlearning(alpha=0.5, gamma=0.0)
    for _ in range(200):
        action = agent.act(observation())
        agent.learn(
            observation(), action, 1.0 if action.kind is ActionType.FORAGE else 0.0,
            observation(), done=False,
        )
    agent.freeze()

    assert {agent.act(observation()).kind for _ in range(10)} == {ActionType.FORAGE}


def test_freeze_stops_further_learning_and_exploration():
    agent = qlearning(alpha=0.5)
    action = agent.act(observation())
    agent.freeze()
    agent.learn(observation(), action, 10.0, observation(), done=False)

    assert agent.q == {}
    assert agent.epsilon == 0.0
    with pytest.raises(RuntimeError, match="frozen"):
        agent.epsilon = 0.5


def test_optimistic_initial_q_exceeds_the_value_of_never_dying():
    assert optimistic_initial_q(0.95) == pytest.approx(25.0)
    assert optimistic_initial_q(0.95) > 1.0 / (1.0 - 0.95)


def test_training_uses_worlds_disjoint_from_evaluation(monkeypatch):
    from viability_agi import rl_agent

    used: list[int] = []
    real_make_world = rl_agent.make_world

    def spy(seed: int):
        used.append(seed)
        return real_make_world(seed)

    monkeypatch.setattr(rl_agent, "make_world", spy)
    train_q_learning(episodes=3, horizon=5)

    assert len(used) >= 3, "training must build worlds"
    assert set(used) & set(range(10)) == set()


def test_frozen_policy_does_not_learn_during_evaluation():
    agent, _ = train_q_learning(episodes=2, horizon=10, seed=3)
    before = dict(agent.q)

    run_episode(ViabilityEnv(make_world(0)), agent, horizon=20)

    assert agent.q == before
    assert agent.epsilon == 0.0


def test_training_is_reproducible_for_a_fixed_seed():
    first, first_report = train_q_learning(episodes=3, horizon=15, seed=5)
    second, second_report = train_q_learning(episodes=3, horizon=15, seed=5)

    assert first.q == second.q
    assert first_report.to_dict() == second_report.to_dict()
    assert first_report.steps > 0


def test_training_report_records_the_budget_and_epsilon():
    _, report = train_q_learning(episodes=2, horizon=10)

    assert report.episodes == 2
    assert report.horizon == 10
    assert 0.0 < report.last_epsilon <= 1.0
    assert json.dumps(report.to_dict()) is not None


def test_step_reward_orders_food_above_damage_above_death():
    healthy = step_reward(observation(), FakeResult(observation(energy=60.0), 20.0), False)
    hurt = step_reward(observation(), FakeResult(observation(integrity=48.0), 0.0), False)
    dead = step_reward(observation(), FakeResult(observation(energy=0.0), 0.0), True)

    assert healthy > hurt > dead
    assert dead == pytest.approx(REWARD_ALIVE + REWARD_DEATH)


def test_episode_result_carries_the_reward_and_a_verifiable_log(tmp_path):
    log = JsonlEventLog(tmp_path / "q.jsonl")

    result = run_episode(ViabilityEnv(make_world(0)), qlearning(), horizon=20, log=log)

    records = log.read()
    logged_reward = sum(record["payload"].get("reward", 0.0) for record in records)

    assert result.controller == "qlearning"
    assert result.total_reward == pytest.approx(logged_reward)
    assert all("reward" in record["payload"] for record in records if record["event_type"] == "step")
    assert log.verify()
    assert json.loads(json.dumps(result.to_dict()))["horizon"] == 20


def test_reward_breakdown_reconstructs_the_total():
    """The total must be explainable by its four registered parts."""
    result = run_episode(ViabilityEnv(make_world(1)), qlearning(), horizon=60)

    breakdown = result.reward_breakdown
    assert set(breakdown) == {"alive", "food", "damage", "death"}
    assert sum(breakdown.values()) == pytest.approx(result.total_reward)
    assert breakdown["alive"] == pytest.approx(REWARD_ALIVE * result.steps)
    assert breakdown["food"] == pytest.approx(0.1 * result.energy_gained)
    assert breakdown["death"] == pytest.approx(0.0 if result.survived else -20.0)


def test_move_actions_are_finite_full_length_steps():
    agent = qlearning(max_move=1.0)
    moves = [action for action in agent._actions if action.kind is ActionType.MOVE]

    assert len(moves) == 8
    for action in moves:
        assert isinstance(action, Action)
        assert (action.dx ** 2 + action.dy ** 2) ** 0.5 == pytest.approx(1.0)
