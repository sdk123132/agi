"""docs/581 runner: replicate cells on a fresh 24-block short6 band."""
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

BAND, BLOCKS, SEEDS = 1179600, 24, 8
ARMS = {"A": ("value", False), "B": ("cells", False), "D": ("cells", True)}
T_CRIT = 2.069


def run(seed, pick, full_lo):
    cfg = transfer_world("sparse_short6", seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, plan_full_lo=full_lo)
    if pick != "value":
        kw.update(frontier_pick=pick)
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
    b, s = args
    out = {k: run(BAND + 100 * b + s, p, f) for k, (p, f) in ARMS.items()}
    return {"block": b, "seed": s, "alive": {k: v[0] for k, v in out.items()},
            "seq": {k: v[1] for k, v in out.items()}}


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
    out_path = os.path.join(ROOT, "results", "short6_pick_replicate_20261117.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(b, s) for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=2)
    blocks = sorted({r["block"] for r in rows})
    per = {b: {k: sum(r["alive"][k] for r in rows if r["block"] == b)
               / max(1, len([r for r in rows if r["block"] == b])) for k in ARMS}
           for b in blocks}
    dB = [per[b]["B"] - per[b]["A"] for b in blocks]
    dD = [per[b]["D"] - per[b]["A"] for b in blocks]
    out = {"registry": "docs/581", "band": BAND, "blocks": BLOCKS, "arms": list(ARMS),
           "seconds": round(time.time() - t0, 1), "lives": len(rows) * 3,
           "survival": {k: round(sum(per[b][k] for b in blocks) / len(blocks), 4) for k in ARMS},
           "B_A": stat(dB, "cells-value"), "D_A": stat(dD, "cells+p3-value"),
           "device": {"diff": round(sum(diffrate(r["seq"]["A"], r["seq"]["B"])
                                        for r in rows) / len(rows), 4)},
           "per_block": [{"block": b, **{k: round(per[b][k], 4) for k in ARMS}} for b in blocks],
           "seed_rows": [{"block": r["block"], "seed": r["seed"],
                          **{"alive_" + k: r["alive"][k] for k in ARMS}} for r in rows]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ("survival", "B_A", "D_A", "device", "seconds")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
