"""Ordinary world-model plus planner baseline (baseline C).

It learns what its own actions do and then plans with that model, but it has
no homeostatic organisation and no continued self-revision: the model is fitted
to observed transitions and frozen for evaluation, exactly like baseline B.

Three limits are deliberate and reported with the results:

* the state key is the same discretisation baseline B uses, so the model is
  Markov only in that coarse abstraction, and it does **not** contain the
  agent's own displacement — in a region where nothing is visible, moving
  leaves the abstract state unchanged, every action is predicted equal, and the
  planner has nothing to plan toward (see ``docs/04`` §5.2);
* prediction is the most likely observed successor, not a distribution, so a
  rare-but-lethal branch is invisible to the planner;
* planning is depth-limited expectimax over the learned model, so the value of
  anything past the horizon is treated as zero.

What the model is fitted on is part of the baseline definition: ``collector``
selects the behaviour policy that drives data collection, and it is *not* the
planner by default, because a planner that starves after ~30 steps never
observes a complete "see food → approach → eat" chain and the resulting model
cannot be repaired by planning harder.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
import statistics

from .agents import Controller, ReflexController
from .environment import Action, ActionType, Observation, ViabilityEnv
from .episode import REWARD_DEATH, make_world, run_episode
from .rl_agent import SECTOR_COUNT, State, encode_state

# Baseline B trains on 1000+, so C uses a disjoint band.
TRAIN_SEED_OFFSET = 100_000
COLLECTORS = ("uniform", "reflex", "planner")
# A foreign behaviour policy's move is accepted as one of our eight unit moves
# if it is at least this fraction of a full step and lands in the same sector.
MOVE_LENGTH_TOLERANCE = 0.9


@dataclass
class _Stats:
    total: float = 0.0
    count: int = 0

    @property
    def mean(self) -> float:
        return self.total / self.count if self.count else 0.0


class TabularWorldModel:
    """Action-conditioned model: most likely successor, mean reward, death rate."""

    def __init__(self) -> None:
        self.transitions: dict[tuple[State, int], dict[State, int]] = {}
        self.rewards: dict[tuple[State, int], _Stats] = {}
        self.deaths: dict[tuple[State, int], _Stats] = {}
        self.action_priors: dict[int, _Stats] = {}

    def update(
        self, state: State, index: int, reward: float, next_state: State, done: bool
    ) -> None:
        """Fit one observed transition.

        The terminal penalty is stripped out of the reward statistics and kept
        separately as a death rate. Mixing them would let a single dying step
        drag a pair's mean reward to about -19, and a planner reading that mean
        concludes the whole neighbourhood is lethal exactly where it is already
        dying.
        """
        key = (state, index)
        alive_reward = reward - (REWARD_DEATH if done else 0.0)
        successors = self.transitions.setdefault(key, {})
        successors[next_state] = successors.get(next_state, 0) + 1
        reward_stats = self.rewards.setdefault(key, _Stats())
        reward_stats.total += alive_reward
        reward_stats.count += 1
        death_stats = self.deaths.setdefault(key, _Stats())
        death_stats.total += 1.0 if done else 0.0
        death_stats.count += 1
        prior = self.action_priors.setdefault(index, _Stats())
        prior.total += alive_reward
        prior.count += 1

    def predict_next(self, state: State, index: int) -> State | None:
        successors = self.transitions.get((state, index))
        if not successors:
            return None
        return max(successors.items(), key=lambda item: item[1])[0]

    def predict_reward(self, state: State, index: int) -> float:
        """Mean non-terminal reward, falling back to this action's marginal mean.

        Falls back at all because scoring an unseen pair as 0 while every seen
        pair is worth about +1 makes the planner treat "something new" as
        "something bad"; it then confines itself to the handful of pairs it has
        already tried.
        """
        stats = self.rewards.get((state, index))
        if stats is not None:
            return stats.mean
        prior = self.action_priors.get(index)
        return prior.mean if prior is not None else 0.0

    def predict_death(self, state: State, index: int) -> float:
        stats = self.deaths.get((state, index))
        return stats.mean if stats is not None else 0.0

    @property
    def visited_pairs(self) -> int:
        return len(self.transitions)


class WorldModelPlanner:
    """Baseline C: depth-limited plan search over a learned model."""

    name = "planning"
    version = "0.2"

    def __init__(
        self,
        max_energy: float,
        max_move: float,
        interaction_radius: float,
        sensor_radius: float,
        depth: int = 3,
        gamma: float = 0.95,
        epsilon: float = 0.0,
        seed: int = 0,
        max_integrity: float = 100.0,
    ):
        if depth < 1:
            raise ValueError("planning depth must be at least 1")
        self._max_energy = max_energy
        self._max_integrity = max_integrity
        self._interaction_radius = interaction_radius
        self._sensor_radius = sensor_radius
        self._flee_radius = interaction_radius + max_move
        self._depth = depth
        self._gamma = gamma
        self._epsilon = epsilon
        self._seed = seed
        self._rng = random.Random(seed)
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
        self._direction_lookup: dict[int, int] = {}
        # Sector 0 here points along +x, which is a different numbering from the
        # one ``rl_agent.encode_state`` uses for the perceived food direction.
        # The two are independent: one labels an action for the model key, the
        # other labels a perception for the state key, and each only has to be
        # internally consistent with the code that reads it.
        for action_index, action in enumerate(self._actions):
            if action.kind is not ActionType.MOVE:
                continue
            unit = int(round(math.atan2(action.dy, action.dx) / (math.pi / 4))) % SECTOR_COUNT
            self._direction_lookup[unit] = action_index
        self._max_move = max_move
        self.model = TabularWorldModel()
        self._pending: tuple[State, int] | None = None
        self._learning_enabled = True
        self._memo: dict[tuple[State, int], float] = {}
        self.planned_steps = 0
        self.dropped_transitions = 0
        self.last_prediction: dict[str, object] | None = None

    @property
    def epsilon(self) -> float:
        return self._epsilon

    @epsilon.setter
    def epsilon(self, value: float) -> None:
        if not 0.0 <= value <= 1.0:
            raise ValueError("epsilon must be within [0, 1]")
        if not self._learning_enabled and value > 0.0:
            raise RuntimeError("cannot re-enable exploration on a frozen policy")
        self._epsilon = value

    def freeze(self) -> None:
        self._epsilon = 0.0
        self._learning_enabled = False
        self._pending = None

    def reset(self) -> None:
        self._pending = None
        self.last_prediction = None
        self._memo.clear()

    def act(self, observation: Observation) -> Action:
        state = self._encode(observation)
        if self._epsilon > 0.0 and self._rng.random() < self._epsilon:
            index = self._rng.randrange(len(self._actions))
        else:
            index = self._plan(state)
        self._pending = (state, index)
        self.last_prediction = self._describe_prediction(state, index)
        return self._actions[index]

    def learn(
        self,
        previous: Observation,
        action: Action,
        reward: float,
        observation: Observation,
        done: bool,
    ) -> None:
        if not self._learning_enabled or self._pending is None:
            return
        state, index = self._pending
        self.model.update(state, index, reward, self._encode(observation), done)
        self._pending = None

    def observe_transition(
        self,
        previous: Observation,
        action: Action,
        reward: float,
        observation: Observation,
        done: bool,
    ) -> None:
        """Fit a transition produced by another behaviour policy.

        A collector's action is mapped onto this planner's action set: an exact
        match, or — for a foreign controller that moves with continuous
        displacements — the unit move in the same 45-degree sector provided it is
        a near-full step. Anything else is dropped and counted, because silently
        discarding it would leave the model with no movement dynamics at all
        while still looking trained.
        """
        index = self._action_index(action)
        if index is None:
            self.dropped_transitions += 1
            return
        self.model.update(
            self._encode(previous),
            index,
            reward,
            self._encode(observation),
            done,
        )

    def _action_index(self, action: Action) -> int | None:
        for index, candidate in enumerate(self._actions):
            if candidate == action:
                return index
        if action.kind is not ActionType.MOVE:
            return None
        if math.hypot(action.dx, action.dy) < MOVE_LENGTH_TOLERANCE * self._max_move:
            return None
        unit = int(round(math.atan2(action.dy, action.dx) / (math.pi / 4))) % SECTOR_COUNT
        return self._direction_lookup.get(unit)

    def _describe_prediction(self, state: State, index: int) -> dict[str, object]:
        next_state = self.model.predict_next(state, index)
        return {
            "model_version": self.version,
            "next_state": list(next_state) if next_state is not None else None,
            "reward": round(self.model.predict_reward(state, index), 6),
            "death_probability": round(self.model.predict_death(state, index), 6),
        }

    def _encode(self, observation: Observation) -> State:
        return encode_state(
            observation,
            self._max_energy,
            self._interaction_radius,
            self._sensor_radius,
            self._flee_radius,
            max_integrity=self._max_integrity,
        )

    def _plan(self, state: State) -> int:
        self.planned_steps += 1
        self._memo.clear()
        best_value = None
        best_indices: list[int] = []
        for index in range(len(self._actions)):
            value = self._action_value(state, index, self._depth)
            if best_value is None or value > best_value:
                best_value, best_indices = value, [index]
            elif value == best_value:
                best_indices.append(index)
        return best_indices[0] if len(best_indices) == 1 else self._rng.choice(best_indices)

    def _action_value(self, state: State, index: int, depth: int) -> float:
        reward = self.model.predict_reward(state, index)
        death = self.model.predict_death(state, index)
        if depth <= 1:
            return reward + self._gamma * death * REWARD_DEATH
        next_state = self.model.predict_next(state, index)
        future = 0.0 if next_state is None else self._state_value(next_state, depth - 1)
        return reward + self._gamma * ((1.0 - death) * future + death * REWARD_DEATH)

    def _state_value(self, state: State, depth: int) -> float:
        key = (state, depth)
        cached = self._memo.get(key)
        if cached is not None:
            return cached
        value = max(self._action_value(state, index, depth) for index in range(len(self._actions)))
        self._memo[key] = value
        return value


class _CollectorAdapter:
    """Runs a behaviour policy and feeds the transitions it produces into a model."""

    version = "0.1"

    def __init__(self, behaviour: Controller, planner: WorldModelPlanner):
        self.name = f"collector:{behaviour.name}"
        self._behaviour = behaviour
        self._planner = planner

    def reset(self) -> None:
        reset = getattr(self._behaviour, "reset", None)
        if reset is not None:
            reset()

    def act(self, observation: Observation) -> Action:
        return self._behaviour.act(observation)

    def learn(
        self,
        previous: Observation,
        action: Action,
        reward: float,
        observation: Observation,
        done: bool,
    ) -> None:
        self._planner.observe_transition(previous, action, reward, observation, done)


class _UniformCollector:
    """Uniform random behaviour over the planner's own action set.

    Sampling from the planner's action set rather than from the environment's
    action interface is what makes every collected transition usable: a foreign
    controller's continuous displacement is a different action, so matching it
    onto the planner's ten actions is lossy or impossible. This is the standard
    random warm-up of model-based RL, and it contains no task knowledge.
    """

    name = "collector:uniform"
    version = "0.1"

    def __init__(self, planner: WorldModelPlanner, seed: int):
        self._planner = planner
        self._seed = seed
        self._rng = random.Random(seed)

    def reset(self) -> None:
        self._rng = random.Random(self._seed)

    def act(self, observation: Observation) -> Action:
        return self._planner._actions[self._rng.randrange(len(self._planner._actions))]

    def learn(
        self,
        previous: Observation,
        action: Action,
        reward: float,
        observation: Observation,
        done: bool,
    ) -> None:
        self._planner.observe_transition(previous, action, reward, observation, done)


@dataclass(frozen=True)
class TrainingReport:
    episodes: int
    horizon: int
    steps: int
    depth: int
    collector: str
    mean_reward: float
    mean_episode_steps: float
    early_mean_steps: float
    late_mean_steps: float
    visited_state_actions: int
    planned_steps: int
    dropped_transitions: int
    last_epsilon: float
    train_seed_offset: int = TRAIN_SEED_OFFSET

    def to_dict(self) -> dict[str, float | int | str]:
        return {
            "episodes": self.episodes,
            "horizon": self.horizon,
            "steps": self.steps,
            "depth": self.depth,
            "collector": self.collector,
            "mean_reward": round(self.mean_reward, 3),
            "mean_episode_steps": round(self.mean_episode_steps, 3),
            "early_mean_steps": round(self.early_mean_steps, 3),
            "late_mean_steps": round(self.late_mean_steps, 3),
            "visited_state_actions": self.visited_state_actions,
            "planned_steps": self.planned_steps,
            "dropped_transitions": self.dropped_transitions,
            "last_epsilon": round(self.last_epsilon, 3),
            "train_seed_offset": self.train_seed_offset,
        }


def build_collector(name: str, planner: WorldModelPlanner, config) -> Controller:
    if name == "uniform":
        return _UniformCollector(planner, seed=config.seed)
    if name == "reflex":
        return _CollectorAdapter(
            ReflexController(
                max_move=config.max_move_distance,
                interaction_radius=config.interaction_radius,
            ),
            planner,
        )
    raise ValueError(f"unknown collector: {name}")


def train_world_model(
    episodes: int,
    horizon: int,
    seed: int = 0,
    depth: int = 3,
    collector: str = "uniform",
    epsilon_start: float = 1.0,
    epsilon_end: float = 0.05,
) -> tuple[WorldModelPlanner, TrainingReport]:
    """Fit the model on training worlds, then freeze it for evaluation.

    ``collector = "planner"`` reproduces the original self-exploration protocol
    (the planner that will be evaluated also collects its own data). It stays
    available for comparison because the difference between the two protocols is
    the whole point of ``docs/05``: a planner that starves after 30 steps can
    only ever fit a model of the first 30 steps.
    """
    if episodes <= 0:
        raise ValueError("episodes must be positive")
    if collector not in COLLECTORS:
        raise ValueError(f"collector must be one of {COLLECTORS}")
    template = make_world(TRAIN_SEED_OFFSET)
    planner = WorldModelPlanner(
        max_energy=template.max_energy,
        max_move=template.max_move_distance,
        interaction_radius=template.interaction_radius,
        sensor_radius=template.sensor_radius,
        depth=depth,
        epsilon=epsilon_start if collector == "planner" else 0.0,
        seed=seed,
        max_integrity=template.max_integrity,
    )
    results = []
    for episode in range(episodes):
        config = make_world(TRAIN_SEED_OFFSET + episode)
        if collector == "planner":
            fraction = episode / max(1, episodes - 1)
            planner.epsilon = epsilon_start + (epsilon_end - epsilon_start) * fraction
            behaviour: Controller = planner
        else:
            behaviour = build_collector(collector, planner, config)
        results.append(run_episode(ViabilityEnv(config), behaviour, horizon))
    last_epsilon = planner.epsilon
    planner.freeze()
    window = max(1, episodes // 4)
    return planner, TrainingReport(
        episodes=episodes,
        horizon=horizon,
        steps=sum(result.steps for result in results),
        depth=depth,
        collector=collector,
        mean_reward=statistics.fmean(result.total_reward for result in results),
        mean_episode_steps=statistics.fmean(result.steps for result in results),
        early_mean_steps=statistics.fmean(result.steps for result in results[:window]),
        late_mean_steps=statistics.fmean(result.steps for result in results[-window:]),
        visited_state_actions=planner.model.visited_pairs,
        planned_steps=planner.planned_steps,
        dropped_transitions=planner.dropped_transitions,
        last_epsilon=last_epsilon,
    )
