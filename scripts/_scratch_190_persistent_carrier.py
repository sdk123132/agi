"""Sandbox test of option C: one carrier carried across lives.

docs/189 showed that with a *fresh* carrier per episode (the registered design) a
network sees only ~6.6 gradients in its whole life, so it barely moves. Option C
keeps one carrier across episodes; this script measures whether the extra updates
actually buy anything, before anyone commits to changing the arm definition.

Read-only: the runner is untouched, seeds 1..10 of `transfer_world("source", seed)`
are throwaway worlds, and no registered band is used.

Reported per life: updates, |dtheta|, and the MAE of the current weights on a FIXED
probe set (the first 30 (state,label) pairs ever produced). The probe is a fit
diagnostic, not a generalisation test - the same states are being revisited.

output: results/persistent_carrier_20261107.json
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
from scripts.neural_carrier import NeuralCarrier  # noqa: E402
import l2real_neural_transfer as R  # noqa: E402


def one_life(carrier, seed: int, collect: list) -> dict:
    box = {}
    hook = R.make_hook(carrier, box)
    cfg = transfer_world("source", seed)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(R.THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()

    pending = None
    updates = 0
    losses = []
    steps = 0
    for t in range(R.HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        meals = agent.census.get("forage", 0)
        if box.pop("hit", False) and pending is None:
            pending = (box["x"].copy(), t, meals)
        if pending is not None and t - pending[1] >= R.W:
            x, _, m0 = pending
            y = float(meals - m0)
            collect.append((x, y))
            losses.append(float(carrier.train_step(x, y, R.W)))
            pending = None
            updates += 1
    return {"seed": seed, "steps": steps, "updates": updates,
            "loss_mean": float(np.mean(losses)) if losses else None}


def probe_mae(carrier, xs, ys) -> float:
    return float(np.mean(np.abs(np.array([carrier.predict(x) for x in xs]) - ys)))


def main() -> int:
    carrier = NeuralCarrier(seed=7, lr=0.01)
    theta_start = carrier.snapshot().copy()
    collect: list[tuple[np.ndarray, float]] = []
    lives = []

    first = one_life(carrier, 1, collect)
    xs = np.stack([p[0] for p in collect[:30]])
    ys = np.array([p[1] for p in collect[:30]], dtype=float)
    lives.append({**first, "probe_mae": probe_mae(carrier, xs, ys),
                  "dtheta_l2": float(np.linalg.norm(carrier.snapshot() - theta_start))})

    for seed in range(2, 11):
        before = carrier.snapshot().copy()
        row = one_life(carrier, seed, collect)
        lives.append({**row, "probe_mae": probe_mae(carrier, xs, ys),
                      "dtheta_l2": float(np.linalg.norm(carrier.snapshot() - before))})

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "option": "C - one carrier, 10 lives, semantics A, seed=7, lr=0.01",
        "worlds": "transfer_world('source', seed) for seed 1..10 (throwaway, not registered bands)",
        "probe": "first 30 (state,label) pairs; a fit diagnostic, not generalisation",
        "lives": lives,
        "summary": {
            "lives": len(lives),
            "updates_total": sum(l["updates"] for l in lives),
            "probe_mae_first": lives[0]["probe_mae"],
            "probe_mae_last": lives[-1]["probe_mae"],
            "dtheta_total": float(np.linalg.norm(carrier.snapshot() - theta_start)),
        },
        "note": "sandbox only; the shipped runner was not modified",
    }
    out = ROOT / "results" / "persistent_carrier_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
