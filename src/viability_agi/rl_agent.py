"""Model-free tabular Q-learning baseline (baseline B).

It sees exactly what every other controller sees (its own observation, nothing
from the environment internals) and is paid an explicit external reward, which
is precisely what separates it from the no-learning homeostatic reflex
controller. The observation is discretised because a table needs keys; the
resulting state abstraction and the 8-direction move set are the handicap this
baseline pays for being tabular, and both are reported with the results.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
import statistics

from .environment import Action, Observation, ObservedEntity, ViabilityEnv
from .episode import make_world, run_episode

# Training worlds use seeds far away from the evaluation seeds so that no
# evaluation world is ever seen during training.
TRAIN_SEED_OFFSET = 1000

SECTOR_COUNT = 8
ENERGY_BUCKETS = 5
INTEGRITY_BUCKETS = 3
FOOD_BANDS = 3
NO_ENTITY = 0

State = tuple[int, int, int, int, int]


def _sector(origin: tuple[float, float], point: tuple[float, float]) -> int:
    """Nearest 45-degree sector, on the same grid the action set moves along.

    Rounded rather than floored: a floored sector is offset by half a sector
    from the eight move directions, so "food is in sector k" would not mean
    "action k moves toward it", and a resource sitting near a bucket boundary
    would flip sectors between steps as sensor noise moved it by a few
    centimetres. Sector 0 points along +x.
    """
    angle = math.atan2(point[1] - origin[1], point[0] - origin[0])
    return int(round(angle / (2.0 * math.pi / SECTOR_COUNT))) % SECTOR_COUNT


def _nearest(
    entities: tuple[ObservedEntity, ...], origin: tuple[float, float]
) -> tuple[ObservedEntity, float] | None:
    if not entities:
        return None
    return min(
        (
            (entity, math.hypot(entity.x - origin[0], entity.y - origin[1]))
            for entity in entities
        ),
        key=lambda item: item[1],
    )


def encode_state(
    observation: Observation,
    max_energy: float,
    interaction_radius: float,
    sensor_radius: float,
    flee_radius: float,
    max_integrity: float = 100.0,
) -> State:
    """Map one observation to a hashable state key.

    Energy and integrity are bucketed; the nearest visible resource contributes
    a compass sector plus a coarse distance band; the nearest visible hazard
    contributes a sector and a boolean "would damage me next step" flag.
    """
    energy_bucket = min(
        ENERGY_BUCKETS - 1, int(observation.energy / (max_energy / ENERGY_BUCKETS))
    )
    integrity_bucket = min(
        INTEGRITY_BUCKETS - 1,
        int(observation.integrity / (max_integrity / INTEGRITY_BUCKETS)),
    )

    resource = _nearest(observation.visible_resources, observation.position)
    if resource is None:
        food_code = NO_ENTITY
    else:
        entity, distance = resource
        band = 0 if distance <= interaction_radius else (1 if distance <= 0.5 * sensor_radius else 2)
        food_code = 1 + _sector(observation.position, (entity.x, entity.y)) * FOOD_BANDS + band

    hazard = _nearest(observation.visible_hazards, observation.position)
    if hazard is None:
        hazard_code = NO_ENTITY
        threatens = 0
    else:
        entity, distance = hazard
        hazard_code = 1 + _sector(observation.position, (entity.x, entity.y))
        threatens = int(distance <= flee_radius)

    return (energy_bucket, integrity_bucket, food_code, hazard_code, threatens)


class QLearningController:
    """Tabular Q-learning over the discretised observation.

    ``epsilon`` drives exploration during training; ``freeze`` turns the agent
    into a pure greedy policy so the evaluation measures a fixed policy and not
    continuing online learning.
    """

    name = "qlearning"
    version = "0.2"

    def __init__(
        self,
        max_energy: float,
        max_move: float,
        interaction_radius: float,
        sensor_radius: float,
        alpha: float = 0.2,
        gamma: float = 0.95,
        epsilon: float = 0.0,
        initial_q: float = 0.0,
        seed: int = 0,
        max_integrity: float = 100.0,
    ):
        self._max_energy = max_energy
        self._max_integrity = max_integrity
        self._interaction_radius = interaction_radius
        self._sensor_radius = sensor_radius
        self._flee_radius = interaction_radius + max_move
        self._alpha = alpha
        self._gamma = gamma
        self._epsilon = epsilon
        self._initial_q = initial_q
        self._rng = random.Random(seed)
        self._seed = seed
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
        self.q: dict[tuple[State, int], float] = {}
        self._pending: tuple[State, int] | None = None
        self._learning_enabled = True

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

    def act(self, observation: Observation) -> Action:
        state = self._encode(observation)
        if self._epsilon > 0.0 and self._rng.random() < self._epsilon:
            index = self._rng.randrange(len(self._actions))
        else:
            index = self._greedy_index(state)
        self._pending = (state, index)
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
        target = reward
        if not done:
            target += self._gamma * self._max_q(self._encode(observation))
        key = (state, index)
        current = self.q.get(key, self._initial_q)
        self.q[key] = current + self._alpha * (target - current)
        self._pending = None

    def _encode(self, observation: Observation) -> State:
        return encode_state(
            observation,
            self._max_energy,
            self._interaction_radius,
            self._sensor_radius,
            self._flee_radius,
            max_integrity=self._max_integrity,
        )

    def _q(self, state: State, index: int) -> float:
        return self.q.get((state, index), self._initial_q)

    def _greedy_index(self, state: State) -> int:
        """Best learned action; ties are broken at random.

        Deterministic tie-breaking on the lowest index makes an untrained agent
        march in one fixed direction for the whole episode, which starves it
        before it ever collects a transition worth learning from.
        """
        best_value = None
        best_indices: list[int] = []
        for index in range(len(self._actions)):
            value = self._q(state, index)
            if best_value is None or value > best_value:
                best_indices = [index]
                best_value = value
            elif value == best_value:
                best_indices.append(index)
        return best_indices[0] if len(best_indices) == 1 else self._rng.choice(best_indices)

    def _max_q(self, state: State) -> float:
        return max(self._q(state, index) for index in range(len(self._actions)))


@dataclass(frozen=True)
class TrainingReport:
    episodes: int
    horizon: int
    steps: int
    mean_reward: float
    mean_episode_steps: float
    early_mean_steps: float
    late_mean_steps: float
    states_visited: int
    last_epsilon: float
    initial_q: float = 0.0
    train_seed_offset: int = 0

    def to_dict(self) -> dict[str, float | int]:
        return {
            "episodes": self.episodes,
            "horizon": self.horizon,
            "steps": self.steps,
            "mean_reward": round(self.mean_reward, 3),
            "mean_episode_steps": round(self.mean_episode_steps, 3),
            "early_mean_steps": round(self.early_mean_steps, 3),
            "late_mean_steps": round(self.late_mean_steps, 3),
            "states_visited": self.states_visited,
            "last_epsilon": round(self.last_epsilon, 3),
            "initial_q": round(self.initial_q, 3),
            "train_seed_offset": self.train_seed_offset,
        }


def optimistic_initial_q(gamma: float, factor: float = 1.25) -> float:
    """Optimistic starting value scaled to the value of never dying.

    An optimistic table only explores if untried actions are worth more than
    tried ones. The scale that matters is ``1/(1-gamma)`` — the value of an
    endless life at +1 per step — so the optimisim has to be *above* it to be
    optimistic at all. The pilot sweep in docs/05 picked ``factor = 1.25``
    (Q₀ = 25 for gamma = 0.95) on training worlds only.

    The result is rounded because training is measurably sensitive to the last
    few bits: ``1.25/0.05`` in floating point is 24.999999999999996, and that
    difference alone changed a training run from 453 192 to 455 437 steps.
    """
    return round(factor / (1.0 - gamma), 6)


def train_q_learning(
    episodes: int,
    horizon: int,
    seed: int = 0,
    epsilon_start: float = 1.0,
    epsilon_end: float = 0.05,
    initial_q: float | None = None,
) -> tuple[QLearningController, TrainingReport]:
    """Train on training worlds, then freeze the policy for evaluation.

    ``initial_q`` is optimistic on purpose. The only reward that requires
    discovering something new is the forage reward, and an unbiased table
    almost never stumbles into it; optimism makes untried actions attractive so
    the agent systematically tries every action in every state instead of
    random-walking until its energy runs out. This is a standard tabular
    technique, not task knowledge, and it is reported with the results.
    """
    if episodes <= 0:
        raise ValueError("episodes must be positive")
    template = make_world(TRAIN_SEED_OFFSET)
    if initial_q is None:
        initial_q = optimistic_initial_q(0.95)
    agent = QLearningController(
        max_energy=template.max_energy,
        max_move=template.max_move_distance,
        interaction_radius=template.interaction_radius,
        sensor_radius=template.sensor_radius,
        epsilon=epsilon_start,
        initial_q=initial_q,
        seed=seed,
        max_integrity=template.max_integrity,
    )
    results = []
    for episode in range(episodes):
        fraction = episode / max(1, episodes - 1)
        agent.epsilon = epsilon_start + (epsilon_end - epsilon_start) * fraction
        config = make_world(TRAIN_SEED_OFFSET + episode)
        results.append(run_episode(ViabilityEnv(config), agent, horizon))
    last_epsilon = agent.epsilon
    agent.freeze()
    window = max(1, episodes // 4)
    return agent, TrainingReport(
        episodes=episodes,
        horizon=horizon,
        steps=sum(result.steps for result in results),
        mean_reward=statistics.fmean(result.total_reward for result in results),
        mean_episode_steps=statistics.fmean(result.steps for result in results),
        early_mean_steps=statistics.fmean(result.steps for result in results[:window]),
        late_mean_steps=statistics.fmean(result.steps for result in results[-window:]),
        states_visited=len({state for state, _ in agent.q}),
        last_epsilon=last_epsilon,
        initial_q=initial_q,
        train_seed_offset=TRAIN_SEED_OFFSET,
    )
