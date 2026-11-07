"""docs/233: is sense_long's exactly-zero action-change rate because the hook is
never called (H1) or because it is called and does not move the argmax (H2)?

Four lives, instrumented hook only (value unchanged). No training, no injection.

output: results/sense_long_interface_diag_20261107.json
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "scripts", "src"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

COEF_FILE = ROOT / "results" / "ols_frozen_20261107.json"
CASES = [("sense_long", 949_100), ("sense_long", 949_600),
         ("sparse_short6", 949_100), ("sparse_short6", 949_600)]


def load_coef():
    d = json.loads(COEF_FILE.read_text(encoding="utf-8"))
    v = [float(c) for c in d["coef_vector"]]
    return np.asarray(v[:11]), float(v[11])


def main() -> int:
    import l2real_neural_transfer as R
    from viability_agi.environment import ViabilityEnv
    from viability_agi.perturbations import transfer_world
    from scripts.curiosity_exploration import CuriosityAgent

    slopes, intercept = load_coef()
    rows = []
    for family, seed in CASES:
        box = {"calls": 0, "values": []}
        inner = R.make_hook(_Static(slopes, intercept), box)
        steps_per_call = {}

        def hook(new_cells, steps, dist, agent, energy, _inner=inner, _box=box):
            v = _inner(new_cells, steps, dist, agent, energy)
            _box["calls"] += 1
            _box["values"].append(float(v))
            steps_per_call[agent.t] = steps_per_call.get(agent.t, 0) + 1
            return v

        cfg = transfer_world(family, seed)
        agent = CuriosityAgent(cfg, plan=True, theta=dict(R.THETA), sense_prior=4.0,
                               mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
        agent.reset()
        env = ViabilityEnv(cfg)
        obs = env.reset()
        acts = []
        n_steps = 0
        for _ in range(R.HORIZON):
            if not obs.alive:
                break
            a = agent.act(obs)
            r = env.step(a)
            agent.learn_step(a, r.info, r.observation)
            obs = r.observation
            n_steps += 1
            acts.append(str(a))
        vals = box["values"]
        rows.append({
            "family": family, "seed": seed, "steps": n_steps,
            "hook_calls": box["calls"],
            "calls_per_step_max": max(steps_per_call.values()) if steps_per_call else 0,
            "steps_with_calls": len(steps_per_call),
            "value_mean": float(np.mean(vals)) if vals else None,
            "value_std": float(np.std(vals)) if vals else None,
            "value_min": float(np.min(vals)) if vals else None,
            "value_max": float(np.max(vals)) if vals else None,
            "distinct_values": len({round(v, 9) for v in vals}),
            "meals": float(agent.census.get("forage", 0)),
            "actions": acts,
        })

    sense = [r for r in rows if r["family"] == "sense_long"]
    sparse = [r for r in rows if r["family"] == "sparse_short6"]
    h1 = all(r["hook_calls"] == 0 for r in sense)
    c2 = all(r["hook_calls"] > 0 for r in sparse)
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "registry": "docs/233",
        "design": {"cases": CASES, "lives": len(rows), "lives_note": "instrumented hook, no injection"},
        "C1_sense_long_hook_never_called": h1,
        "C1_interpretation": ("H1: interface absent in this family" if h1
                              else "H2: called but argmax unchanged"),
        "C2_sparse_short6_calls_positive": c2,
        "rows": rows,
    }
    out = ROOT / "results" / "sense_long_interface_diag_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    for r in rows:
        print(f"{r['family']:14s} seed={r['seed']} steps={r['steps']} calls={r['hook_calls']} "
              f"steps_with_calls={r['steps_with_calls']} distinct={r['distinct_values']} "
              f"v_std={r['value_std']}")
    print("C1 sense_long never called:", h1, "| C2 sparse calls>0:", c2)
    print("wrote", out)
    return 0 if c2 else 1


class _Static:
    def __init__(self, slopes, intercept):
        self.s = slopes
        self.b = intercept

    def predict(self, x):
        return float(np.dot(self.s, np.asarray(x, dtype=float)[:11]) + self.b)

    def train_step(self, x, y, w):
        return 0.0


if __name__ == "__main__":
    raise SystemExit(main())
