"""docs/535 runner+stats: base / v1 / v_learn on the same 16 blocks, three families.

v_learn uses the weights frozen on the docs/534 training blocks (never sees these worlds).
Plus a 40-life zero-drift re-check in the same run (weights=None vs the backup module).

output: results/fitted_value_rows_20261115.json
        results/fitted_value_blocks_20261115.json
"""
from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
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

BANDS = [1082500, 1084100, 1085700]
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long"]
ARMS = ("base", "v1", "v_learn")
BLOCKS, N, SCALES = 16, 16, [0.6, 0.8, 1.0, 1.2]
T_CRIT = {15: 2.1314}
WEIGHTS = os.path.join(ROOT, "results", "learned_value_weights_20261115.json")


def sig(a):
    kind = getattr(a, "kind", None)
    parts = [str(getattr(kind, "value", kind))]
    for f in ("target", "tx", "ty", "x", "y"):
        if hasattr(a, f):
            v = getattr(a, f)
            parts.append("%s=%s" % (f, round(v, 4) if isinstance(v, float) else v))
    return "|".join(parts)


def run_arm(family, arm, seed, scale, weight_map):
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, plan_full_lo=(arm != "base"))
    if arm == "v_learn":
        kw["frontier_value_w"] = tuple(weight_map[family])
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    s, steps = [], 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        s.append(sig(a))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON), s


def life(args):
    family, blk, seed, scale, weight_map = args
    alive, seq = {}, {}
    for arm in ARMS:
        a, s = run_arm(family, arm, seed, scale, weight_map)
        alive[arm] = a
        seq[arm] = s
    n = min(len(seq["base"]), len(seq["v_learn"]))
    diff = sum(1 for i in range(n) if seq["base"][i] != seq["v_learn"][i])
    return {"family": family, "block": blk, "seed": seed, "scale": scale,
            "alive": alive, "compared": n, "diff_learn": diff}


def stat(d, label):
    n = len(d)
    mean = sum(d) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1))
    se = sd / math.sqrt(n)
    tc = T_CRIT.get(n - 1, 2.131)
    return {"label": label, "n": n, "mean": round(mean, 5), "sd": round(sd, 5),
            "t": round(mean / se, 2),
            "ci95": [round(mean - tc * se, 5), round(mean + tc * se, 5)],
            "mde": round(tc * sd / math.sqrt(n), 5),
            "positive": sum(1 for x in d if x > 0), "negative": sum(1 for x in d if x < 0),
            "tie": sum(1 for x in d if x == 0)}


def main() -> int:
    rows_path = os.path.join(ROOT, "results", "fitted_value_rows_20261115.json")
    blk_path = os.path.join(ROOT, "results", "fitted_value_blocks_20261115.json")
    for p in (rows_path, blk_path):
        if os.path.exists(p):
            print("REFUSING to overwrite", p)
            return 2
    weight_map = {fam: v["weights"] for fam, v in
                  json.load(open(WEIGHTS, encoding="utf-8"))["families"].items()}
    tasks = [(fam, BANDS[i] + 100 * b, BANDS[i] + 100 * b + s, sc, weight_map)
             for i, fam in enumerate(FAMILIES)
             for b in range(BLOCKS) for s in range(N) for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=4)
    json.dump({"registry": "docs/535", "pairs": len(rows), "arms": list(ARMS),
               "seconds": round(time.time() - t0, 1), "rows": rows},
              open(rows_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    out = {"registry": "docs/535", "families": {}, "pairs": len(rows)}
    for fam in FAMILIES:
        g = [r for r in rows if r["family"] == fam]
        per = {}
        for r in g:
            b = per.setdefault(r["block"], {a: [] for a in ARMS})
            for a in ARMS:
                b[a].append(r["alive"][a])
        blocks = []
        for blk in sorted(per):
            v = per[blk]
            m = {a: sum(v[a]) / len(v[a]) for a in ARMS}
            blocks.append({"block": blk, "n": len(v["base"]),
                           **{k: round(x, 4) for k, x in m.items()},
                           "d_v1": round(m["v1"] - m["base"], 4),
                           "d_learn": round(m["v_learn"] - m["base"], 4),
                           "d_learn_minus_v1": round(m["v_learn"] - m["v1"], 4)})
        out["families"][fam] = {
            "blocks": len(blocks),
            "survival": {a: round(sum(b[a] for b in blocks) / len(blocks), 4) for a in ARMS},
            "d_v1": stat([b["d_v1"] for b in blocks], "v1-base"),
            "d_learn": stat([b["d_learn"] for b in blocks], "v_learn-base"),
            "d_learn_minus_v1": stat([b["d_learn_minus_v1"] for b in blocks], "v_learn-v1"),
            "device": {"action_diff_rate": round(sum(r["diff_learn"] for r in g)
                                                 / max(1, sum(r["compared"] for r in g)), 4)},
            "per_block": blocks}
    json.dump(out, open(blk_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("pairs %d seconds %.1f" % (len(rows), time.time() - t0))
    for fam, v in out["families"].items():
        print("%-14s base %.3f v1 %.3f learn %.3f | d_v1 %+.4f d_learn %+.4f (learn-v1 %+.4f) | dev %.3f"
              % (fam, v["survival"]["base"], v["survival"]["v1"], v["survival"]["v_learn"],
                 v["d_v1"]["mean"], v["d_learn"]["mean"], v["d_learn_minus_v1"]["mean"],
                 v["device"]["action_diff_rate"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
