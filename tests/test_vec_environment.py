"""Bit-exactness contract tests for ``viability_agi.vec_environment``.

Every comparison against the scalar ``environment.ViabilityEnv`` is done on
IEEE-754 bit patterns (``float.hex()``-style via ``struct.pack('<d', ...)`` for
scalars, ``uint64`` views for arrays) — never with ``==``.
"""

from __future__ import annotations

import math
import random
import struct

import numpy as np
import pytest

from viability_agi.environment import Action, EnvironmentConfig, Hazard, Resource, ViabilityEnv
from viability_agi.episode import (
    REWARD_ALIVE,
    REWARD_DAMAGE,
    REWARD_DEATH,
    REWARD_ENERGY,
    make_world,
    run_episode,
    step_reward,
)
from viability_agi.event_log import JsonlEventLog
from viability_agi.vec_environment import (
    ACTION_CODES,
    BatchRolloutResult,
    VecViabilityEnv,
    hypot2,
    pack_actions,
)

HORIZON = 300

BOUNDARY_SEEDS = [
    0,
    1,
    2,
    3,
    2**31 - 1,
    2**32,
    2**63 - 1,
    10**15 + 7,
]

ACTION_CODE = dict(ACTION_CODES)
KIND_CODE = {"move": 0, "forage": 1, "rest": 2, "sense": 3}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def gen_actions(seed: int, t: int) -> list[Action]:
    """Per-lane random action sequence: mixed kinds, mixed displacements.

    Move displacements deliberately exceed ``max_move_distance`` sometimes and
    hit exactly 0.0 sometimes, so rescaling and zero-distance paths run.
    """
    arc = random.Random(seed)
    out = []
    for _ in range(t):
        roll = arc.randrange(10)
        if roll < 4:
            if roll == 0:
                out.append(Action.move(0.0, 0.0))
            elif roll == 1:
                out.append(Action.move(arc.uniform(-30.0, 30.0), arc.uniform(-30.0, 30.0)))
            else:
                out.append(Action.move(arc.uniform(-1.6, 1.6), arc.uniform(-1.6, 1.6)))
        elif roll < 6:
            out.append(Action.forage())
        elif roll < 8:
            out.append(Action.rest())
        else:
            out.append(Action.sense())
    return out


def fbits(x) -> str:
    return struct.pack("<d", float(x)).hex()


def scalar_rollout(cfg: EnvironmentConfig, actions: list[Action]) -> dict:
    """Run the scalar env step by step, recording everything bit-relevant."""
    env = ViabilityEnv(cfg)
    obs0 = env.reset()
    trace = {
        "reset_obs": obs0,
        "states": [],
        "obs": [],
        "done": [],
        "info": [],
        "reward": [],
        "remaining": [dict(env._remaining)],
    }
    prev = obs0
    alive = obs0.alive
    t = 0
    while t < len(actions) and alive:
        result = env.step(actions[t])
        obs = result.observation
        trace["states"].append(env._state)
        trace["obs"].append(obs)
        trace["done"].append(result.done)
        trace["info"].append(result.info)
        trace["reward"].append(step_reward(prev, result, result.done))
        trace["remaining"].append(dict(env._remaining))
        prev = obs
        t += 1
        alive = obs.alive
    trace["steps"] = t
    trace["final_state"] = env._state
    return trace


def aggregate_from_trace(trace: dict) -> dict:
    """Reproduce ``episode.run_episode``'s aggregates from a scalar trace."""
    energy_gained = 0.0
    damage_taken = 0.0
    distance = 0.0
    total_reward = 0.0
    consumed = 0
    counts = {"move": 0, "forage": 0, "rest": 0, "sense": 0}
    prev = trace["reset_obs"]
    for t in range(trace["steps"]):
        obs = trace["obs"][t]
        info = trace["info"][t]
        counts[info["action"]] += 1
        distance += math.dist(prev.position, obs.position)
        damage_taken += max(0.0, prev.integrity - obs.integrity)
        energy_gained += float(info["energy_gained"])
        if info["consumed_resource_id"] is not None:
            consumed += 1
        total_reward += trace["reward"][t]
        prev = obs
    steps = trace["steps"]
    final_obs = trace["obs"][-1] if steps else trace["reset_obs"]
    survived = bool(final_obs.alive)
    return {
        "steps": steps,
        "survived": survived,
        "energy": final_obs.energy,
        "integrity": final_obs.integrity,
        "resources_consumed": consumed,
        "energy_gained": energy_gained,
        "damage": damage_taken,
        "distance": distance,
        "total_reward": total_reward,
        "counts": counts,
        "breakdown": {
            "alive": REWARD_ALIVE * steps,
            "food": REWARD_ENERGY * energy_gained,
            "damage": REWARD_DAMAGE * damage_taken,
            "death": REWARD_DEATH * (0.0 if survived else 1.0),
        },
    }


def compare_lane_bitwise(
    env: VecViabilityEnv,
    roll: BatchRolloutResult,
    cfg: EnvironmentConfig,
    trace: dict,
    lane: int,
    *,
    block: np.ndarray,
    horizon: int = HORIZON,
    check_events: bool = True,
) -> None:
    """Assert every field of every step matches the scalar trace bitwise."""
    s = roll.stacked
    assert s is not None
    steps = trace["steps"]
    T = horizon
    resource_ids = [r.entity_id for r in cfg.resources]
    hazard_ids = [h.entity_id for h in cfg.hazards]
    r_map = {rid: i for i, rid in enumerate(resource_ids)}

    # -- state + observation float fields as bitwise arrays -------------------
    # Rows 0..steps are the reset + real steps; rows after death repeat the
    # frozen death observation.
    pos = np.array(
        [(trace["reset_obs"].position[0], trace["reset_obs"].position[1])]
        + [(o.position[0], o.position[1]) for o in trace["obs"]]
        + [(trace["final_state"].x, trace["final_state"].y)] * (T - steps)
    )
    assert (s["position"][: T + 1, lane].view(np.uint64) == pos.view(np.uint64)).all(), \
        f"lane {lane}: position bits diverge"

    energy = np.array([trace["reset_obs"].energy] + [o.energy for o in trace["obs"]]
                      + [trace["final_state"].energy] * (T - steps))
    integrity = np.array([trace["reset_obs"].integrity] + [o.integrity for o in trace["obs"]]
                         + [trace["final_state"].integrity] * (T - steps))
    assert (s["energy"][: T + 1, lane].view(np.uint64) == energy.view(np.uint64)).all(), \
        f"lane {lane}: energy bits diverge"
    assert (s["integrity"][: T + 1, lane].view(np.uint64) == integrity.view(np.uint64)).all(), \
        f"lane {lane}: integrity bits diverge"

    obs_step = np.array([0] + [o.step for o in trace["obs"]] + [steps] * (T - steps))
    assert (s["obs_step"][: T + 1, lane] == obs_step).all(), f"lane {lane}: obs step diverges"
    alive = np.array([trace["reset_obs"].alive] + [o.alive for o in trace["obs"]]
                     + [False] * (T - steps))
    assert (s["alive"][: T + 1, lane] == alive).all(), f"lane {lane}: alive diverges"

    # -- visible entity sets, positions and remaining energy ------------------
    def entity_arrays(entries_per_step, ids, with_remaining: bool):
        idx = np.full((T + 1, len(ids)), -1, dtype=np.int32)
        xs = np.full((T + 1, len(ids)), np.nan)
        ys = np.full((T + 1, len(ids)), np.nan)
        rem = np.full((T + 1, len(ids)), np.nan)
        id_map = {eid: i for i, eid in enumerate(ids)}
        for t, entries in enumerate(entries_per_step):
            for e in entries:
                j = id_map[e.entity_id]
                idx[t, j] = j
                xs[t, j] = e.x
                ys[t, j] = e.y
                if with_remaining:
                    rem[t, j] = e.remaining_energy
        return idx, xs, ys, rem

    res_entries = [trace["reset_obs"].visible_resources] + [o.visible_resources for o in trace["obs"]]
    res_entries += [res_entries[-1]] * (T - steps)
    haz_entries = [trace["reset_obs"].visible_hazards] + [o.visible_hazards for o in trace["obs"]]
    haz_entries += [haz_entries[-1]] * (T - steps)
    r_idx, r_x, r_y, r_rem = entity_arrays(res_entries, resource_ids, True)
    h_idx, h_x, h_y, _ = entity_arrays(haz_entries, hazard_ids, False)

    assert (s["visible_resource_index"][: T + 1, lane] == r_idx).all(), \
        f"lane {lane}: visible resource set diverges"
    assert (s["visible_hazard_index"][: T + 1, lane] == h_idx).all(), \
        f"lane {lane}: visible hazard set diverges"
    for name, want in (
        ("visible_resource_x", r_x),
        ("visible_resource_y", r_y),
        ("visible_resource_remaining", r_rem),
        ("visible_hazard_x", h_x),
        ("visible_hazard_y", h_y),
    ):
        got = s[name][: T + 1, lane]
        assert (got.view(np.uint64) == want.view(np.uint64)).all(), \
            f"lane {lane}: {name} bits diverge"

    # -- remaining energy table (final values) --------------------------------
    for rid in resource_ids:
        assert fbits(env.remaining_by_id(lane, rid)) == fbits(trace["remaining"][-1][rid]), \
            f"lane {lane}: remaining {rid} bits diverge"

    # -- per-step result fields ------------------------------------------------
    if steps:
        done = np.array([bool(d) for d in trace["done"]] + [True] * (T - steps))
        assert (s["done"][:T, lane] == done).all(), f"lane {lane}: done diverges"
        kinds = np.array([KIND_CODE[trace["info"][t]["action"]] for t in range(steps)])
        assert (s["action_kind"][:steps, lane] == kinds).all(), \
            f"lane {lane}: action echo diverges (live steps)"
        # frozen lanes echo the (unused) given actions
        echo = block[:T, lane, 0].astype(np.int64)
        assert (s["action_kind"][:T, lane] == echo).all(), \
            f"lane {lane}: action echo diverges"
        gained = np.array([float(trace["info"][t]["energy_gained"]) for t in range(steps)]
                          + [0.0] * (T - steps))
        assert (s["energy_gained"][:T, lane].view(np.uint64)
                == gained.view(np.uint64)).all(), f"lane {lane}: energy_gained bits diverge"
        consumed = np.array([
            r_map[trace["info"][t]["consumed_resource_id"]]
            if trace["info"][t]["consumed_resource_id"] is not None else -1
            for t in range(steps)
        ] + [-1] * (T - steps), dtype=np.int32)
        assert (s["consumed_resource_index"][:T, lane] == consumed).all(), \
            f"lane {lane}: consumed id diverges"
        reward = np.array([r for r in trace["reward"]] + [0.0] * (T - steps))
        assert (s["reward"][:T, lane].view(np.uint64) == reward.view(np.uint64)).all(), \
            f"lane {lane}: reward bits diverge"
        dmg = np.array([
            max(0.0, (trace["obs"][t - 1].integrity if t else trace["reset_obs"].integrity)
                - trace["obs"][t].integrity)
            for t in range(steps)
        ] + [0.0] * (T - steps))
        assert (s["damage"][:T, lane].view(np.uint64) == dmg.view(np.uint64)).all(), \
            f"lane {lane}: damage bits diverge"
        dist = np.array([
            math.dist((trace["obs"][t - 1].position if t else trace["reset_obs"].position),
                      trace["obs"][t].position)
            for t in range(steps)
        ] + [0.0] * (T - steps))
        assert (s["step_distance"][:T, lane].view(np.uint64) == dist.view(np.uint64)).all(), \
            f"lane {lane}: step_distance bits diverge"

    # -- event payloads (sampled lanes carry the full check) -------------------
    if check_events:
        p = roll.event_payload(env, lane, 0)
        assert p["schema_version"] == 1
        assert p["world_seed"] == cfg.seed
        assert fbits(p["observation"]["energy"]) == fbits(trace["reset_obs"].energy)
        assert fbits(p["observation"]["integrity"]) == fbits(trace["reset_obs"].integrity)
        assert len(p["observation"]["visible_resources"]) == len(trace["reset_obs"].visible_resources)
        for t in range(1, steps + 1):
            p = roll.event_payload(env, lane, t)
            info = trace["info"][t - 1]
            assert p["info"]["action"] == info["action"]
            assert p["info"]["consumed_resource_id"] == info["consumed_resource_id"]
            assert fbits(p["info"]["energy_gained"]) == fbits(info["energy_gained"])
            assert bool(p["done"]) == bool(trace["done"][t - 1])
            assert fbits(p["reward"]) == fbits(trace["reward"][t - 1])
            assert fbits(p["observation"]["energy"]) == fbits(trace["obs"][t - 1].energy)
            assert fbits(p["observation"]["integrity"]) == fbits(trace["obs"][t - 1].integrity)
            assert fbits(p["observation"]["position"][0]) == fbits(trace["obs"][t - 1].position[0])
            assert fbits(p["observation"]["position"][1]) == fbits(trace["obs"][t - 1].position[1])
            assert [e["entity_id"] for e in p["observation"]["visible_resources"]] == \
                [e.entity_id for e in trace["obs"][t - 1].visible_resources]
            for a, b in zip(p["observation"]["visible_resources"],
                            trace["obs"][t - 1].visible_resources):
                assert fbits(a["x"]) == fbits(b.x) and fbits(a["y"]) == fbits(b.y)
                assert fbits(a["remaining_energy"]) == fbits(b.remaining_energy)
            assert [e["entity_id"] for e in p["observation"]["visible_hazards"]] == \
                [e.entity_id for e in trace["obs"][t - 1].visible_hazards]


def compare_aggregates(roll: BatchRolloutResult, trace: dict, lane: int) -> None:
    agg = aggregate_from_trace(trace)
    assert int(roll.steps[lane]) == agg["steps"], f"lane {lane}: steps"
    assert bool(roll.survived[lane]) == agg["survived"], f"lane {lane}: survived"
    assert fbits(roll.final_energy[lane]) == fbits(agg["energy"]), f"lane {lane}: final energy"
    assert fbits(roll.final_integrity[lane]) == fbits(agg["integrity"]), f"lane {lane}: final integrity"
    assert int(roll.resources_consumed[lane]) == agg["resources_consumed"], f"lane {lane}: consumed"
    assert fbits(roll.energy_gained_total[lane]) == fbits(agg["energy_gained"]), f"lane {lane}: gained"
    assert fbits(roll.damage_total[lane]) == fbits(agg["damage"]), f"lane {lane}: damage"
    assert fbits(roll.distance_total[lane]) == fbits(agg["distance"]), f"lane {lane}: distance"
    assert fbits(roll.total_reward[lane]) == fbits(agg["total_reward"]), f"lane {lane}: reward"
    order = ["move", "forage", "rest", "sense"]
    assert roll.action_counts[lane].tolist() == [agg["counts"][k] for k in order], \
        f"lane {lane}: action counts"
    for key, want in agg["breakdown"].items():
        assert fbits(roll.reward_breakdown[key][lane]) == fbits(want), \
            f"lane {lane}: breakdown {key}"


# ---------------------------------------------------------------------------
# the main bit-exactness test: 200+ diverse seeds, full horizon
# ---------------------------------------------------------------------------


def test_bit_exact_rollout_208_diverse_seeds_full_horizon():
    rng = random.Random(20261031)
    seeds = sorted(set(BOUNDARY_SEEDS + [rng.randrange(0, 2**62) for _ in range(200)]))
    assert len(seeds) >= 204
    configs = [make_world(int(s)) for s in seeds]
    rows = [gen_actions(700_000 + s, HORIZON) for s in seeds]
    block = pack_actions(rows).transpose(1, 0, 2)
    env = VecViabilityEnv(configs)
    roll = env.run(block)
    assert roll.stacked is not None

    for lane in range(len(seeds)):
        trace = scalar_rollout(configs[lane], rows[lane])
        compare_lane_bitwise(env, roll, configs[lane], trace, lane, block=block,
                             check_events=(lane < 8))
        compare_aggregates(roll, trace, lane)
        # dead lanes stay frozen: post-death observations repeat the death obs
        steps = trace["steps"]
        if steps < HORIZON:
            death_obs = trace["obs"][-1]
            for t in range(steps + 1, min(HORIZON, steps + 40) + 1):
                p = roll.observation_payload(env, lane, t)
                assert fbits(p["energy"]) == fbits(death_obs.energy)
                assert fbits(p["integrity"]) == fbits(death_obs.integrity)
                assert p["alive"] is False
                assert fbits(p["position"][0]) == fbits(death_obs.position[0])
                assert fbits(p["position"][1]) == fbits(death_obs.position[1])
                assert [e["entity_id"] for e in p["visible_resources"]] == \
                    [e.entity_id for e in death_obs.visible_resources]


def test_boundary_seeds_full_horizon():
    seeds = list(BOUNDARY_SEEDS)
    configs = [make_world(int(s)) for s in seeds]
    rows = [gen_actions(888 + s, HORIZON) for s in seeds]
    block = pack_actions(rows).transpose(1, 0, 2)
    env = VecViabilityEnv(configs)
    roll = env.run(block)
    for lane in range(len(seeds)):
        trace = scalar_rollout(configs[lane], rows[lane])
        compare_lane_bitwise(env, roll, configs[lane], trace, lane, block=block)
        compare_aggregates(roll, trace, lane)


# ---------------------------------------------------------------------------
# death handling
# ---------------------------------------------------------------------------


def _tiny_configs() -> list[EnvironmentConfig]:
    """Three lanes: dead at reset, dies within a few steps, later death."""
    def cfg(initial_energy: float, seed: int) -> EnvironmentConfig:
        return EnvironmentConfig(
            width=10.0,
            height=10.0,
            initial_position=(2.0, 2.0),
            initial_energy=initial_energy,
            max_energy=20.0,
            initial_integrity=50.0,
            max_integrity=50.0,
            passive_energy_cost=1.0,
            move_energy_cost=0.5,
            rest_energy_gain=0.0,
            forage_energy_gain=10.0,
            hazard_damage=5.0,
            interaction_radius=1.0,
            sensor_radius=4.0,
            sensor_noise_std=0.2,
            max_move_distance=1.0,
            resources=(Resource("f0", 2.0, 6.5, 10.0), Resource("f1", 8.0, 8.0, 10.0)),
            hazards=(Hazard("h0", 5.0, 2.0),),
            seed=seed,
        )

    return [cfg(0.0, 11), cfg(2.5, 22), cfg(20.0, 33)]


def test_dead_at_reset_lane_observed_then_frozen():
    configs = _tiny_configs()
    actions = np.zeros((HORIZON, 3, 3))
    actions[:, :, 0] = 3.0  # everyone senses; displacement 0
    env = VecViabilityEnv(configs)
    roll = env.run(actions)

    traces = [scalar_rollout(cfg, [Action.sense()] * HORIZON) for cfg in configs]

    # lane 0 is dead at reset: the scalar reset still observes (noise included)
    p = roll.observation_payload(env, 0, 0)
    r0 = traces[0]["reset_obs"]
    assert p["alive"] is False
    assert fbits(p["energy"]) == fbits(r0.energy)
    assert fbits(p["integrity"]) == fbits(r0.integrity)
    assert [e["entity_id"] for e in p["visible_resources"]] == \
        [e.entity_id for e in r0.visible_resources]
    for a, b in zip(p["visible_resources"], r0.visible_resources):
        assert fbits(a["x"]) == fbits(b.x) and fbits(a["y"]) == fbits(b.y)
    for t in range(1, HORIZON + 1):
        q = roll.observation_payload(env, 0, t)
        assert q["alive"] is False
        assert fbits(q["energy"]) == fbits(r0.energy)
        assert fbits(q["position"][0]) == fbits(r0.position[0])
        assert fbits(q["position"][1]) == fbits(r0.position[1])
    assert int(roll.steps[0]) == 0
    assert not roll.survived[0]

    # lanes 1 and 2 must match their scalar traces bitwise
    for lane in (1, 2):
        compare_lane_bitwise(env, roll, configs[lane], traces[lane], lane, block=actions)
        compare_aggregates(roll, traces[lane], lane)


def test_step_after_death_freezes_and_matches_scalar():
    configs = _tiny_configs()
    env = VecViabilityEnv(configs)
    env.reset()
    scalar_envs = [ViabilityEnv(c) for c in configs]
    prev_obs = [e.reset() for e in scalar_envs]
    acts = [Action.move(0.3, 0.0), Action.forage(), Action.rest(), Action.sense()]
    for t in range(40):
        res = env.step([acts[t % 4]] * 3)
        for lane, se in enumerate(scalar_envs):
            if se._state.alive:
                sres = se.step(acts[t % 4])
                p = res.observation.to_payload(env, lane)
                assert fbits(p["energy"]) == fbits(sres.observation.energy)
                assert fbits(p["integrity"]) == fbits(sres.observation.integrity)
                assert fbits(p["position"][0]) == fbits(sres.observation.position[0])
                assert fbits(p["position"][1]) == fbits(sres.observation.position[1])
                assert p["alive"] == sres.observation.alive
                assert bool(res.done[lane]) == bool(sres.done)
                assert fbits(res.reward[lane]) == fbits(step_reward(prev_obs[lane], sres, sres.done))
                assert fbits(res.energy_gained[lane]) == \
                    fbits(float(sres.info["energy_gained"]))
                prev_obs[lane] = sres.observation
            else:
                # batch froze the lane exactly at its death values
                p = res.observation.to_payload(env, lane)
                assert fbits(p["energy"]) == fbits(se._state.energy)
                assert fbits(p["integrity"]) == fbits(se._state.integrity)
                assert p["alive"] is False
                assert bool(res.done[lane])
                assert fbits(res.reward[lane]) == fbits(0.0)
        if not any(se._state.alive for se in scalar_envs):
            break
    assert not any(se._state.alive for se in scalar_envs)
    # stepping a fully dead batch short-circuits but never changes anything
    for _ in range(5):
        env.step([Action.sense()] * 3)
    for lane, se in enumerate(scalar_envs):
        p = env._last_obs.to_payload(env, lane)
        assert fbits(p["energy"]) == fbits(se._state.energy)
        assert fbits(p["integrity"]) == fbits(se._state.integrity)
        assert fbits(p["position"][0]) == fbits(se._state.x)
        assert fbits(p["position"][1]) == fbits(se._state.y)


# ---------------------------------------------------------------------------
# action interfaces
# ---------------------------------------------------------------------------


def test_action_interface_equivalence():
    seeds = [7, 8, 9]
    configs = [make_world(s) for s in seeds]
    rows = [gen_actions(100 + s, 60) for s in seeds]
    block = pack_actions(rows).transpose(1, 0, 2)     # (T, N, 3)

    env_disp = VecViabilityEnv(configs)
    roll_disp = env_disp.run(block)  # with displacements: the full-block path
    # kind-only (T, N) block must equal an explicit [kind, 0, 0] block
    kinds = block[:, :, 0].copy()
    env2 = VecViabilityEnv(configs)
    roll2 = env2.run(kinds)
    zero_block = np.zeros_like(block)
    zero_block[:, :, 0] = kinds
    env3 = VecViabilityEnv(configs)
    roll3 = env3.run(zero_block)
    a2 = roll2.stacked
    a3 = roll3.stacked
    assert (a2["position"].view(np.uint64) == a3["position"].view(np.uint64)).all()
    assert (a2["energy"].view(np.uint64) == a3["energy"].view(np.uint64)).all()
    assert (a2["integrity"].view(np.uint64) == a3["integrity"].view(np.uint64)).all()
    assert (a2["visible_resource_index"] == a3["visible_resource_index"]).all()
    assert (a2["visible_resource_x"].view(np.uint64)
            == a3["visible_resource_x"].view(np.uint64)).all()
    # per-step (N,) kind vectors drive the same trajectory as the (T, N) block
    env4 = VecViabilityEnv(configs)
    env4.reset()
    for t in range(60):
        env4.step(kinds[t])
    final_x = np.array([roll2.stacked["position"][60, l, 0] for l in range(3)])
    final_y = np.array([roll2.stacked["position"][60, l, 1] for l in range(3)])
    assert (env4.state()["x"].view(np.uint64) == final_x.view(np.uint64)).all()
    assert (env4.state()["y"].view(np.uint64) == final_y.view(np.uint64)).all()


def test_action_validation():
    env = VecViabilityEnv([make_world(1), make_world(2)])
    with pytest.raises(RuntimeError):
        env.step(np.zeros(2, dtype=int))  # no reset yet
    env.reset()
    with pytest.raises(ValueError):
        env.step(np.array([0.0, 7.0]))  # unsupported kind
    with pytest.raises(ValueError):
        env.step(np.array([[0.0, float("nan"), 0.0], [1.0, 0.0, 0.0]]))
    with pytest.raises(ValueError):
        env.step(np.zeros(5))  # wrong lane count
    with pytest.raises(ValueError):
        VecViabilityEnv([make_world(1)]).run(np.zeros((60, 2)))  # wrong lane count
    with pytest.raises(ValueError):
        VecViabilityEnv([make_world(1)]).run(np.zeros(3))  # not a block


# ---------------------------------------------------------------------------
# event schema through the real JsonlEventLog
# ---------------------------------------------------------------------------


class ReplayController:
    name = "replay"
    version = "test-0"

    def __init__(self, actions):
        self._actions = list(actions)
        self._i = 0

    def reset(self) -> None:
        self._i = 0

    def act(self, observation) -> Action:
        action = self._actions[self._i]
        self._i += 1
        return action


def _walk_bit_equal(a, b, path: str) -> None:
    if isinstance(a, dict):
        assert isinstance(b, dict), path
        assert set(a) == set(b), (path, set(a) ^ set(b))
        for key in a:
            _walk_bit_equal(a[key], b[key], f"{path}.{key}")
    elif isinstance(a, (tuple, list)):
        assert isinstance(b, (tuple, list)), path
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            _walk_bit_equal(x, y, f"{path}[{i}]")
    elif isinstance(a, bool) or isinstance(b, bool):
        assert a is b, (path, a, b)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        assert fbits(a) == fbits(b), (path, a, b)
    else:
        assert a == b, (path, a, b)


def test_event_log_schema_matches_jsonl(tmp_path):
    seed = 314159
    cfg = make_world(seed)
    actions = gen_actions(4242, HORIZON)
    log = JsonlEventLog(tmp_path / "events.jsonl")
    env = ViabilityEnv(cfg)
    result = run_episode(env, ReplayController(actions), HORIZON, log=log)
    records = log.read()
    assert records[0]["event_type"] == "reset"
    assert records[0]["step"] == 0
    assert records[0]["payload"]["controller"] == "replay"
    assert records[0]["payload"]["schema_version"] == 1
    assert records[0]["payload"]["world_seed"] == seed
    assert len(records) == 1 + result.steps
    for i, record in enumerate(records[1:], start=1):
        assert record["event_type"] == "step"
        assert record["step"] == i

    batch_env = VecViabilityEnv([cfg])
    block = np.array([[ACTION_CODE[a.kind], a.dx, a.dy] for a in actions])[:, None, :]
    roll = batch_env.run(block)

    for record in records:
        t = record["step"]
        payload = record["payload"]
        mine = roll.event_payload(batch_env, 0, t)
        # controller-owned fields are not the env's business
        theirs = {k: v for k, v in payload.items()
                  if k not in ("controller", "policy_version")}
        _walk_bit_equal(theirs, mine, f"step{t}")


# ---------------------------------------------------------------------------
# distance corner cases (box prefilter + hypot2 boundaries)
# ---------------------------------------------------------------------------


def _corner_config(rid: str, rx: float, ry: float) -> EnvironmentConfig:
    return EnvironmentConfig(
        width=20.0,
        height=20.0,
        initial_position=(5.0, 5.0),
        initial_energy=100.0,
        max_energy=100.0,
        initial_integrity=100.0,
        max_integrity=100.0,
        passive_energy_cost=0.0,
        move_energy_cost=0.0,
        rest_energy_gain=0.0,
        forage_energy_gain=10.0,
        hazard_damage=1.0,
        interaction_radius=1.0,
        sensor_radius=4.0,
        sensor_noise_std=0.0,
        max_move_distance=1.0,
        resources=(Resource(rid, rx, ry, 10.0),),
        hazards=(),
        seed=0,
    )


@pytest.mark.parametrize("rx,ry", [
    (9.0, 5.0),        # exactly on the sensor radius
    (9.0000001, 5.0),  # a hair outside
    (9.0 - 1e-12, 5.0),
    (5.0 + 4.0 * math.cos(1.0), 5.0 + 4.0 * math.sin(1.0)),  # on the circle
    (5.0 + (4.0 + 1e-15) * math.cos(1.0), 5.0 + (4.0 + 1e-15) * math.sin(1.0)),
    (1.0, 1.0),        # far outside the box
])
def test_visibility_boundary_matches_scalar(rx, ry):
    cfg = _corner_config("f0", rx, ry)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    batch = VecViabilityEnv([cfg])
    bobs = batch.reset()
    p = bobs.to_payload(batch, 0)
    assert [e["entity_id"] for e in p["visible_resources"]] == \
        [e.entity_id for e in obs.visible_resources]
    for a, b in zip(p["visible_resources"], obs.visible_resources):
        assert fbits(a["x"]) == fbits(b.x) and fbits(a["y"]) == fbits(b.y)
        assert fbits(a["remaining_energy"]) == fbits(b.remaining_energy)


def test_hypot2_matches_math_hypot_canary():
    rng = np.random.default_rng(1234)
    for name, gen in (
        ("uniform", lambda n: (rng.random(n) * 80.0) - 40.0),
        ("bits", lambda n: rng.integers(-(2**63), 2**63, n, dtype=np.int64).view(np.float64).copy()),
        ("extremes", lambda n: 10.0 ** rng.uniform(-320, 308, n)),
    ):
        x = gen(60_000)
        y = gen(60_000)
        got = hypot2(x, y)
        want = np.array([math.hypot(float(a), float(b)) for a, b in zip(x, y)])
        assert (got.view(np.uint64) == want.view(np.uint64)).all(), name
    assert fbits(hypot2(np.array([3.0]), np.array([4.0]))[0]) == fbits(5.0)
    specials = [(0.0, 0.0), (0.0, -0.0), (-0.0, -0.0), (math.inf, 0.0),
                (math.inf, math.nan), (math.nan, 0.0), (math.nan, math.inf)]
    for a, b in specials:
        assert fbits(hypot2(np.array([a]), np.array([b]))[0]) == fbits(math.hypot(a, b)), (a, b)


# ---------------------------------------------------------------------------
# determinism / noise cache
# ---------------------------------------------------------------------------


def test_squared_disk_prefilter_matches_dense_exact():
    """The prefilter must never change a comparison outcome or a value.

    For every (lane, entity) pair: if either the dense full-precision distance
    or the prefiltered distance is <= a radius, both must be present and
    bit-identical; otherwise the prefiltered entry must be +inf and the dense
    comparison must also reject the pair for every radius in use.
    """
    from viability_agi.episode import make_world

    rng = np.random.default_rng(777)
    n_groups = 40
    configs = [make_world(30_000_000 + i) for i in range(n_groups)]
    env = VecViabilityEnv(configs)
    env.reset()
    # random agent positions across the whole map (not just early-rollout ones)
    xs = rng.uniform(0.0, 20.0, n_groups)
    ys = rng.uniform(0.0, 20.0, n_groups)
    ex = env._res_x
    ey = env._res_y
    dense = hypot2(ex - xs[:, None], ey - ys[:, None])
    pref = env._prefiltered_distances(ex, ey, xs, ys)
    for radius_name in ("_sensor_radius", "_interaction_radius"):
        radius = getattr(env, radius_name)[:, None]
        dense_hit = dense <= radius
        pref_hit = pref <= radius
        assert (dense_hit == pref_hit).all(), radius_name
        both = dense_hit & pref_hit
        assert (dense[both].view(np.uint64) == pref[both].view(np.uint64)).all(), \
            radius_name
    # entries beyond the prefilter disk (r = max of the two radii) are +inf
    disk = np.maximum(env._sensor_radius, env._interaction_radius)[:, None]
    assert np.isinf(pref[dense > disk]).all()
    # and the actual env step agrees with a dense recomputation on real states
    state = env.state()
    dense_live = hypot2(ex - state["x"][:, None], ey - state["y"][:, None])
    pref_live = env._prefiltered_distances(ex, ey, state["x"], state["y"])
    hit = (dense_live <= env._sensor_radius[:, None]) & (state["remaining"] > 0.0)
    assert (dense_live[hit].view(np.uint64) == pref_live[hit].view(np.uint64)).all()


def test_rerun_with_noise_cache_is_bit_identical():
    seeds = [1, 2, 3, 2**63 - 1]
    configs = [make_world(s) for s in seeds]
    rows = [gen_actions(500 + s, 80) for s in seeds]
    block = pack_actions(rows).transpose(1, 0, 2)
    env = VecViabilityEnv(configs, cache_noise=True)
    r1 = env.run(block)
    r2 = env.run(block)
    for key, arr in r1.stacked.items():
        other = r2.stacked[key]
        assert arr.dtype == other.dtype and arr.shape == other.shape, key
        assert arr.tobytes() == other.tobytes(), key  # exact bit patterns
    assert (r1.total_reward.view(np.uint64) == r2.total_reward.view(np.uint64)).all()
