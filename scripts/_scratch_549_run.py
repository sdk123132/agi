"""docs/549 runner: commit_steps 0 / 2 / 3 on paired blocks.

output: results/commit_blocks_20261116.json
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

BANDS = {"sparse_short6": 1108900, "sparse_mid6": 1110100, "sense_long": 1111300}
BLOCKS, SEEDS = 12, 8
ARMS = {"base": 0, "k2": 2, "k3": 3}
T_CRIT = 2.201


def run(family, seed, k):
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, commit_steps=k)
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
    return int(steps >= HORIZON), seq, int(agent.census.get("commit_hold", 0))


def cell(args):
    family, blk, seed = args
    out = {a: run(family, seed, k) for a, k in ARMS.items()}
    return {"family": family, "block": blk, "seed": seed,
            "alive": {a: out[a][0] for a in ARMS},
            "holds": {a: out[a][2] for a in ARMS},
            "seq": {a: out[a][1] for a in ARMS}}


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
    return (sum(1 for i in range(n) if a[i] != b[i]) / n if n else 0.0)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "commit_blocks_20261116b.json")
    if os.path.exists(out_path):
        print("REFUSING TO OVERWRITE", out_path)
        return 2
    tasks = [(fam, BANDS[fam] + 100 * b, BANDS[fam] + 100 * b + s)
             for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/549", "bands": BANDS, "arms": ARMS,
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 3, "families": {},
           "seed_rows": [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                          **{"alive_" + a: r["alive"][a] for a in ARMS},
                          **{"holds_" + a: r["holds"][a] for a in ARMS}} for r in rows]}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {a: sum(r["alive"][a] for r in sub if r["block"] == b)
                   / max(1, len([r for r in sub if r["block"] == b])) for a in ARMS}
               for b in blocks}
        surv = {a: round(sum(per[b][a] for b in blocks) / len(blocks), 4) for a in ARMS}
        d_c = [per[b]["k3"] - per[b]["base"] for b in blocks]
        d_b = [per[b]["k2"] - per[b]["base"] for b in blocks]
        holds = {a: round(sum(r["holds"][a] for r in sub) / len(sub), 2) for a in ARMS}
        dev = sum(diffrate(r["seq"]["base"], r["seq"]["k3"]) for r in sub) / len(sub)
        out["families"][fam] = {
            "blocks": len(blocks), "survival": surv,
            "d_k3": stat(d_c, "k3-base"), "d_k2": stat(d_b, "k2-base"),
            "device": {"holds_per_life": holds, "diff_base_vs_k3": round(dev, 4)},
            "per_block": [{"block": b, **{a: round(per[b][a], 4) for a in ARMS}} for b in blocks],
        }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-14s base %.3f k2 %.3f k3 %.3f | k3-base %+.4f %s | k2-base %+.4f | holds %.1f dev %.2f"
              % (fam, v["survival"]["base"], v["survival"]["k2"], v["survival"]["k3"],
                 v["d_k3"]["mean"], v["d_k3"]["ci95"], v["d_k2"]["mean"],
                 v["device"]["holds_per_life"]["k3"], v["device"]["diff_base_vs_k3"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
