"""Benchmark: single-threaded per-world scalar loop vs numpy batch environment.

Problem size: 1000 worlds x 300 steps (the neural-stage data-throughput floor
target).  Both sides run the SAME world configs and the SAME action block.
The scalar side steps each world until death (exactly what
``episode.run_episode`` does); the batch side steps the full block, freezing
dead lanes, which is semantically identical and observable through the stacks.

Reported:
* wall time for the whole problem, per side;
* scalar per-lane-step cost (us) and batch per-batch-step cost (ms) and
  per-live-lane-step cost (us);
* speedup (total wall ratio, with and without observation stacks);
* batch per-step wall time curve (sampled) with the live/frozen split.

Run:  .venv/Scripts/python.exe scripts/bench_vec_environment.py
"""

from __future__ import annotations

from math import dist as math_dist
from pathlib import Path
import random
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.environment import Action, ActionType, ViabilityEnv  # noqa: E402
from viability_agi.episode import make_world, step_reward  # noqa: E402
from viability_agi.vec_environment import ACTION_CODES, VecViabilityEnv  # noqa: E402

N_WORLDS = 1000
HORIZON = 300
REPS = 3

CODE_MOVE = float(ACTION_CODES[ActionType.MOVE])
CODE_FORAGE = float(ACTION_CODES[ActionType.FORAGE])
CODE_REST = float(ACTION_CODES[ActionType.REST])
CODE_SENSE = float(ACTION_CODES[ActionType.SENSE])


def gen_action_block(n: int, t: int, seed: int) -> np.ndarray:
    """(T, N, 3) block of [kind, dx, dy]; same distribution as the tests."""
    rng = random.Random(seed)
    block = np.zeros((t, n, 3))
    for w in range(n):
        for k in range(t):
            roll = rng.randrange(10)
            if roll < 4:
                block[k, w, 0] = CODE_MOVE
                if roll == 1:
                    block[k, w, 1] = rng.uniform(-30.0, 30.0)
                    block[k, w, 2] = rng.uniform(-30.0, 30.0)
                elif roll > 0:
                    block[k, w, 1] = rng.uniform(-1.6, 1.6)
                    block[k, w, 2] = rng.uniform(-1.6, 1.6)
            elif roll < 6:
                block[k, w, 0] = CODE_FORAGE
            elif roll < 8:
                block[k, w, 0] = CODE_REST
            else:
                block[k, w, 0] = CODE_SENSE
    return block


def code_to_action(row) -> Action:
    kind = int(row[0])
    if kind == 0:
        return Action.move(float(row[1]), float(row[2]))
    if kind == 1:
        return Action.forage()
    if kind == 2:
        return Action.rest()
    return Action.sense()


def bench_scalar(configs, block) -> tuple[float, int]:
    """Per-world scalar loop with run_episode-style metrics, death-stopped."""
    t_len, n = block.shape[0], block.shape[1]
    lane_steps = 0
    t0 = time.perf_counter()
    for w in range(n):
        env = ViabilityEnv(configs[w])
        obs = env.reset()
        prev = obs
        alive = obs.alive
        k = 0
        while k < t_len and alive:
            action = code_to_action(block[k, w])
            result = env.step(action)
            o = result.observation
            _ = float(result.info["energy_gained"])
            _ = max(0.0, prev.integrity - o.integrity)
            _ = math_dist(prev.position, o.position)
            _ = step_reward(prev, result, result.done)
            prev = o
            k += 1
            alive = o.alive
        lane_steps += k
    return time.perf_counter() - t0, lane_steps


def bench_batch_stepping(configs, block, *, cache_noise: bool = False,
                         env: VecViabilityEnv | None = None) -> tuple[float, int, list[float]]:
    """Batch stepping loop (run() without stacks), instrumented per step."""
    if env is None:
        env = VecViabilityEnv(configs, cache_noise=cache_noise)
    env.reset()
    t_len = block.shape[0]
    per_step: list[float] = []
    lane_steps = 0
    t0 = time.perf_counter()
    for k in range(t_len):
        s0 = time.perf_counter()
        res = env.step(block[k])
        per_step.append(time.perf_counter() - s0)
        lane_steps += int(res.stepped.sum())
    total = time.perf_counter() - t0
    return total, lane_steps, per_step


def bench_batch_full_run(configs, block) -> float:
    env = VecViabilityEnv(configs)
    t0 = time.perf_counter()
    env.run(block, collect=True, record_events=False)
    return time.perf_counter() - t0


def main() -> None:
    print(f"bench: {N_WORLDS} worlds x {HORIZON} steps, best of {REPS} reps")
    t0 = time.perf_counter()
    configs = [make_world(1_000_000 + i) for i in range(N_WORLDS)]
    t_worlds = time.perf_counter() - t0
    print(f"world construction (make_world x {N_WORLDS}): {t_worlds:.2f} s "
          f"(one-time setup, excluded from stepping times)")

    t0 = time.perf_counter()
    block = gen_action_block(N_WORLDS, HORIZON, seed=42)
    t_actions = time.perf_counter() - t0
    print(f"action block generation: {t_actions:.2f} s (excluded)")

    # warmup (allocator / numpy caches / imports)
    bench_scalar(configs[:24], block[:, :24, :].copy())
    bench_batch_stepping(configs[:24], block[:, :24, :].copy())

    dt_scalar = float("inf")
    lane_steps = 0
    for _ in range(REPS):
        dt, ls = bench_scalar(configs, block)
        if dt < dt_scalar:
            dt_scalar, lane_steps = dt, ls

    dt_batch = float("inf")
    lane_steps_batch = 0
    per_step: list[float] = []
    for _ in range(REPS):
        dt, ls, ps = bench_batch_stepping(configs, block)
        if dt < dt_batch:
            dt_batch, lane_steps_batch, per_step = dt, ls, ps

    # warm cache: the noise stream is a pure function of (seed, entity, step),
    # so re-rolling the SAME registered worlds (the training-loop steady
    # state) reuses it instead of re-drawing what the scalar recomputes.
    warm_env = VecViabilityEnv(configs, cache_noise=True)
    bench_batch_stepping(None, block, env=warm_env)  # populate the cache
    dt_warm = min(bench_batch_stepping(None, block, env=warm_env)[0]
                  for _ in range(REPS))

    dt_collect = min(bench_batch_full_run(configs, block) for _ in range(REPS))

    # where does every lane end up frozen?
    probe_env = VecViabilityEnv(configs[:200])
    probe = probe_env.run(block[:, :200, :], collect=False, record_events=False)
    per_world_steps = [int(s) for s in probe.steps]
    all_dead_step = max(per_world_steps) + 1
    median_death = sorted(per_world_steps)[len(per_world_steps) // 2]

    print("")
    print(f"== results (best of {REPS} reps) ==")
    print(f"scalar: {dt_scalar:8.3f} s total | {lane_steps:>9,} lane-steps executed "
          f"(death-stopped, like run_episode)")
    print(f"        {dt_scalar / lane_steps * 1e6:6.2f} us per lane-step "
          f"| {dt_scalar / lane_steps * 1e3:6.2f} ms per 1000-lane step while alive")
    print(f"batch : {dt_batch:8.3f} s total | {lane_steps_batch:>9,} live lane-steps "
          f"processed across {HORIZON} batch-steps")
    print(f"        {dt_batch / HORIZON * 1e3:6.3f} ms per batch-step (whole horizon) "
          f"| {dt_batch / lane_steps_batch * 1e6:6.2f} us per live lane-step")
    print(f"batch with observation stacks (run collect=True): {dt_collect:.3f} s")
    print(f"batch warm noise cache (cache_noise=True, same worlds re-rolled): "
          f"{dt_warm:.3f} s")
    print("")
    print(f"speedup, total wall (scalar / batch stepping):        {dt_scalar / dt_batch:6.2f}x")
    print(f"speedup, total wall (scalar / batch with stacks):     {dt_scalar / dt_collect:6.2f}x")
    print(f"speedup, total wall (scalar / batch warm cache):      {dt_scalar / dt_warm:6.2f}x")
    print(f"speedup, per lane-step (scalar / batch live):         "
          f"{(dt_scalar / lane_steps) / (dt_batch / lane_steps_batch):6.2f}x")
    print(f"worlds die early: median death step {median_death}, "
          f"all lanes frozen by step {all_dead_step}")
    print("")
    print("batch per-step wall time (ms), sampled:")
    step_stride = max(1, HORIZON // 25)
    for i in range(0, HORIZON, step_stride):
        if i < len(per_step):
            print(f"  step {i:>3}: {per_step[i] * 1e3:7.3f}")
    live_mean = float(np.mean(per_step[:all_dead_step])) * 1e3
    tail_mean = (float(np.mean(per_step[all_dead_step:])) * 1e3
                 if all_dead_step < len(per_step) else 0.0)
    print("")
    print(f"live-phase mean batch step: {live_mean:.3f} ms | frozen-tail mean: {tail_mean:.3f} ms")
    print(f"noise draws are per visible (world, entity, step) on BOTH sides; "
          f"measured ~4.1 us per draw, ~{1000 * 0.27:.0f} draws/step early, "
          f"declining as lanes die.")


if __name__ == "__main__":
    main()
