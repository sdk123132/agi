"""Corrected probe: neural_carrier predicts meals-per-step (y / W), not raw meals.

docs/189 compared `predict(x)` against the raw meal delta (~4.3), which is off by a
factor of W=20; that metric cannot move no matter how much the carrier learns. This
script redoes the measurement on the target the carrier is actually trained on.

Two configurations, both on throwaway worlds (`transfer_world("source", seed)`,
seeds 1..10, no registered band):

  A-fresh  - a new carrier per episode (the registered design): 5 episodes
  C-carried- one carrier across 10 lives (the proposed option C)

Reported: normalised MAE |pred - y/W| on a fixed probe set, before and after, plus
the mean residual sign so a "learned nothing" result is distinguishable from a
"learned the wrong constant" result.

output: results/carrier_probe_normalized_20261107.json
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


def life(carrier, seed: int, pairs: list) -> dict:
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
            pairs.append((x, y))
            carrier.train_step(x, y, R.W)
            pending = None
            updates += 1
    return {"seed": seed, "steps": steps, "updates": updates}


def nmae(carrier, xs, ys_norm) -> tuple[float, float]:
    pred = np.array([carrier.predict(x) for x in xs])
    resid = pred - ys_norm
    return float(np.mean(np.abs(resid))), float(np.mean(resid))


def main() -> int:
    # --- A-fresh: one carrier per episode, probe on that episode's own pairs
    fresh_rows = []
    for seed in (1, 2, 3, 4, 5):
        carrier = NeuralCarrier(seed=7, lr=0.01)
        theta0 = carrier.snapshot().copy()
        pairs: list = []
        info = life(carrier, seed, pairs)
        if pairs:
            xs = np.stack([p[0] for p in pairs])
            ys = np.array([p[1] for p in pairs], dtype=float) / R.W
            before = NeuralCarrier.from_snapshot(theta0, lr=0.0)
            mae0, r0 = nmae(before, xs, ys)
            mae1, r1 = nmae(carrier, xs, ys)
        else:
            mae0 = mae1 = r0 = r1 = float("nan")
        fresh_rows.append({**info, "nmae_before": mae0, "nmae_after": mae1,
                           "resid_before": r0, "resid_after": r1,
                           "target_mean": float(ys.mean()) if pairs else None})

    # --- C-carried: one carrier across 10 lives
    carrier = NeuralCarrier(seed=7, lr=0.01)
    theta0 = carrier.snapshot().copy()
    all_pairs: list = []
    carried_rows = []
    life(carrier, 1, all_pairs)
    xs = np.stack([p[0] for p in all_pairs[:30]])
    ys = np.array([p[1] for p in all_pairs[:30]], dtype=float) / R.W
    m0, r0 = nmae(NeuralCarrier.from_snapshot(theta0, lr=0.0), xs, ys)
    m1, r1 = nmae(carrier, xs, ys)
    carried_rows.append({"after_life": 1, "nmae": m1, "resid_mean": r1,
                         "updates": len(all_pairs)})
    for seed in range(2, 11):
        info = life(carrier, seed, all_pairs)
        m, r = nmae(carrier, xs, ys)
        carried_rows.append({"after_life": seed, "nmae": m, "resid_mean": r,
                             "updates": len(all_pairs), "life_updates": info["updates"]})

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "metric": "normalised MAE = mean|predict(x) - y/W|, the target train_step actually uses",
        "probe_target_mean": float(ys.mean()),
        "A_fresh": {"episodes": fresh_rows,
                    "nmae_before_mean": float(np.nanmean([r["nmae_before"] for r in fresh_rows])),
                    "nmae_after_mean": float(np.nanmean([r["nmae_after"] for r in fresh_rows]))},
        "C_carried": {"baseline_nmae": m0, "baseline_resid": r0, "rows": carried_rows,
                      "nmae_first": carried_rows[0]["nmae"],
                      "nmae_last": carried_rows[-1]["nmae"],
                      "updates_total": len(all_pairs)},
        "note": "sandbox only; runner untouched, throwaway worlds only",
    }
    out = ROOT / "results" / "carrier_probe_normalized_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
