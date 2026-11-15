"""docs/126 — can the agent MEASURE its own reach instead of being told it?

docs/125 killed the theta-transfer story: the +22pp came almost entirely from
forage_est 0.6 -> 0.9, i.e. from writing a body constant down correctly
(interaction_radius is 1.0 in both families; the default 0.6 ignores the outer
40% of it).  The interesting question that survives is not "which theta" but
"can the agent find that number itself, from attempt -> outcome, without ever
reading config.interaction_radius".

This script compares five arms on the same worlds (paired), on both bands:

  default      theta = v0.11 defaults, no self-calibration      (0.6 prior, fixed)
  oracle09     forage_est = 0.9 given by the experimenter       (never legal)
  selfcal      defaults + self_calibrate, prior 0.6             (the real proposal)
  selfcal_lo   self_calibrate with a too-small prior 0.3        (must grow)
  selfcal_hi   self_calibrate with a too-large prior 1.4        (must shrink)

The oracle arm exists only as a ceiling reference; selfcal is the only arm that
could ever be shipped, because it is the only one that does not receive the
answer.  Records, per episode: steps survived, final reach_lo (the agent's own
belief), reach_hi, number of probes, probe hit rate.

Pre-registration status: NONE.  This is exploratory follow-up work authorised
by the user on 2026-11-05 after docs/125; it may suggest what to register, it
may not be quoted as a registered result.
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

ARMS = {
    "default":    (dict(DEFAULT_THETA), False),
    "oracle09":   (dict(DEFAULT_THETA, forage_est=0.9), False),
    "selfcal":    (dict(DEFAULT_THETA), True),
    "selfcal_lo": (dict(DEFAULT_THETA, forage_est=0.3), True),
    "selfcal_hi": (dict(DEFAULT_THETA, forage_est=1.4), True),
    "selfcal_dp": (dict(DEFAULT_THETA), True),
}

BANDS = {"reg": ("same_density", 720_000, 400),
         "ind": ("same_density", 760_000, 400)}


def run_episode(task):
    arm, kind, seed = task
    theta, calibrate = ARMS[arm]
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=theta, self_calibrate=calibrate,
                           probe_deplete=(arm == "selfcal_dp"))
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
    return steps, float(agent.reach_lo), float(agent.reach_hi), len(agent.probes), agent.probe_hits


def main():
    workers = int(os.environ.get("SELFCAL_WORKERS", "8"))
    out = {"horizon": HORIZON, "bands": {}, "arms": {k: v[0] for k, v in ARMS.items()},
           "calibrating": {k: v[1] for k, v in ARMS.items()}}
    for band, (kind, base, n) in BANDS.items():
        tasks = [(arm, kind, base + i) for arm in ARMS for i in range(n)]
        with Pool(workers) as pool:
            res = pool.map(run_episode, tasks, chunksize=8)
        block = {}
        for ai, arm in enumerate(ARMS):
            rows = res[ai * n:(ai + 1) * n]
            steps = np.array([r[0] for r in rows], dtype=float)
            lo = np.array([r[1] for r in rows])
            hi = np.array([r[2] for r in rows if r[2] != float("inf")] or [np.nan])
            probes = np.array([r[3] for r in rows])
            hits = np.array([r[4] for r in rows])
            block[arm] = {
                "alive": float((steps >= HORIZON).mean()),
                "mean_steps": float(steps.mean()),
                "reach_lo_mean": float(lo.mean()),
                "reach_lo_p10": float(np.percentile(lo, 10)),
                "reach_hi_mean": float(np.mean(hi)) if len(hi) else None,
                "probes_mean": float(probes.mean()),
                "probe_hit_rate": float(hits.sum() / max(1, probes.sum())),
                "steps": steps.tolist(),
            }
        base_steps = np.array(block["default"]["steps"])
        for arm in list(ARMS):
            if arm == "default":
                continue
            d = np.array(block[arm]["steps"]) - base_steps
            rng = np.random.default_rng(20261105)
            idx = rng.integers(0, len(d), size=(20000, len(d)))
            means = d[idx].mean(axis=1)
            block[arm]["vs_default"] = {
                "delta_alive": float((np.array(block[arm]["steps"]) >= HORIZON).mean()
                                     - (base_steps >= HORIZON).mean()),
                "delta_steps": float(d.mean()),
                "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))],
                "wins": int((d > 0).sum()), "losses": int((d < 0).sum()), "ties": int((d == 0).sum()),
            }
        out["bands"][band] = block
        print(f"[{band}] " + "  ".join(f"{a}:{block[a]['alive']:.3f}" for a in ARMS), flush=True)
        for arm in ("selfcal", "selfcal_lo", "selfcal_hi", "selfcal_dp", "oracle09"):
            v = block[arm]["vs_default"]
            print(f"    {arm:11s} dAlive {v['delta_alive']:+.3f}  dSteps {v['delta_steps']:+7.1f} "
                  f"CI[{v['ci'][0]:+.1f},{v['ci'][1]:+.1f}]  W/L/T {v['wins']}/{v['losses']}/{v['ties']}  "
                  f"reach {block[arm]['reach_lo_mean']:.2f} (p10 {block[arm]['reach_lo_p10']:.2f})  "
                  f"probes {block[arm]['probes_mean']:.1f} hit {block[arm]['probe_hit_rate']:.2f}", flush=True)
    os.makedirs("results", exist_ok=True)
    with open("results/l2real_selfcal.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_selfcal.json")


if __name__ == "__main__":
    main()
