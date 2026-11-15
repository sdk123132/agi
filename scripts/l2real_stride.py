"""docs/130 — the SECOND body constant: can the agent measure its own stride?

docs/126-129 did the reach (interaction_radius). The stride
(max_move_distance) is a different beast: the planner divides EVERY distance by
it, so a wrong value mis-prices every journey, not every meal. The measurement
channel is also different: a move that gets clamped reveals the stride exactly,
because positions are exact (no observation noise). So the prediction is: one
probe suffices, and the calibrated arm should EQUAL the oracle arm bit-for-bit
in behaviour from the moment of measurement.

Families (layout/count/cost identical, only max_move_distance moves):
  stride_short 0.7   (prior 1.0 is 43% too big: plans one step where two are needed)
  same_density 1.0
  stride_long 1.4    (prior 1.0 too small; and a long leg can OVERSHOOT the
                      reach radius 1.0 - so this family may have no headroom)

Arms: dflt (plans with 1.0), oracle_cfg (plans with the truth), selfcal (prior
1.0, measures). Fresh bands 810000 / 820000.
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
FAMILIES = [("stride_short", 0.7), ("same_density", 1.0), ("stride_long", 1.4)]
BANDS = {"A": 810_000, "B": 820_000}
if os.environ.get("STRIDE_BANDS"):
    _a, _b = [int(x) for x in os.environ["STRIDE_BANDS"].split(",")]
    BANDS = {"A": _a, "B": _b}
OUT = os.environ.get("STRIDE_OUT", "results/l2real_stride.json")
N = 400
ARMS = ("dflt", "oracle_cfg", "selfcal")


def run_episode(task):
    arm, kind, seed = task
    cfg = transfer_world(kind, seed)
    prior = None if arm == "oracle_cfg" else 1.0
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=dict(DEFAULT_THETA),
                           cal_stride=(arm == "selfcal"), stride_prior=prior)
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
    return steps, float(agent.stride), agent.stride_measured is not None


def paired(a, b):
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    rng = np.random.default_rng(20261105)
    idx = rng.integers(0, len(d), size=(20000, len(d)))
    means = d[idx].mean(axis=1)
    return {"delta_alive": float((np.asarray(a) >= HORIZON).mean()
                                 - (np.asarray(b) >= HORIZON).mean()),
            "mean": float(d.mean()),
            "ci": [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))],
            "wins": int((d > 0).sum()), "losses": int((d < 0).sum()),
            "ties": int((d == 0).sum())}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "8"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "families": {}, "P0": {}, "P": {}}

    # P0.1 baseline invariance
    z = np.load("results/l2real_exhaustive_reg_same_density.npz")["mat"]
    mine = []
    for i in range(40):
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
    out["P0"]["default_bit_identical"] = z[2640][:40].tolist() == mine

    base = transfer_world("same_density", 810_000)
    short = transfer_world("stride_short", 810_000)
    long_ = transfer_world("stride_long", 810_000)
    diffs = {}
    for f in base.__dataclass_fields__:
        a, b, c = getattr(base, f), getattr(short, f), getattr(long_, f)
        if a != b or a != c:
            diffs[f] = [str(a), str(b), str(c)]
    out["P0"]["differing_fields"] = diffs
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
                    "stride_mean": float(np.mean([r[1] for r in rows])),
                    "measured_frac": float(np.mean([r[2] for r in rows])),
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
                "stride_err": abs(b["selfcal"]["stride_mean"] - truth),
            }
        judgments[kind] = {
            "has_headroom_both_bands": all(v["headroom"] for v in per.values()),
            "P2_noninferior": all(v["noninferior"] for v in per.values()),
            "P3_beats_prior": all(v["beats_prior"] for v in per.values()),
            "P4_stride_ok": all(v["stride_err"] <= 0.05 for v in per.values()),
            "per_band": per,
        }
    out["P"] = judgments

    for kind, _ in FAMILIES:
        print("==", kind, flush=True)
        for band in BANDS:
            b = out["families"][kind][band]
            print("  [%s] dflt %.3f oracle %.3f selfcal %.3f (stride %.2f, measured %.2f) | "
                  "o-d %+.3f %+.1f[%+.1f,%+.1f] | s-o %+.3f %+.1f[%+.1f,%+.1f] | "
                  "s-d %+.3f %+.1f[%+.1f,%+.1f]" % (
                      band, b["dflt"]["alive"], b["oracle_cfg"]["alive"], b["selfcal"]["alive"],
                      b["selfcal"]["stride_mean"], b["selfcal"]["measured_frac"],
                      b["oracle_minus_dflt"]["delta_alive"], b["oracle_minus_dflt"]["mean"],
                      b["oracle_minus_dflt"]["ci"][0], b["oracle_minus_dflt"]["ci"][1],
                      b["selfcal_minus_oracle"]["delta_alive"], b["selfcal_minus_oracle"]["mean"],
                      b["selfcal_minus_oracle"]["ci"][0], b["selfcal_minus_oracle"]["ci"][1],
                      b["selfcal_minus_dflt"]["delta_alive"], b["selfcal_minus_dflt"]["mean"],
                      b["selfcal_minus_dflt"]["ci"][0], b["selfcal_minus_dflt"]["ci"][1]), flush=True)
        print("   ->", {k: v for k, v in judgments[kind].items() if k != "per_band"}, flush=True)

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
