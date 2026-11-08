"""docs/478 screen: n10==1 seed plan (the middle bucket, 35.7% of seeds).

docs/469 measured n10=0 (+13.1pp) and docs/477 measured n10>=2 (+6.1pp). The middle
bucket is the missing row of the dose-response table; without it "P3 helps worse spawns
more" rests on two points and an unmeasured 36% of lives.

output: results/n10_eq1_seed_plan_20261113.json  (refuses to overwrite)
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
BANDS = [1011300, 1011400, 1011500, 1011600, 1011700, 1011800, 1011900, 1012000,
         1012100, 1012200, 1012300, 1012400, 1012500, 1012600, 1012700, 1012800,
         1012900, 1013000]
BLOCK = 16


def n10(seed):
    cfg = transfer_world(FAMILY, seed)
    env = ViabilityEnv(cfg)
    pos = env.reset().position
    return sum(1 for r in cfg.resources
               if env.resource_remaining(r.entity_id) > 0
               and math.ceil(math.hypot(r.x - pos[0], r.y - pos[1])) <= 10)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "n10_eq1_seed_plan_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    pool, hist, screened = [], {}, 0
    for band in BANDS:
        for i in range(100):
            seed = band + i
            k = n10(seed)
            hist[k] = hist.get(k, 0) + 1
            screened += 1
            if k == 1:
                pool.append({"seed": seed, "band": band})
    blocks = []
    for j in range(0, len(pool) - BLOCK + 1, BLOCK):
        chunk = pool[j:j + BLOCK]
        blocks.append({"id": "D%02d" % (len(blocks) + 1),
                       "seeds": [c["seed"] for c in chunk],
                       "bands": sorted({c["band"] for c in chunk})})
    blocks = blocks[:31]
    out = {"registry": "docs/478", "family": FAMILY, "bands": BANDS,
           "screened": screened, "n10_hist": hist, "qualifying": len(pool),
           "block_size": BLOCK, "blocks": blocks, "used_seeds": len(blocks) * BLOCK}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("screened %d | hist %s | n10=1 %d | blocks %d (used %d)"
          % (screened, dict(sorted(hist.items())), len(pool), len(blocks), out["used_seeds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
