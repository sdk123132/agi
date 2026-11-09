"""docs/553 runner: tie_mode off / coverage / random-placebo, paired blocks.

output: results/tiebreak_blocks_20261116.json
"""
from __future__ import annotations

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

BANDS = {"sparse_short6": 1115800, "sparse_mid6": 1117000, "sense_long": 1118200}
BLOCKS, SEEDS = 12, 8
ARMS = {"base": "off", "coverage": "coverage", "placebo": "random"}
T_CRIT = 2.201


def run(family, seed, mode):
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, tie_mode=mode)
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
    return int(steps >= HORIZON), seq, int(agent.census.get("tiebreak_fired", 0))


def cell(args):
    family, blk, seed = args
    out = {a: run(family, seed, m) for a, m in ARMS.items()}
    return {"family": family, "block": blk, "seed": seed,
            "alive": {a: out[a][0] for a in ARMS},
            "fires": {a: out[a][2] for a in ARMS},
            "seq": {a: out[a][1] for a in ARMS}}


def stat(d, label):
    n = len(d)
    mean = sum(d) / n
    sd = (sum((x - mean) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / (n ** 0.5)
    return {"label": label, "n": n, "mean": round(mean, 5), "sd": round(sd, 5),
            "t": round(mean / se, 2) if se else None,
            "ci95": [round(mean - T_CRIT * se, 5), round(mean + T_CRIT * se, 5)] if se else [round(mean, 5), round(mean, 5)],
            "mde": round(T_CRIT * sd / (n ** 0.5), 5),
            "positive": sum(x > 0 for x in d), "negative": sum(x < 0 for x in d),
            "tie": sum(x == 0 for x in d)}


def diffrate(a, b):
    n = min(len(a), len(b))
    return (sum(1 for i in range(n) if a[i] != b[i]) / n if n else 0.0)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "tiebreak_blocks_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, BANDS[fam] + 100 * b, BANDS[fam] + 100 * b + s)
             for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/553", "bands": BANDS, "arms": ARMS,
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 3, "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {a: sum(r["alive"][a] for r in sub if r["block"] == b)
                   / max(1, len([r for r in sub if r["block"] == b])) for a in ARMS}
               for b in blocks}
        surv = {a: round(sum(per[b][a] for b in blocks) / len(blocks), 4) for a in ARMS}
        d_cov = [per[b]["coverage"] - per[b]["base"] for b in blocks]
        d_pla = [per[b]["placebo"] - per[b]["base"] for b in blocks]
        steps_total = sum(len(r["seq"]["base"]) for r in sub)
        fires = sum(r["fires"]["coverage"] for r in sub)
        iters = sum(min(len(r["seq"]["base"]), len(r["seq"]["coverage"])) for r in sub)
        dev = sum(diffrate(r["seq"]["base"], r["seq"]["coverage"]) for r in sub) / len(sub)
        out["families"][fam] = {
            "blocks": len(blocks), "survival": surv,
            "d_coverage": stat(d_cov, "cov-base"), "d_placebo": stat(d_pla, "pla-base"),
            "device": {"fire_rate_per_iter": round(fires / max(1, iters), 4),
                       "fires_per_life": round(fires / len(sub), 2),
                       "diff_base_vs_cov": round(dev, 4)},
            "per_block": [{"block": b, **{a: round(per[b][a], 4) for a in ARMS}} for b in blocks],
            "seed_rows": [{"block": r["block"], "seed": r["seed"],
                           **{"alive_" + a: r["alive"][a] for a in ARMS},
                           "fires_cov": r["fires"]["coverage"]} for r in sub],
        }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-14s base %.3f cov %.3f pla %.3f | cov-base %+.4f %s | pla-base %+.4f | fire %.3f dev %.3f"
              % (fam, v["survival"]["base"], v["survival"]["coverage"], v["survival"]["placebo"],
                 v["d_coverage"]["mean"], v["d_coverage"]["ci95"],
                 v["d_placebo"]["mean"], v["device"]["fire_rate_per_iter"],
                 v["device"]["diff_base_vs_cov"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
