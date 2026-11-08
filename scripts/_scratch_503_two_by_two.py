"""docs/503 runner+stats: same-block 2x2 of plan_full_lo x plan_min_lo (31 blocks).

Four cells per (block, seed, scale): (full,min) in {(0,0),(0,1),(1,0),(1,1)}.
Primary estimate: effect of min_lo at full=0  ->  (0,1) - (0,0), block level.
Secondary: effect of full_lo within each min_lo level, and their difference (interaction).

output: results/p3_2x2_rows_20261113.json
        results/p3_2x2_blocks_20261113.json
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

FAMILY = "sparse_short6"
BLOCKS = [1024000, 1024100, 1024200, 1024300, 1024400, 1024500, 1024600, 1024700,
          1024800, 1024900, 1025000, 1025100, 1025200, 1025300, 1025400, 1025500,
          1025600, 1025700, 1025800, 1025900, 1026000, 1026100, 1026200, 1026300,
          1026400, 1026500, 1026600, 1026700, 1026800, 1026900, 1027000]
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]
CELLS = [(0, 0), (0, 1), (1, 0), (1, 1)]
T_CRIT = {30: 2.0423}


def signature(a):
    kind = getattr(a, "kind", None)
    parts = [str(getattr(kind, "value", kind))]
    for f in ("target", "tx", "ty", "x", "y", "entity", "eid"):
        if hasattr(a, f):
            v = getattr(a, f)
            parts.append("%s=%s" % (f, round(v, 4) if isinstance(v, float) else v))
    return "|".join(parts)


def run_cell(full, minimum, seed, scale):
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=bool(minimum), plan_full_lo=bool(full))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    sigs = []
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        sigs.append(signature(a))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return steps, int(steps >= HORIZON), sigs


def life(args):
    blk, seed, scale = args
    out = {}
    sigs = {}
    for c in CELLS:
        steps, alive, s = run_cell(c[0], c[1], seed, scale)
        out["%d%d" % c] = alive
        sigs["%d%d" % c] = s
    n = min(len(sigs["00"]), len(sigs["10"]))
    diff = sum(1 for i in range(n) if sigs["00"][i] != sigs["10"][i])
    return {"block": blk, "seed": seed, "scale": scale, "cells": out,
            "compared": n, "diff_00_10": diff}


def stat(d, label):
    n = len(d)
    if n < 2:
        return {"label": label, "n": n}
    mean = sum(d) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1))
    se = sd / math.sqrt(n)
    tc = T_CRIT.get(n - 1, 2.0423)
    return {"label": label, "n": n, "mean": round(mean, 5), "sd": round(sd, 5),
            "t": round(mean / se, 2),
            "ci95": [round(mean - tc * se, 5), round(mean + tc * se, 5)],
            "mde": round(tc * sd / math.sqrt(n), 5),
            "positive": sum(1 for x in d if x > 0), "negative": sum(1 for x in d if x < 0),
            "tie": sum(1 for x in d if x == 0)}


def main() -> int:
    rows_path = os.path.join(ROOT, "results", "p3_2x2_rows_20261113.json")
    blk_path = os.path.join(ROOT, "results", "p3_2x2_blocks_20261113.json")
    for p in (rows_path, blk_path):
        if os.path.exists(p):
            print("REFUSING to overwrite", p)
            return 2
    t0 = time.time()
    tasks = [(blk, blk + i, sc) for blk in BLOCKS for i in range(N) for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=4)
    json.dump({"registry": "docs/503", "family": FAMILY, "cells": ["%d%d" % c for c in CELLS],
               "blocks": len(BLOCKS), "runs": len(rows) * 4,
               "seconds": round(time.time() - t0, 1), "rows": rows},
              open(rows_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    per = {}
    for r in rows:
        b = per.setdefault(r["block"], {k: [] for k in ("00", "01", "10", "11")})
        for k, v in r["cells"].items():
            b[k].append(v)
    blocks = []
    for blk in sorted(per):
        c = {k: sum(v) / len(v) for k, v in per[blk].items()}
        blocks.append({"block": blk, "n": len(per[blk]["00"]),
                       **{k: round(v, 4) for k, v in c.items()},
                       "d_min_at_full0": round(c["01"] - c["00"], 4),
                       "d_full_at_min0": round(c["10"] - c["00"], 4),
                       "d_full_at_min1": round(c["11"] - c["01"], 4)})
    d_min = [b["d_min_at_full0"] for b in blocks]
    d_full0 = [b["d_full_at_min0"] for b in blocks]
    d_full1 = [b["d_full_at_min1"] for b in blocks]
    inter = [b["d_full_at_min1"] - b["d_full_at_min0"] for b in blocks]
    out = {"registry": "docs/503", "family": FAMILY, "blocks": len(blocks),
           "survival": {k: round(sum(b[k] for b in blocks) / len(blocks), 4)
                        for k in ("00", "01", "10", "11")},
           "min_lo_at_full0": stat(d_min, "min_lo|full=0"),
           "full_lo_at_min0": stat(d_full0, "full_lo|min=0"),
           "full_lo_at_min1": stat(d_full1, "full_lo|min=1"),
           "interaction": stat(inter, "interaction"),
           "device": {"action_diff_00_10": round(sum(r["diff_00_10"] for r in rows)
                                                 / max(1, sum(r["compared"] for r in rows)), 4)},
           "per_block": blocks}
    json.dump(out, open(blk_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("runs %d blocks %d seconds %.1f" % (len(rows) * 4, len(blocks), time.time() - t0))
    print("survival", out["survival"])
    for k in ("min_lo_at_full0", "full_lo_at_min0", "full_lo_at_min1", "interaction"):
        s = out[k]
        print("%-16s mean %+.5f ci %s t %s (+%d/-%d/=%d)"
              % (k, s["mean"], s["ci95"], s["t"], s["positive"], s["negative"], s["tie"]))
    print("device %.4f" % out["device"]["action_diff_00_10"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
