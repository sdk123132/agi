"""docs/483 runner + stats: P3 A/B in sparse_8 / n10>=2, with block-level summary.

Writes both the rows and the block statistics in one pass, so the two artefacts cannot
drift apart:
  results/p3_sparse8_ge2_rows_20261113.json
  results/p3_sparse8_ge2_blocks_20261113.json

output refuses to overwrite either file.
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

FAMILY = "sparse_8"
SCALES = [0.6, 0.8, 1.0, 1.2]
T_CRIT = {30: 2.0423}
REF = (0.03499, 0.08808 / math.sqrt(50))


def signature(a):
    kind = getattr(a, "kind", None)
    parts = [str(getattr(kind, "value", kind))]
    for f in ("target", "tx", "ty", "x", "y", "entity", "eid"):
        if hasattr(a, f):
            v = getattr(a, f)
            parts.append("%s=%s" % (f, round(v, 4) if isinstance(v, float) else v))
    return "|".join(parts)


def run_arm(arm, seed, scale):
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           plan_full_lo=(arm == "p3"))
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
    return {"steps": steps, "alive": int(steps >= HORIZON), "sigs": sigs}


def life(args):
    blk, seed, scale = args
    base = run_arm("base", seed, scale)
    p3 = run_arm("p3", seed, scale)
    n = min(len(base["sigs"]), len(p3["sigs"]))
    diff = sum(1 for i in range(n) if base["sigs"][i] != p3["sigs"][i])
    return {"block": blk, "seed": seed, "scale": scale,
            "base_alive": base["alive"], "p3_alive": p3["alive"],
            "compared": n, "diff": diff}


def binom_two(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n)


def main() -> int:
    rows_path = os.path.join(ROOT, "results", "p3_sparse8_ge2_rows_20261113.json")
    blk_path = os.path.join(ROOT, "results", "p3_sparse8_ge2_blocks_20261113.json")
    for p in (rows_path, blk_path):
        if os.path.exists(p):
            print("REFUSING to overwrite", p)
            return 2
    plan = json.load(open(os.path.join(ROOT, "results", "sparse8_ge2_plan_20261113.json"),
                          encoding="utf-8"))
    blocks = plan["blocks"]
    t0 = time.time()
    tasks = [(b["id"], seed, sc) for b in blocks for seed in b["seeds"] for sc in SCALES]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    json.dump({"registry": "docs/483", "family": FAMILY, "subgroup": "n10>=2",
               "blocks": len(blocks), "pairs": len(rows),
               "seconds": round(time.time() - t0, 1), "rows": rows},
              open(rows_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    per = {}
    for r in rows:
        b = per.setdefault(r["block"], {"base": [], "p3": []})
        b["base"].append(r["base_alive"])
        b["p3"].append(r["p3_alive"])
    per_block = []
    for blk in sorted(per):
        v = per[blk]
        b = sum(v["base"]) / len(v["base"])
        p = sum(v["p3"]) / len(v["p3"])
        per_block.append({"block": blk, "n": len(v["base"]), "base": round(b, 4),
                          "p3": round(p, 4), "delta": round(p - b, 4)})
    d = [b["delta"] for b in per_block]
    n = len(d)
    mean = sum(d) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1))
    se = sd / math.sqrt(n)
    tc = T_CRIT[n - 1]
    pos, neg, tie = (sum(1 for x in d if x > 0), sum(1 for x in d if x < 0),
                     sum(1 for x in d if x == 0))
    out = {"registry": "docs/483", "family": FAMILY, "subgroup": "n10>=2",
           "blocks": n, "pairs": len(rows),
           "survival": {"base": round(sum(b["base"] for b in per_block) / n, 4),
                        "p3": round(sum(b["p3"] for b in per_block) / n, 4)},
           "block_delta": {"mean": round(mean, 5), "sd": round(sd, 5), "se": round(se, 5),
                           "t": round(mean / se, 2), "df": n - 1,
                           "ci95": [round(mean - tc * se, 5), round(mean + tc * se, 5)],
                           "mde": round(tc * sd / math.sqrt(n), 5)},
           "signs": {"positive": pos, "negative": neg, "tie": tie,
                     "p_two_sided": round(binom_two(min(pos, neg), pos + neg), 5)},
           "device": {"action_diff_rate": round(sum(r["diff"] for r in rows)
                                                / max(1, sum(r["compared"] for r in rows)), 4)},
           "shape_test": {"ref_n10_0": REF[0], "ref_se": round(REF[1], 5),
                          "z_vs_n10_0": round((mean - REF[0]) / math.sqrt(REF[1] ** 2 + se ** 2), 2)},
           "per_block": per_block}
    json.dump(out, open(blk_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("pairs %d blocks %d seconds %.1f" % (len(rows), n, time.time() - t0))
    print("delta mean %+.5f sd %.5f t %.2f ci %s mde %.5f"
          % (mean, sd, out["block_delta"]["t"], out["block_delta"]["ci95"],
             out["block_delta"]["mde"]))
    print("signs +%d -%d =%d p_two %.5f | device %.4f | z vs n10=0 %.2f"
          % (pos, neg, tie, out["signs"]["p_two_sided"], out["device"]["action_diff_rate"],
             out["shape_test"]["z_vs_n10_0"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
