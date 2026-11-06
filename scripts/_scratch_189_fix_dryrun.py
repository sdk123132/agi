"""Sandbox dry-run of the docs/187 fix (semantics A), with the real carrier.

The runner is NOT modified and no registered band is used: every life runs on
`transfer_world("source", seed)` for seeds 1..5 (throwaway worlds), and the loop
below is a local copy of `run_life` with exactly one change:

    pending is only established when it is empty
    (the shipped code re-establishes it on every hook hit, which is the bug)

What it measures, per episode (each episode starts from a fresh carrier, because
that is what the registered judgment does - every target episode is its own life):

  train_steps      how often train_step fires under semantics A
  |dtheta|         L2 norm of the weight change caused by those steps
  probe_mae_before / after   mean absolute error on the (state, label) pairs that
                             the episode itself produced, evaluated before any
                             training and after the episode ends
  loss_first / last          the loss the carrier reports for its own updates

Purpose: answer "if we fix the window accounting, does the carrier actually move?"
That question was left open by docs/187.

output: results/fix_dryrun_20261107.json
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


def run_episode(seed: int) -> dict:
    carrier = NeuralCarrier(seed=7, lr=0.01)
    theta0 = carrier.snapshot().copy()

    box = {}
    hook = R.make_hook(carrier, box)
    cfg = transfer_world("source", seed)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(R.THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()

    pending = None
    pairs: list[tuple[np.ndarray, float]] = []
    losses: list[float] = []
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
        if box.pop("hit", False) and pending is None:      # <- the only change
            pending = (box["x"].copy(), t, meals)
        if pending is not None and t - pending[1] >= R.W:
            x, t0, m0 = pending
            y = float(meals - m0)
            pairs.append((x, y))
            losses.append(float(carrier.train_step(x, y, R.W)))
            pending = None

    theta1 = carrier.snapshot()
    if pairs:
        xs = np.stack([p[0] for p in pairs])
        ys = np.array([p[1] for p in pairs], dtype=float)
        # evaluate the *initial* weights on the same states, without retraining
        fresh = NeuralCarrier.from_snapshot(theta0, lr=0.0)
        pred0 = np.array([fresh.predict(x) for x in xs])
        pred1 = np.array([carrier.predict(x) for x in xs])
        mae0 = float(np.mean(np.abs(pred0 - ys)))
        mae1 = float(np.mean(np.abs(pred1 - ys)))
    else:
        mae0 = mae1 = float("nan")

    return {
        "seed": seed,
        "steps": steps,
        "train_steps": len(pairs),
        "dtheta_l2": float(np.linalg.norm(theta1 - theta0)),
        "dtheta_max_abs": float(np.max(np.abs(theta1 - theta0))) if theta1.size else 0.0,
        "loss_first": losses[0] if losses else None,
        "loss_last": losses[-1] if losses else None,
        "loss_mean": float(np.mean(losses)) if losses else None,
        "probe_mae_before": mae0,
        "probe_mae_after": mae1,
        "label_mean": float(np.mean([p[1] for p in pairs])) if pairs else None,
        "label_abs_mean": float(np.mean([abs(p[1]) for p in pairs])) if pairs else None,
    }


def main() -> int:
    rows = [run_episode(s) for s in (1, 2, 3, 4, 5)]
    trained = [r for r in rows if r["train_steps"] > 0]
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "semantics": "A (pending only when empty); fresh carrier per episode, seed=7, lr=0.01",
        "worlds": "transfer_world('source', seed) for seed 1..5 (throwaway, not registered bands)",
        "episodes": rows,
        "summary": {
            "episodes": len(rows),
            "episodes_with_updates": len(trained),
            "train_steps_total": sum(r["train_steps"] for r in rows),
            "train_steps_mean_per_episode": (sum(r["train_steps"] for r in rows) / len(rows)),
            "dtheta_l2_mean": float(np.mean([r["dtheta_l2"] for r in rows])),
            "probe_mae_before_mean": float(np.mean([r["probe_mae_before"] for r in trained])) if trained else None,
            "probe_mae_after_mean": float(np.mean([r["probe_mae_after"] for r in trained])) if trained else None,
        },
        "note": "sandbox copy of run_life; the shipped runner was not modified",
    }
    out = ROOT / "results" / "fix_dryrun_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
