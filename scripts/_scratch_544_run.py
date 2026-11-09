"""docs/544 runner: three arms - stride 1 (A), stride 2 at the same price (B),
stride 2 with the price matched per cell (C = 4.0 move + 1.0 passive per 2 cells).

No engine edit: only WorldConfig is replaced.  Same blocks, same seeds, paired.

output: results/stride2_blocks_20261116.json
"""
from __future__ import annotations

import dataclasses
import json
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

BANDS = {"sparse_short6": 1098100, "sparse_mid6": 1099300, "sense_long": 1100500}
BLOCKS, SEEDS = 12, 8
ARMS = {"A": (1.0, 1.5), "B": (2.0, 1.5), "C": (2.0, 4.0)}
T_CRIT = 2.201


def run(family, seed, cfg_arm):
    cfg = transfer_world(family, seed)
    stride, cost = cfg_arm
    cfg = dataclasses.replace(cfg, max_move_distance=stride, move_energy_cost=cost)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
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
    return int(steps >= HORIZON), seq


def cell(args):
    family, blk, seed = args
    out = {}
    for name, ca in ARMS.items():
        out[name] = run(family, seed, ca)
    return {"family": family, "block": blk, "seed": seed,
            "alive": {k: v[0] for k, v in out.items()},
            "seq": {k: v[1] for k, v in out.items()}}


def stat(d, label):
    n = len(d)
    mean = sum(d) / n
    sd = (sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 5), "sd": round(sd, 5),
            "t": round(mean / se, 2),
            "ci95": [round(mean - T_CRIT * se, 5), round(mean + T_CRIT * se, 5)],
            "mde": round(T_CRIT * sd / (n ** 0.5), 5),
            "positive": sum(x > 0 for x in d), "negative": sum(x < 0 for x in d),
            "tie": sum(x == 0 for x in d)}


def diffrate(a, b):
    n = min(len(a), len(b))
    if n == 0:
        return 0.0, 0
    return sum(1 for i in range(n) if a[i] != b[i]) / n, n


def main() -> int:
    out_path = os.path.join(ROOT, "results", "stride2_blocks_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, BANDS[fam] + 100 * b, BANDS[fam] + 100 * b + s)
             for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/544", "bands": BANDS, "arms": ARMS,
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 3, "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {a: sum(r["alive"][a] for r in sub if r["block"] == b)
                   / max(1, len([r for r in sub if r["block"] == b])) for a in ARMS}
               for b in blocks}
        surv = {a: round(sum(per[b][a] for b in blocks) / len(blocks), 4) for a in ARMS}
        d_ca = [per[b]["C"] - per[b]["A"] for b in blocks]
        d_ba = [per[b]["B"] - per[b]["A"] for b in blocks]
        d_cb = [per[b]["C"] - per[b]["B"] for b in blocks]
        dev = [diffrate(r["seq"]["A"], r["seq"]["C"]) for r in sub]
        out["families"][fam] = {
            "blocks": len(blocks), "survival": surv,
            "d_C_minus_A": stat(d_ca, "C-A"),
            "d_B_minus_A": stat(d_ba, "B-A"),
            "d_C_minus_B": stat(d_cb, "C-B"),
            "device": {"action_diff_rate_C_vs_A": round(sum(x[0] for x in dev) / len(dev), 4)},
            "per_block": [{"block": b, **{a: round(per[b][a], 4) for a in ARMS}} for b in blocks],
        }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-14s A %.3f B %.3f C %.3f | C-A %+.4f %s | B-A %+.4f | dev %.3f"
              % (fam, v["survival"]["A"], v["survival"]["B"], v["survival"]["C"],
                 v["d_C_minus_A"]["mean"], v["d_C_minus_A"]["ci95"],
                 v["d_B_minus_A"]["mean"], v["device"]["action_diff_rate_C_vs_A"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
