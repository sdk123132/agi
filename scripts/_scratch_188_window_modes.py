"""Read-only comparison of the two candidate training-window semantics.

Does NOT modify the runner and does NOT touch a registered band: every life here
runs on `transfer_world("source", seed)` for seeds 1/2/3, which are throwaway.

For each life it records, per step, whether the agent asked the carrier for a
frontier value, and how many meals had been eaten. From that single trace it then
counts offline, with no training at all:

  current  - what run_life does today (pending refreshed on every hit)
  mode A   - one window from the first hit, refreshed only when empty (non-overlapping)
  mode B   - every hit is its own sample, labelled by meals gained over the next W steps

output: results/window_modes_20261107.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.perturbations import transfer_world  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
import l2real_neural_transfer as R  # noqa: E402


class Recorder:
    def __init__(self):
        self.calls = 0
        self.step_hits: list[int] = []
        self._step = 0

    def predict(self, x):
        self.calls += 1
        if not self.step_hits or self.step_hits[-1] != self._step:
            self.step_hits.append(self._step)
        return float(np.tanh(np.asarray(x, dtype=float)[0] - 0.5))

    def train_step(self, x, y, w):
        raise AssertionError("this script must never train")


def trace(seed: int) -> dict:
    cfg = transfer_world("source", seed)
    rec = Recorder()
    box = {}
    hook = R.make_hook(rec, box)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(R.THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    meals: list[int] = [0]
    steps = 0
    for t in range(R.HORIZON):
        if not obs.alive:
            break
        rec._step = t
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        meals.append(int(agent.census.get("forage", 0)))
    return {"seed": seed, "steps": steps, "hits": rec.step_hits,
            "hook_calls": rec.calls, "meals": meals}


def count_modes(tr: dict) -> dict:
    W, steps, hits, meals = R.W, tr["steps"], tr["hits"], tr["meals"]

    # current implementation: pending reset on every hit
    cur, pending = 0, None
    for t in range(steps):
        if t in set(hits):
            pending = t
        if pending is not None and t - pending >= W:
            cur += 1
            pending = None

    # mode A: only set when empty
    a_samples, pending = [], None
    for t in range(steps):
        if t in set(hits) and pending is None:
            pending = t
        if pending is not None and t - pending >= W:
            a_samples.append(pending)
            pending = None

    # mode B: every hit is a sample if a full window still fits
    b_samples = [t for t in hits if t + W <= steps - 1]

    return {
        "current_train_calls": cur,
        "mode_a_samples": len(a_samples),
        "mode_b_samples": len(b_samples),
        "mode_a_window_starts": a_samples[:8],
        "hit_steps": len(set(hits)),
        "hook_calls": tr["hook_calls"],
    }


def main() -> int:
    rows = []
    for seed in (1, 2, 3):
        tr = trace(seed)
        rows.append({**count_modes(tr), "seed": seed, "steps": tr["steps"]})

    totals = {
        "current_train_calls": sum(r["current_train_calls"] for r in rows),
        "mode_a_samples": sum(r["mode_a_samples"] for r in rows),
        "mode_b_samples": sum(r["mode_b_samples"] for r in rows),
        "lives": len(rows),
        "max_a_per_life": (R.HORIZON // R.W),
    }
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "worlds": "transfer_world('source', seed) for seed in 1..3 (throwaway, not registered bands)",
        "W": R.W,
        "horizon": R.HORIZON,
        "per_life": rows,
        "totals": totals,
        "note": "counting only; no carrier was trained and the runner was not modified",
    }
    out = ROOT / "results" / "window_modes_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
