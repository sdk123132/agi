"""docs/470 screen: n10=0 seed plan for the cross-density replication (sparse_8).

docs/469 found +13.1pp for plan_full_lo in the n10=0 subgroup of sparse_short6. This
screens the same subgroup in sparse_8 (8 resources vs 6, mean n10 1.90 vs 1.30) so the
result can be re-tested in a different density.

n10=0 rate is ~8.3% in sparse_8, so blocks are 8 seeds (not 16); more blocks, less
precision per block. No episode runs here - only the world is built.

output: results/n10_seed_plan_sparse8_20261113.json  (refuses to overwrite)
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

FAMILY = "sparse_8"
BANDS = [1001700, 1001800, 1001900, 1002000, 1002100, 1002200, 1002300, 1002400,
         1002500, 1002600, 1002700, 1002800, 1002900, 1003000, 1003100, 1003200,
         1003300, 1003400, 1003500, 1003600, 1003700, 1003800, 1003900, 1004000,
         1004100, 1004200, 1004300, 1004400, 1004500, 1004600]
BLOCK = 8


def n10(seed):
    cfg = transfer_world(FAMILY, seed)
    env = ViabilityEnv(cfg)
    pos = env.reset().position
    return sum(1 for r in cfg.resources
               if env.resource_remaining(r.entity_id) > 0
               and math.ceil(math.hypot(r.x - pos[0], r.y - pos[1])) <= 10)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "n10_seed_plan_sparse8_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    pool = []
    screened = 0
    for band in BANDS:
        for i in range(100):
            seed = band + i
            screened += 1
            if n10(seed) == 0:
                pool.append({"seed": seed, "band": band})
    blocks = []
    for j in range(0, len(pool) - BLOCK + 1, BLOCK):
        chunk = pool[j:j + BLOCK]
        blocks.append({"id": "M%02d" % (len(blocks) + 1),
                       "seeds": [c["seed"] for c in chunk],
                       "bands": sorted({c["band"] for c in chunk})})
    out = {"registry": "docs/470", "family": FAMILY, "bands": BANDS,
           "screened": screened, "qualifying": len(pool), "block_size": BLOCK,
           "blocks": blocks, "used_seeds": len(blocks) * BLOCK}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("screened %d | n10=0 %d (%.3f) | blocks %d x %d = %d seeds"
          % (screened, len(pool), len(pool) / screened, len(blocks), BLOCK, out["used_seeds"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
