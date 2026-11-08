"""docs/476 screen: n10>=2 seed plan (the GOOD spawn subgroup of sparse_short6).

docs/469 measured P3 in the n10=0 subgroup (+13.1pp) and nothing has measured the
opposite end. If the good spawns gain just as much, the "conditional rule" framing is
wrong and P3 is simply family-wide (docs/371: +0.0872 over 6 blocks).

Half of this screen is also a stratification check: n10>=2 should be ~35% of seeds.

output: results/n10_ge2_seed_plan_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = "sparse_short6"
BANDS = [1009300, 1009400, 1009500, 1009600, 1009700, 1009800, 1009900, 1010000,
         1010100, 1010200, 1010300, 1010400, 1010500, 1010600, 1010700, 1010800,
         1010900, 1011000, 1011100, 1011200]
BLOCK = 16


def n10(seed):
    cfg = transfer_world(FAMILY, seed)
    env = ViabilityEnv(cfg)
    pos = env.reset().position
    return sum(1 for r in cfg.resources
               if env.resource_remaining(r.entity_id) > 0
               and math.ceil(math.hypot(r.x - pos[0], r.y - pos[1])) <= 10)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "n10_ge2_seed_plan_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    pool, screened, hist = [], 0, {}
    for band in BANDS:
        for i in range(100):
            seed = band + i
            k = n10(seed)
            hist[k] = hist.get(k, 0) + 1
            screened += 1
            if k >= 2:
                pool.append({"seed": seed, "band": band, "n10": k})
    blocks = []
    for j in range(0, len(pool) - BLOCK + 1, BLOCK):
        chunk = pool[j:j + BLOCK]
        blocks.append({"id": "G%02d" % (len(blocks) + 1),
                       "seeds": [c["seed"] for c in chunk],
                       "bands": sorted({c["band"] for c in chunk})})
    blocks = blocks[:31]
    out = {"registry": "docs/476", "family": FAMILY, "bands": BANDS,
           "screened": screened, "n10_hist": hist, "qualifying": len(pool),
           "block_size": BLOCK, "blocks": blocks, "used_seeds": len(blocks) * BLOCK}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("screened %d | n10 hist %s | qualifying %d | blocks %d (used %d)"
          % (screened, dict(sorted(hist.items())), len(pool), len(blocks), out["used_seeds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
