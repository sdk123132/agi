"""docs/483 screen: sparse_8 seeds with n10 >= 2 (the last point of the two-family shape).

docs/471: sparse_8 n10=0 -> +3.5pp; docs/482: n10=1 -> +1.7pp (undecidable). The n10>=2 row
closes the shape; if it is also ~2-3pp the family is flat, in contrast with the sparse_short6
inverted U.

output: results/sparse8_ge2_plan_20261113.json  (refuses to overwrite)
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
BANDS = [1015900, 1016000, 1016100, 1016200, 1016300, 1016400, 1016500, 1016600,
         1016700, 1016800, 1016900, 1017000, 1017100, 1017200, 1017300, 1017400]
BLOCK = 16


def n10(seed):
    cfg = transfer_world(FAMILY, seed)
    env = ViabilityEnv(cfg)
    pos = env.reset().position
    return sum(1 for r in cfg.resources
               if env.resource_remaining(r.entity_id) > 0
               and math.ceil(math.hypot(r.x - pos[0], r.y - pos[1])) <= 10)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "sparse8_ge2_plan_20261113.json")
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
            if k >= 2:
                pool.append({"seed": seed, "band": band, "n10": k})
    blocks = []
    for j in range(0, len(pool) - BLOCK + 1, BLOCK):
        chunk = pool[j:j + BLOCK]
        blocks.append({"id": "F%02d" % (len(blocks) + 1),
                       "seeds": [c["seed"] for c in chunk],
                       "bands": sorted({c["band"] for c in chunk})})
    blocks = blocks[:31]
    out = {"registry": "docs/483", "family": FAMILY, "bands": BANDS,
           "screened": screened, "n10_hist": hist, "qualifying": len(pool),
           "block_size": BLOCK, "blocks": blocks, "used_seeds": len(blocks) * BLOCK}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("screened %d | hist %s | n10>=2 %d | blocks %d"
          % (screened, dict(sorted(hist.items())), len(pool), len(blocks)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
