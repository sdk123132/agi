"""The frozen phase-0 world and a single-episode rollout with metrics."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import random

from .agents import Controller
from .environment import (
    Action,
    ActionType,
    EnvironmentConfig,
    Hazard,
    Observation,
    Resource,
    ViabilityEnv,
)
from .event_log import JsonlEventLog

WORLD_WIDTH = 20.0
WORLD_HEIGHT = 20.0
START_POSITION = (2.0, 2.0)
RESOURCE_COUNT = 24
RESOURCE_ENERGY = 25.0
HAZARD_COUNT = 8
PLACEMENT_MARGIN = 1.0
MIN_SEPARATION = 1.2
START_CLEAR_RADIUS = 4.0
PLACEMENT_ATTEMPTS = 200

# Bumped whenever the event payload layout changes, so a replay tool can refuse
# to guess what an older log meant.
EVENT_SCHEMA_VERSION = 1

# External task reward handed to learning baselines. The reflex and random
# controllers never read it: the point of baseline B is to be paid for outcomes
# explicitly, while baseline A is not. The death penalty stays smaller than the
# ~300 steps of "alive" reward a full episode pays, otherwise one early death
# swamps every Q value and the table learns nothing but fear.
REWARD_ALIVE = 1.0
REWARD_DAMAGE = -0.5
REWARD_ENERGY = 0.1
REWARD_DEATH = -20.0


def step_reward(previous: Observation, result, done: bool) -> float:
    """Reward for one transition, derived only from what the agent can observe."""
    integrity_lost = max(0.0, previous.integrity - result.observation.integrity)
    energy_gained = float(result.info["energy_gained"])
    return (
        REWARD_ALIVE
        + REWARD_DAMAGE * integrity_lost
        + REWARD_ENERGY * energy_gained
        + (REWARD_DEATH if done else 0.0)
    )


def _place(
    rng: random.Random,
    taken: list[tuple[float, float]],
    keep_away_from: tuple[float, float] | None = None,
    keep_away_radius: float = 0.0,
) -> tuple[float, float] | None:
    for _ in range(PLACEMENT_ATTEMPTS):
        point = (
            rng.uniform(PLACEMENT_MARGIN, WORLD_WIDTH - PLACEMENT_MARGIN),
            rng.uniform(PLACEMENT_MARGIN, WORLD_HEIGHT - PLACEMENT_MARGIN),
        )
        if any(math.dist(point, other) < MIN_SEPARATION for other in taken):
            continue
        if (
            keep_away_from is not None
            and math.dist(point, keep_away_from) < keep_away_radius
        ):
            continue
        taken.append(point)
        return point
    return None


def make_world(seed: int) -> EnvironmentConfig:
    """Build the frozen phase-0 world for one seed.

    Energy economy: a moving step costs ``move_energy_cost + passive_energy_cost``
    while resting costs only the passive part, and ``rest_energy_gain`` is zero.
    Food is therefore mandatory and standing still only delays starvation, so a
    long-lived agent has to find resources instead of camping in a safe corner.
    """
    rng = random.Random(10_000 + seed)
    taken: list[tuple[float, float]] = [START_POSITION]

    resources = []
    for index in range(RESOURCE_COUNT):
        point = _place(
            rng,
            taken,
            keep_away_from=START_POSITION,
            keep_away_radius=START_CLEAR_RADIUS,
        )
        if point is None:
            break
        resources.append(Resource(f"food-{index}", point[0], point[1], RESOURCE_ENERGY))

    hazards = []
    for index in range(HAZARD_COUNT):
        point = _place(
            rng,
            taken,
            keep_away_from=START_POSITION,
            keep_away_radius=START_CLEAR_RADIUS,
        )
        if point is None:
            break
        hazards.append(Hazard(f"hazard-{index}", point[0], point[1]))

    return EnvironmentConfig(
        width=WORLD_WIDTH,
        height=WORLD_HEIGHT,
        initial_position=START_POSITION,
        initial_energy=50.0,
        max_energy=100.0,
        initial_integrity=60.0,
        max_integrity=100.0,
        passive_energy_cost=1.0,
        move_energy_cost=1.5,
        rest_energy_gain=0.0,
        forage_energy_gain=RESOURCE_ENERGY,
        hazard_damage=12.0,
        interaction_radius=1.0,
        sensor_radius=4.0,
        sensor_noise_std=0.2,
        max_move_distance=1.0,
        resources=tuple(resources),
        hazards=tuple(hazards),
        seed=seed,
    )


@dataclass(frozen=True)
class EpisodeResult:
    controller: str
    seed: int
    horizon: int
    steps: int
    survived: bool
    energy: float
    integrity: float
    resources_consumed: int
    energy_gained: float
    damage_taken: float
    distance_travelled: float
    total_reward: float
    reward_breakdown: dict[str, float]
    action_counts: dict[str, int]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def run_episode(
    env: ViabilityEnv,
    controller: Controller,
    horizon: int,
    log: JsonlEventLog | None = None,
    perturbation: str | None = None,
    transition_observer=None,
    family_json: str | None = None,
    family_digest: str | None = None,
    family_id: str | None = None,
) -> EpisodeResult:
    """Run one episode for at most ``horizon`` environment steps.

    ``perturbation`` is recorded in the ``reset`` event when the episode is
    evaluated under a registered perturbation family (``docs/09``). It is *not*
    part of the world: the world is ``make_world(seed)`` and the family is the
    evaluation condition derived from it, so the pair ``(world_seed,
    perturbation)`` is everything a replay needs to rebuild the episode. Logs
    written before this field existed simply omit the key and replay against the
    clean world, which is what they were recorded on.

    ``family_json``/``family_digest``/``family_id`` are the H2 family triple
    (``docs/34`` §2.2-6): when the episode runs on a generated
    ``generate_world(family, seed)`` world, the caller passes the registered
    canonical family JSON, its registered digest, and the family id, and the
    ``reset`` payload records all three so replay rebuilds the world from
    ``(family_json, family_digest, world_seed)`` instead of ``make_world``.
    The fields are written together or not at all — an episode that leaves any
    of them unset records none of them, and a default call produces an event
    stream byte-identical to the registered behaviour.
    """
    if transition_observer is not None and log is None:
        raise ValueError("shadow observation requires an episode source log")
    reset = getattr(controller, "reset", None)
    if reset is not None:
        reset()
    observation = env.reset()
    if log is not None:
        payload: dict[str, object] = {
            "schema_version": EVENT_SCHEMA_VERSION,
            "controller": controller.name,
            "policy_version": getattr(controller, "version", "unknown"),
            "world_seed": env.config.seed,
            "observation": asdict(observation),
        }
        if perturbation is not None:
            payload["perturbation"] = perturbation
        if (
            family_json is not None
            and family_digest is not None
            and family_id is not None
        ):
            # H2 family condition (docs/34 §2.2-6): the reset payload names the
            # registered world distribution the seed was drawn from. All three
            # fields or none: a partial triple would leave replay guessing which
            # world the log meant.
            payload["family_json"] = family_json
            payload["family_digest"] = family_digest
            payload["family_id"] = family_id
        reset_record = log.append("reset", 0, payload)
        if transition_observer is not None:
            transition_observer.on_reset(
                controller=controller,
                observation=observation,
                world_seed=env.config.seed,
                segment_index=0,
                step_in_life=0,
                source_record=reset_record,
            )

    counts = {kind.value: 0 for kind in ActionType}
    resources_consumed = 0
    energy_gained = 0.0
    damage_taken = 0.0
    distance = 0.0
    total_reward = 0.0
    steps = 0
    survived = bool(observation.alive)
    learn = getattr(controller, "learn", None)

    while steps < horizon and survived:
        action = controller.act(observation)
        result = env.step(action)
        steps += 1
        counts[action.kind.value] += 1
        distance += math.dist(observation.position, result.observation.position)
        damage_taken += max(0.0, observation.integrity - result.observation.integrity)
        energy_gained += float(result.info["energy_gained"])
        if result.info["consumed_resource_id"] is not None:
            resources_consumed += 1
        reward = step_reward(observation, result, result.done)
        total_reward += reward
        if learn is not None:
            learn(observation, action, reward, result.observation, result.done)
        if log is not None:
            payload = {
                "controller": controller.name,
                "action": action.to_dict(),
                "observation": asdict(result.observation),
                "done": result.done,
                "reward": reward,
                "info": result.info,
            }
            prediction = getattr(controller, "last_prediction", None)
            if prediction is not None:
                payload["predicted_outcome"] = dict(prediction)
            # docs/109 §2.2 (registered decision): two OPTIONAL fields, no
            # existing required field changes, so EVENT_SCHEMA_VERSION stays 1
            # and every historical episode log keeps replaying. The hash chain
            # covers them ("not edited"); the focus_replay checker (to be
            # written) is what makes them "actually happened".
            focus = getattr(controller, "last_focus", None)
            if focus is not None:
                payload["focus"] = dict(focus)
            self_prediction = getattr(controller, "self_pred", None)
            if self_prediction is not None:
                payload["self_prediction"] = dict(self_prediction)
            step_record = log.append("step", steps, payload)
            if transition_observer is not None:
                transition_observer.on_step(
                    controller=controller,
                    previous=observation,
                    action=action,
                    current=result.observation,
                    info=result.info,
                    source_record=step_record,
                    segment_index=0,
                    step_in_life=steps,
                )
        observation = result.observation
        survived = observation.alive

    return EpisodeResult(
        controller=controller.name,
        seed=env.config.seed,
        horizon=horizon,
        steps=steps,
        survived=survived,
        energy=observation.energy,
        integrity=observation.integrity,
        resources_consumed=resources_consumed,
        energy_gained=energy_gained,
        damage_taken=damage_taken,
        distance_travelled=distance,
        total_reward=total_reward,
        reward_breakdown={
            "alive": REWARD_ALIVE * steps,
            "food": REWARD_ENERGY * energy_gained,
            "damage": REWARD_DAMAGE * damage_taken,
            "death": REWARD_DEATH * (0.0 if survived else 1.0),
        },
        action_counts=counts,
    )
