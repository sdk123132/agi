"""docs/546 runner: arbitration headroom.

Arms: base (no hook), force_chain (hook -> -1), force_front (hook -> +1).
The hook only fires when a frontier target exists, so the device rate tells
whether an arm actually changed decisions.  No engine edit.

output: results/arbitration_headroom_20261116.json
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

BANDS = {"sparse_short6": 1101700, "sparse_mid6": 1102900, "sense_long": 1104100}
BLOCKS, SEEDS = 12, 8
ARMS = ("base", "force_chain", "force_front")
T_CRIT = 2.201


def run(family, seed, arm):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if arm == "force_chain":
        kw["plan_hook"] = lambda c, f, a: -1.0
    elif arm == "force_front":
        kw["plan_hook"] = lambda c, f, a: 1.0
    agent = CuriosityAgent(cfg, **kw)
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
    out = {a: run(family, seed, a) for a in ARMS}
    return {"family": family, "block": blk, "seed": seed,
            "alive": {a: out[a][0] for a in ARMS},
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
    return (sum(1 for i in range(n) if a[i] != b[i]) / n if n else 0.0), n


def main() -> int:
    out_path = os.path.join(ROOT, "results", "arbitration_headroom_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, BANDS[fam] + 100 * b, BANDS[fam] + 100 * b + s)
             for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    out = {"registry": "docs/546", "bands": BANDS, "arms": list(ARMS),
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * len(ARMS),
           "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per = {b: {a: sum(r["alive"][a] for r in sub if r["block"] == b)
                   / max(1, len([r for r in sub if r["block"] == b])) for a in ARMS}
               for b in blocks}
        surv = {a: round(sum(per[b][a] for b in blocks) / len(blocks), 4) for a in ARMS}
        d_b = [per[b]["force_chain"] - per[b]["base"] for b in blocks]
        d_c = [per[b]["force_front"] - per[b]["base"] for b in blocks]
        dev_b = [diffrate(r["seq"]["base"], r["seq"]["force_chain"]) for r in sub]
        dev_c = [diffrate(r["seq"]["base"], r["seq"]["force_front"]) for r in sub]
        out["families"][fam] = {
            "blocks": len(blocks), "survival": surv,
            "d_force_chain": stat(d_b, "B-A"),
            "d_force_front": stat(d_c, "C-A"),
            "device": {"diff_base_vs_chain": round(sum(x[0] for x in dev_b) / len(dev_b), 4),
                       "diff_base_vs_front": round(sum(x[0] for x in dev_c) / len(dev_c), 4)},
            "per_block": [{"block": b, **{a: round(per[b][a], 4) for a in ARMS}} for b in blocks],
        }
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-14s base %.3f chain %.3f front %.3f | B-A %+.4f %s | C-A %+.4f %s | dev %.2f/%.2f"
              % (fam, v["survival"]["base"], v["survival"]["force_chain"], v["survival"]["force_front"],
                 v["d_force_chain"]["mean"], v["d_force_chain"]["ci95"],
                 v["d_force_front"]["mean"], v["d_force_front"]["ci95"],
                 v["device"]["diff_base_vs_chain"], v["device"]["diff_base_vs_front"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
