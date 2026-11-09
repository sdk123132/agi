"""docs/565 runner: density prior carried across generations.

f_b = 0.75 + 0.25*sin(2*pi*b/12); n_b = round(24*f_b); resources subsampled.
prior k = 50 * n_b / 400. Arms: default 3.0, memory k(b-1), truth k(b).

output: results/l3_density_prior_20261117.json
"""
from __future__ import annotations

import dataclasses
import json
import math
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BANDS = {"sparse_mid6": 1138800, "sense_long": 1141200}
BLOCKS, SEEDS = 24, 8
ARMS = ("default", "memory", "truth")
T_CRIT = 2.069


def n_of(b):
    f = 0.75 + 0.25 * math.sin(2.0 * math.pi * b / 12.0)
    return max(6, int(round(24 * f)))


def k_of(n):
    return 50.0 * n / 400.0


def run(family, seed, arm, b):
    n = n_of(b)
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, resources=tuple(cfg.resources[:n]))
    prior = {"default": 3.0,
             "memory": k_of(n_of(b - 1) if b > 0 else 24),
             "truth": k_of(n)}[arm]
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, rho_prior_counts=prior)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    seq, steps = [], 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        seq.append((a.kind.value, round(a.dx, 4), round(a.dy, 4)))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON), seq, round(float(agent.rho_hat()), 4)


def cell(args):
    family, b, seed = args
    out = {a: run(family, seed, a, b) for a in ARMS}
    return {"family": family, "block": b, "seed": seed,
            "alive": {a: out[a][0] for a in ARMS},
            "rho_end": {a: out[a][2] for a in ARMS},
            "seq": {a: out[a][1] for a in ARMS}}


def stat(d, label):
    n = len(d)
    mean = sum(d) / n
    sd = (sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 5), "sd": round(sd, 5),
            "t": round(mean / se, 2) if se else None,
            "ci95": [round(mean - T_CRIT * se, 5), round(mean + T_CRIT * se, 5)] if se else [round(mean, 5)] * 2,
            "mde": round(T_CRIT * sd / (n ** 0.5), 5),
            "positive": sum(x > 0 for x in d), "negative": sum(x < 0 for x in d),
            "tie": sum(x == 0 for x in d)}


def diffrate(a, b):
    n = min(len(a), len(b))
    return (sum(1 for i in range(n) if a[i] != b[i]) / n if n else 0.0)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "l3_density_prior_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, b, BANDS[fam] + 100 * b + s)
             for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/565", "bands": BANDS, "blocks": BLOCKS, "arms": list(ARMS),
           "schedule_n": [n_of(b) for b in range(BLOCKS)],
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 3, "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {a: sum(r["alive"][a] for r in sub if r["block"] == b)
                   / max(1, len([r for r in sub if r["block"] == b])) for a in ARMS}
               for b in blocks}
        surv = {a: round(sum(per[b][a] for b in blocks) / len(blocks), 4) for a in ARMS}
        d_c = [per[b]["truth"] - per[b]["default"] for b in blocks]
        d_b = [per[b]["memory"] - per[b]["default"] for b in blocks]
        dev = sum(diffrate(r["seq"]["default"], r["seq"]["truth"]) for r in sub) / len(sub)
        out["families"][fam] = {
            "blocks": len(blocks), "survival": surv,
            "d_truth": stat(d_c, "truth-default"), "d_memory": stat(d_b, "memory-default"),
            "device": {"diff_default_truth": round(dev, 4),
                       "rho_end": {a: round(sum(r["rho_end"][a] for r in sub) / len(sub), 4)
                                   for a in ARMS}},
            "per_block": [{"block": b, **{a: round(per[b][a], 4) for a in ARMS}} for b in blocks],
            "seed_rows": [{"block": r["block"], "seed": r["seed"],
                           **{"alive_" + a: r["alive"][a] for a in ARMS}} for r in sub],
        }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-14s default %.3f memory %.3f truth %.3f | M %+.4f %s | T %+.4f %s | dev %.2f"
              % (fam, v["survival"]["default"], v["survival"]["memory"], v["survival"]["truth"],
                 v["d_memory"]["mean"], v["d_memory"]["ci95"],
                 v["d_truth"]["mean"], v["d_truth"]["ci95"],
                 v["device"]["diff_default_truth"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
