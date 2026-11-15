"""docs/136 follow-up — is the late-switch penalty already sunk by step 40?

switch@40 and dflt are identical for the first 40 steps (same seed, same prior),
so their state at step 40 is the SAME by construction. The question is whether
that state is already worse than the oracle's state at step 40:

  * if dflt@40 << oracle@40 in energy / discovered / food access, the wrong
    prior has already spent the life, and no late correction can recover it;
  * if dflt@40 ~= oracle@40 but switch@40 ends below dflt, the switch itself
    destroys something (a committed sweep), i.e. reneging, not sunk cost.

Records state at step 40 and final survival, body=truth for all arms.
"""
from __future__ import annotations

import json
import math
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
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
BANDS = {"A": 920_000, "B": 925_000}
N = 400
ARMS = ("dflt", "oracle_cfg", "switch40")


def run_episode(task):
    arm, seed = task
    cfg = transfer_world("sense_short", seed)
    truth = float(cfg.sensor_radius)
    env = ViabilityEnv(cfg)
    prior = truth if arm == "oracle_cfg" else 4.0
    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=prior,
                           body_sensor=truth)
    agent.reset()
    obs = env.reset()
    steps = 0
    snap = None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        action = agent.act(obs)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        obs = result.observation
        steps += 1
        if arm == "switch40" and steps >= 40:
            agent.sensor_r = truth
        if steps == 40:
            known = [(m["x"], m["y"]) for eid, m in agent.ents.items()
                     if eid not in agent.depleted and m["rem"] > 0.1]
            nearest = min((math.hypot(obs.position[0] - x, obs.position[1] - y)
                           for x, y in known), default=float("nan"))
            snap = {"energy": float(obs.energy), "discovered": int(agent.discovered),
                    "n_ents": len(agent.ents), "frontier": len(agent.frontier),
                    "nearest_food": float(nearest), "seg": agent.seg_type}
    return steps, snap


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "16"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "families": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for arm in ARMS:
            start = len(tasks)
            tasks += [(arm, base + i) for i in range(N)]
            index.append((band, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, arm, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        snaps = [r[1] for r in rows if r[1] is not None]
        blk = out["families"].setdefault("sense_short", {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({
            "alive": float(np.mean([s >= HORIZON for s in steps])),
            "mean_steps": float(np.mean(steps)),
            "at40_energy": float(np.mean([s["energy"] for s in snaps])),
            "at40_discovered": float(np.mean([s["discovered"] for s in snaps])),
            "at40_frontier": float(np.mean([s["frontier"] for s in snaps])),
            "at40_nearest": float(np.nanmean([s["nearest_food"] for s in snaps])),
            "at40_seg_frontier": float(np.mean([s["seg"] == "frontier" for s in snaps])),
            "steps": steps,
        })

    for band in BANDS:
        b = out["families"]["sense_short"][band]
        print("[%s]" % band, flush=True)
        for arm in ARMS:
            a = b[arm]
            print("  %-11s alive %.3f | @40 energy %.2f discovered %.1f frontier %.1f "
                  "nearest %.2f seg_frontier %.0f%%" % (
                      arm, a["alive"], a["at40_energy"], a["at40_discovered"],
                      a["at40_frontier"], a["at40_nearest"], 100 * a["at40_seg_frontier"]),
                  flush=True)

    with open("results/l2real_sense_state40.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_sense_state40.json")


if __name__ == "__main__":
    main()
