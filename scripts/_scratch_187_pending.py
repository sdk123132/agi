"""Diagnose why run_life never trains the carrier.

Mirrors the loop in scripts/l2real_neural_transfer.py:run_life but counts, per step:
  hit        - did the agent ask the carrier for a frontier value this step
  refresh    - was `pending` (re)assigned this step
  gap        - steps since the current `pending` was set

No registered band, no result file of the judgment, no edit to the runner.
"""
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
import l2real_neural_transfer as R  # noqa: E402


class Spy:
    def __init__(self):
        self.predict_calls = 0
        self.train_calls = 0

    def predict(self, x):
        self.predict_calls += 1
        return float(np.tanh(np.asarray(x, dtype=float)[0] - 0.5))

    def train_step(self, x, y, w):
        self.train_calls += 1


def main():
    cfg = transfer_world("source", 1)
    spy = Spy()
    box = {}
    hook = R.make_hook(spy, box)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(R.THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()

    hits = 0
    refreshes = 0
    max_gap = 0
    pending = None
    for t in range(R.HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        if box.pop("hit", False):
            hits += 1
            pending = (t, 0)
            refreshes += 1
        if pending is not None:
            gap = t - pending[0]
            max_gap = max(max_gap, gap)
            if gap >= R.W:
                spy.train_step(None, None, R.W)
                pending = None

    out = {
        "horizon": R.HORIZON,
        "window_W": R.W,
        "predict_calls": spy.predict_calls,
        "steps_with_hit": hits,
        "pending_refreshes": refreshes,
        "max_steps_since_pending": max_gap,
        "train_calls_in_mirror": spy.train_calls,
        "note": "mirror of run_life; the only difference is that counters replace the real carrier",
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    (ROOT / "results" / "diag_pending_20261107.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
