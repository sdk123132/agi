"""docs/515 runner+stats: the 2x3 grid of sensor radius x food chunk size.

Three variants x 31 blocks x 32 seeds x 4 scales x 2 arms = 11,904 pairs.
Each variant is judged on its own block-level delta; nothing is pooled.

output: results/radius_grid_rows_20261115.json
        results/radius_grid_blocks_20261115.json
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

VARIANTS = {
    "sparse_short4": [1036400 + 100 * i for i in range(31)],
    "sparse_mid4": [1039500 + 100 * i for i in range(31)],
    "sparse_mid6": [1042600 + 100 * i for i in range(31)],
}
N, SCALES = 32, [0.6, 0.8, 1.0, 1.2]
T_CRIT = {30: 2.0423}


def signature(a):
    kind = getattr(a, "kind", None)
    parts = [str(getattr(kind, "value", kind))]
    for f in ("target", "tx", "ty", "x", "y", "entity", "eid"):
        if hasattr(a, f):
            v = getattr(a, f)
            parts.append("%s=%s" % (f, round(v, 4) if isinstance(v, float) else v))
    return "|".join(parts)


def run_arm(family, arm, seed, scale):
    cfg = transfer_world(family, seed)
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
    return steps, int(steps >= HORIZON), sigs


def life(args):
    family, blk, seed, scale = args
    bs, ba, bsig = run_arm(family, "base", seed, scale)
    ps, pa, psig = run_arm(family, "p3", seed, scale)
    n = min(len(bsig), len(psig))
    diff = sum(1 for i in range(n) if bsig[i] != psig[i])
    return {"family": family, "block": blk, "seed": seed, "scale": scale,
            "base_alive": ba, "p3_alive": pa, "compared": n, "diff": diff}


def binom_two(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n)


def main() -> int:
    rows_path = os.path.join(ROOT, "results", "radius_grid_rows_20261115.json")
    blk_path = os.path.join(ROOT, "results", "radius_grid_blocks_20261115.json")
    for p in (rows_path, blk_path):
        if os.path.exists(p):
            print("REFUSING to overwrite", p)
            return 2
    tasks = [(fam, blk, blk + i, sc) for fam, blocks in VARIANTS.items()
             for blk in blocks for i in range(N) for sc in SCALES]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(life, tasks, chunksize=8)
    json.dump({"registry": "docs/515", "variants": VARIANTS, "pairs": len(rows),
               "seconds": round(time.time() - t0, 1), "rows": rows},
              open(rows_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    out = {"registry": "docs/515", "variants": {}}
    for fam in VARIANTS:
        g = [r for r in rows if r["family"] == fam]
        per = {}
        for r in g:
            b = per.setdefault(r["block"], {"base": [], "p3": []})
            b["base"].append(r["base_alive"])
            b["p3"].append(r["p3_alive"])
        blocks = []
        for blk in sorted(per):
            v = per[blk]
            b = sum(v["base"]) / len(v["base"])
            p = sum(v["p3"]) / len(v["p3"])
            blocks.append({"block": blk, "n": len(v["base"]), "base": round(b, 4),
                           "p3": round(p, 4), "delta": round(p - b, 4)})
        d = [b["delta"] for b in blocks]
        n = len(d)
        mean = sum(d) / n
        sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1))
        se = sd / math.sqrt(n)
        tc = T_CRIT[n - 1]
        pos, neg, tie = (sum(1 for x in d if x > 0), sum(1 for x in d if x < 0),
                         sum(1 for x in d if x == 0))
        out["variants"][fam] = {
            "blocks": n, "pairs": len(g),
            "survival": {"base": round(sum(b["base"] for b in blocks) / n, 4),
                         "p3": round(sum(b["p3"] for b in blocks) / n, 4)},
            "block_delta": {"mean": round(mean, 5), "sd": round(sd, 5), "se": round(se, 5),
                            "t": round(mean / se, 2),
                            "ci95": [round(mean - tc * se, 5), round(mean + tc * se, 5)],
                            "mde": round(tc * sd / math.sqrt(n), 5)},
            "signs": {"positive": pos, "negative": neg, "tie": tie,
                      "p_two_sided": round(binom_two(min(pos, neg), pos + neg), 5)},
            "device": {"action_diff_rate": round(sum(r["diff"] for r in g)
                                                 / max(1, sum(r["compared"] for r in g)), 4)},
            "per_block": blocks}
    json.dump(out, open(blk_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("pairs %d seconds %.1f" % (len(rows), time.time() - t0))
    for fam, v in out["variants"].items():
        bd = v["block_delta"]
        print("%-15s base %.3f p3 %.3f | delta %+.5f ci [%+.5f,%+.5f] mde %.5f | +%d/-%d | dev %.3f"
              % (fam, v["survival"]["base"], v["survival"]["p3"], bd["mean"],
                 bd["ci95"][0], bd["ci95"][1], bd["mde"],
                 v["signs"]["positive"], v["signs"]["negative"], v["device"]["action_diff_rate"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
