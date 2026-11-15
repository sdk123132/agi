"""docs/129 — the registered run on two fresh bands (785000 / 795000).

Rules were written into docs/129 before this file existed. Mechanism is docs/128
`fit35` unchanged: reach_mode="fit", probe_step=0.35, narrow probe band.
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
BANDS = {"A": 785_000, "B": 795_000}
N = 400
ARMS = ("dflt", "oracle_cfg", "selfcal")


def run_episode(task):
    arm, kind, seed = task
    cfg = transfer_world(kind, seed)
    theta = dict(DEFAULT_THETA)
    if arm == "oracle_cfg":
        theta["forage_est"] = float(cfg.interaction_radius)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=theta,
                           self_calibrate=(arm == "selfcal"), reach_mode="fit")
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
    return steps, float(agent.reach_value())


def paired(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta_alive": float((np.asarray(a) >= HORIZON).mean()
                                 - (np.asarray(b) >= HORIZON).mean()),
            "mean": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "8"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "families": {}, "P0": {}, "P": {}}

    # ---- P0.1 regression guard on the old band
    z = np.load("results/l2real_exhaustive_reg_same_density.npz")["mat"]
    mine = []
    for i in range(60):
        cfg = transfer_world("same_density", 720_000 + i)
        env = ViabilityEnv(cfg)
        ag = CuriosityAgent(cfg, plan=True, theta=dict(DEFAULT_THETA))
        ag.reset()
        ob = env.reset()
        n = 0
        for _ in range(HORIZON):
            if not ob.alive:
                break
            act = ag.act(ob)
            r = env.step(act)
            ag.learn_step(act, r.info, r.observation)
            ob = r.observation
            n += 1
        mine.append(n)
    out["P0"]["default_bit_identical"] = z[2640][:60].tolist() == mine

    # ---- P0.2 the three families differ only in the radius
    base, tight, wide = (transfer_world("same_density", 785_000),
                         transfer_world("reach_tight", 785_000),
                         transfer_world("reach_wide", 785_000))
    diffs = {}
    for f in base.__dataclass_fields__:
        a, b, c = getattr(base, f), getattr(tight, f), getattr(wide, f)
        if a != b or a != c:
            diffs[f] = [a, b, c]
    out["P0"]["differing_fields"] = {k: [str(x) for x in v] for k, v in diffs.items()}
    out["P0"]["radii"] = [base.interaction_radius, tight.interaction_radius, wide.interaction_radius]
    print("P0:", out["P0"], flush=True)

    tasks, index = [], []
    for band, base_seed in BANDS.items():
        for kind, _ in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base_seed + i) for i in range(N)]
                index.append((band, kind, arm, start))
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=16)

    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r[0] for r in rows]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {})
        blk[arm] = {"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "reach_mean": float(np.mean([r[1] for r in rows])),
                    "steps": steps}

    judgments = {}
    for kind, truth in FAMILIES:
        fam = out["families"][kind]
        per = {}
        for band in BANDS:
            b = fam[band]
            b["oracle_minus_dflt"] = paired(b["oracle_cfg"]["steps"], b["dflt"]["steps"])
            b["selfcal_minus_dflt"] = paired(b["selfcal"]["steps"], b["dflt"]["steps"])
            b["selfcal_minus_oracle"] = paired(b["selfcal"]["steps"], b["oracle_cfg"]["steps"])
            per[band] = {
                "headroom": (b["oracle_minus_dflt"]["delta_alive"] >= 0.05
                             and b["oracle_minus_dflt"]["ci"][0] > 0),
                "noninferior": b["selfcal_minus_oracle"]["ci"][0] > -15.0,
                "beats_prior": b["selfcal_minus_dflt"]["ci"][0] > 0.0,
                "reach_err": abs(b["selfcal"]["reach_mean"] - truth),
            }
        judgments[kind] = {
            "has_headroom_both_bands": all(v["headroom"] for v in per.values()),
            "P2_noninferior": all(v["noninferior"] for v in per.values()),
            "P3_beats_prior": all(v["beats_prior"] for v in per.values()),
            "P4_reach_ok": all(v["reach_err"] <= 0.15 for v in per.values()),
            "per_band": {k: {kk: (round(vv, 3) if isinstance(vv, float) else vv)
                             for kk, vv in v.items()} for k, v in per.items()},
        }
    out["P"] = judgments

    for kind, _ in FAMILIES:
        print("==", kind, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            print("  [%s] dflt %.3f oracle %.3f selfcal %.3f (reach %.2f) | "
                  "o-d %+.3f %+.1f[%+.1f,%+.1f] | s-o %+.3f %+.1f[%+.1f,%+.1f] | "
                  "s-d %+.3f %+.1f[%+.1f,%+.1f]" % (
                      band, b["dflt"]["alive"], b["oracle_cfg"]["alive"],
                      b["selfcal"]["alive"], b["selfcal"]["reach_mean"],
                      b["oracle_minus_dflt"]["delta_alive"], b["oracle_minus_dflt"]["mean"],
                      b["oracle_minus_dflt"]["ci"][0], b["oracle_minus_dflt"]["ci"][1],
                      b["selfcal_minus_oracle"]["delta_alive"], b["selfcal_minus_oracle"]["mean"],
                      b["selfcal_minus_oracle"]["ci"][0], b["selfcal_minus_oracle"]["ci"][1],
                      b["selfcal_minus_dflt"]["delta_alive"], b["selfcal_minus_dflt"]["mean"],
                      b["selfcal_minus_dflt"]["ci"][0], b["selfcal_minus_dflt"]["ci"][1]), flush=True)
        print("   ->", {k: v for k, v in judgments[kind].items() if k != "per_band"}, flush=True)

    with open("results/l2real_radius_reg.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_radius_reg.json")


if __name__ == "__main__":
    main()
