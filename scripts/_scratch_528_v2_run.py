"""docs/528 runner+stats: three arms (base / v1 / v2) on the same 16 blocks, five families.

Arms differ only in two flags:
  base : plan_full_lo=False
  v1   : plan_full_lo=True,  frontier_value_v2=False   (the old value)
  v2   : plan_full_lo=True,  frontier_value_v2=True    (docs/528 calibration)

Per-family block-level deltas: v1-base, v2-base, and v2-v1 (the calibration effect).

output: results/frontier_v2_rows_20261115.json
        results/frontier_v2_blocks_20261115.json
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

BANDS = [1060100, 1061700, 1063300, 1064900, 1066500]
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long", "sparse_short", "sparse_mid"]
BLOCKS, N, SCALES = 16, 16, [0.6, 0.8, 1.0, 1.2]
T_CRIT = {15: 2.1314}


def signature(a):
    kind = getattr(a, "kind", None)
    parts = [str(getattr(kind, "value", kind))]
    for f in ("target", "tx", "ty", "x", "y"):
        if hasattr(a, f):
            v = getattr(a, f)
            parts.append("%s=%s" % (f, round(v, 4) if isinstance(v, float) else v))
    return "|".join(parts)


def run_arm(family, arm, seed, scale):
    cfg = transfer_world(family, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           plan_full_lo=(arm != "base"),
                           frontier_value_v2=(arm == "v2"))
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
    family, blk, seed, scale = args
    out, sig = {}, {}
    for arm in ("base", "v1", "v2"):
        steps, alive, s = run_arm(family, arm, seed, scale)
        out[arm] = alive
        sig[arm] = s
    n = min(len(sig["base"]), len(sig["v2"]))
    diff = sum(1 for i in range(n) if sig["base"][i] != sig["v2"][i])
    return {"family": family, "block": blk, "seed": seed, "scale": scale,
            "alive": out, "compared": n, "diff_v2": diff}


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
    rows_path = os.path.join(ROOT, "results", "frontier_v2_rows_20261115.json")
    blk_path = os.path.join(ROOT, "results", "frontier_v2_blocks_20261115.json")
    for p in (rows_path, blk_path):
        if os.path.exists(p):
            print("REFUSING to overwrite", p)
            return 2
    tasks = [(fam, BANDS[i] + 100 * b, BANDS[i] + 100 * b + s, sc)
             for i, fam in enumerate(FAMILIES)
             for b in range(BLOCKS) for s in range(N) for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=4)
    json.dump({"registry": "docs/528", "pairs": len(rows), "arms": ["base", "v1", "v2"],
               "seconds": round(time.time() - t0, 1), "rows": rows},
              open(rows_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    out = {"registry": "docs/528", "families": {}, "pairs": len(rows)}
    for fam in FAMILIES:
        g = [r for r in rows if r["family"] == fam]
        per = {}
        for r in g:
            b = per.setdefault(r["block"], {"base": [], "v1": [], "v2": [], "diff": 0, "cmp": 0})
            for arm in ("base", "v1", "v2"):
                b[arm].append(r["alive"][arm])
            b["diff"] += r["diff_v2"]
            b["cmp"] += r["compared"]
        blocks = []
        for blk in sorted(per):
            v = per[blk]
            m = {arm: sum(v[arm]) / len(v[arm]) for arm in ("base", "v1", "v2")}
            blocks.append({"block": blk, "n": len(v["base"]),
                           **{k: round(x, 4) for k, x in m.items()},
                           "d_v1": round(m["v1"] - m["base"], 4),
                           "d_v2": round(m["v2"] - m["base"], 4),
                           "d_v2_minus_v1": round(m["v2"] - m["v1"], 4)})
        out["families"][fam] = {
            "blocks": len(blocks),
            "survival": {arm: round(sum(b[arm] for b in blocks) / len(blocks), 4)
                         for arm in ("base", "v1", "v2")},
            "d_v1": stat([b["d_v1"] for b in blocks], "v1-base"),
            "d_v2": stat([b["d_v2"] for b in blocks], "v2-base"),
            "d_v2_minus_v1": stat([b["d_v2_minus_v1"] for b in blocks], "v2-v1"),
            "device": {"action_diff_rate": round(sum(r["diff_v2"] for r in g)
                                                 / max(1, sum(r["compared"] for r in g)), 4)},
            "per_block": blocks}
    json.dump(out, open(blk_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("pairs %d seconds %.1f" % (len(rows), time.time() - t0))
    for fam, v in out["families"].items():
        print("%-13s base %.3f v1 %.3f v2 %.3f | d_v1 %+.4f d_v2 %+.4f (v2-v1 %+.4f) | dev %.3f"
              % (fam, v["survival"]["base"], v["survival"]["v1"], v["survival"]["v2"],
                 v["d_v1"]["mean"], v["d_v2"]["mean"], v["d_v2_minus_v1"]["mean"],
                 v["device"]["action_diff_rate"]))
    d1 = [v["d_v1"]["mean"] for v in out["families"].values()]
    d2 = [v["d_v2"]["mean"] for v in out["families"].values()]
    print("spread d_v1 %.4f | spread d_v2 %.4f" % (max(d1) - min(d1), max(d2) - min(d2)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
