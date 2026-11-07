"""Is the carrier's output ever decisive? sense_long showed three arms bit-identical.

docs/195 reported that on sense_long all three arms had identical alive/meals at n=200,
with a paired CI of [0,0] - i.e. transfer and scratch agreed in EVERY episode. That is
not "no difference", it is "the carrier never changed a decision". This script tests
that directly:

  condition A: the real untrained carrier (seed 7) drives the hook
  condition B: the hook always returns 0.0

If the action sequences are identical, the hook value is inert in that family.
Run on throwaway worlds only (transfer_world(kind, seed) for seeds 1,2); no registered
band, no judgment output touched.

output: results/hook_influence_20261107.json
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


class Const:
    def predict(self, x):
        return 0.0

    def train_step(self, x, y, w):
        return 0.0


def run(family: str, seed: int, carrier) -> dict:
    box = {}
    hook = R.make_hook(carrier, box)
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(R.THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    actions = []
    meals = []
    for _ in range(R.HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        actions.append(repr(a))
        meals.append(int(agent.census.get("forage", 0)))
    return {"steps": len(actions), "actions": actions,
            "meals_first50": (meals[49] if len(meals) >= 50 else (meals[-1] if meals else 0)),
            "meals_total": meals[-1] if meals else 0}


def main() -> int:
    rows = []
    for family in ("sense_long", "sparse_short6"):
        for seed in (1, 2):
            a = run(family, seed, NeuralCarrier(seed=7, lr=0.0))
            b = run(family, seed, Const())
            n = min(len(a["actions"]), len(b["actions"]))
            same = sum(1 for i in range(n) if a["actions"][i] == b["actions"][i])
            rows.append({
                "family": family, "seed": seed,
                "steps_real": a["steps"], "steps_const": b["steps"],
                "identical_steps": same, "compared_steps": n,
                "identical_ratio": (same / n) if n else None,
                "meals_first50_real": a["meals_first50"], "meals_first50_const": b["meals_first50"],
                "meals_total_real": a["meals_total"], "meals_total_const": b["meals_total"],
            })

    by_family = {}
    for fam in ("sense_long", "sparse_short6"):
        sub = [r for r in rows if r["family"] == fam]
        by_family[fam] = {
            "mean_identical_ratio": float(np.mean([r["identical_ratio"] for r in sub])),
            "all_trajectories_identical": all(r["identical_ratio"] == 1.0 for r in sub),
        }

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "question": "does the carrier's returned value change any action?",
        "conditions": "A = real untrained carrier (seed 7, lr 0); B = hook always returns 0.0",
        "worlds": "transfer_world(family, seed=1,2) - throwaway, not registered bands",
        "rows": rows,
        "by_family": by_family,
        "note": "diagnostic of docs/195's sense_long anomaly; not a judgment, not a result",
    }
    out = ROOT / "results" / "hook_influence_20261107.json"
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2)[:2000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
