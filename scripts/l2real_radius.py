"""docs/127 — does self-calibration substitute for KNOWING the reach?

Three families share layout, resource count, cost and every other body
constant; only ``interaction_radius`` moves (0.55 / 1.0 / 1.4).  Three arms are
compared inside each family:

  dflt        forage_est = 0.6 forever          (the hand-written constant)
  oracle_cfg  forage_est = config.interaction_radius   (simulator privilege)
  selfcal     prior 0.6, measured by attempt -> energy_gained  (docs/126)

Verdict rules were written into docs/127 before this script was run.
"""
from __future__ import annotations

import json
import os
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent          # noqa: E402
from viability_agi.environment import ViabilityEnv                   # noqa: E402
from viability_agi.perturbations import transfer_world               # noqa: E402

HORIZON = 300
DEFAULT_THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
                 "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}

FAMILIES = [("reach_tight", 0.55), ("same_density", 1.0), ("reach_wide", 1.4)]
BANDS = {"reg": 720_000, "ind": 760_000}
N = 400


def run_episode(task):
    arm, kind, seed = task
    cfg = transfer_world(kind, seed)
    theta = dict(DEFAULT_THETA)
    calibrate = arm == "selfcal"
    if arm == "oracle_cfg":
        theta["forage_est"] = float(cfg.interaction_radius)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=theta, self_calibrate=calibrate)
    agent.reset()
    observation = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not observation.alive:
            break
        action = agent.act(observation)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        observation = result.observation
        steps += 1
    return steps, float(agent.reach_lo)


def paired(diffs: np.ndarray) -> dict:
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(diffs), size=(20000, len(diffs)))
    means = diffs[idx].mean(axis=1)
    return {"mean": float(diffs.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))],
            "wins": int((diffs > 0).sum()), "losses": int((diffs < 0).sum()),
            "ties": int((diffs == 0).sum())}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "8"))
    out = {"horizon": HORIZON, "families": {}, "n": N, "bands": list(BANDS)}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind, _ in FAMILIES:
            for arm in ("dflt", "oracle_cfg", "selfcal"):
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)
    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = np.array([r[0] for r in rows], dtype=float)
        reach = np.array([r[1] for r in rows])
        out["families"].setdefault(kind, {}).setdefault(band, {})[arm] = {
            "alive": float((steps >= HORIZON).mean()),
            "mean_steps": float(steps.mean()),
            "reach_mean": float(reach.mean()),
            "reach_p10": float(np.percentile(reach, 10)),
            "steps": steps.tolist(),
        }
    for kind, _ in FAMILIES:
        print(f"== {kind}")
        for band in BANDS:
            blk = out["families"][kind][band]
            d = {a: np.array(blk[a]["steps"]) for a in ("dflt", "oracle_cfg", "selfcal")}
            blk["oracle_minus_dflt"] = paired(d["oracle_cfg"] - d["dflt"])
            blk["selfcal_minus_dflt"] = paired(d["selfcal"] - d["dflt"])
            blk["selfcal_minus_oracle"] = paired(d["selfcal"] - d["oracle_cfg"])
            blk["oracle_minus_dflt"]["delta_alive"] = (blk["oracle_cfg"]["alive"]
                                                       - blk["dflt"]["alive"])
            blk["selfcal_minus_dflt"]["delta_alive"] = (blk["selfcal"]["alive"]
                                                        - blk["dflt"]["alive"])
            blk["selfcal_minus_oracle"]["delta_alive"] = (blk["selfcal"]["alive"]
                                                          - blk["oracle_cfg"]["alive"])
            print(f"  [{band}] alive  dflt {blk['dflt']['alive']:.3f}  "
                  f"oracle {blk['oracle_cfg']['alive']:.3f}  selfcal {blk['selfcal']['alive']:.3f}"
                  f"   | selfcal-oracle alive {blk['selfcal_minus_oracle']['delta_alive']:+.3f}"
                  f" steps {blk['selfcal_minus_oracle']['mean']:+6.1f}"
                  f" CI[{blk['selfcal_minus_oracle']['ci'][0]:+.1f},{blk['selfcal_minus_oracle']['ci'][1]:+.1f}]"
                  f"   reach  dflt {blk['dflt']['reach_mean']:.2f} "
                  f"oracle {blk['oracle_cfg']['reach_mean']:.2f} "
                  f"selfcal {blk['selfcal']['reach_mean']:.2f}", flush=True)
    os.makedirs("results", exist_ok=True)
    with open("results/l2real_radius.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_radius.json")


if __name__ == "__main__":
    main()
