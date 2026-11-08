"""docs/481 screen: sparse_8 seeds whose spawn has exactly ONE stocked resource within 10 steps.

docs/479 found an inverted U in sparse_short6 (13.1 / 22.7 / 6.1 pp) and docs/480 explained
it as "use it up, then leave". docs/471 only measured sparse_8 at n10=0 (+3.5pp), so the
question is whether the middle bucket is also the peak in a denser family.

output: results/n10_eq1_sparse8_plan_20261113.json  (refuses to overwrite)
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
BANDS = [1014300, 1014400, 1014500, 1014600, 1014700, 1014800, 1014900, 1015000,
         1015100, 1015200, 1015300, 1015400, 1015500, 1015600, 1015700, 1015800]
BLOCK = 16


def n10(seed):
    cfg = transfer_world(FAMILY, seed)
    env = ViabilityEnv(cfg)
    pos = env.reset().position
    return sum(1 for r in cfg.resources
               if env.resource_remaining(r.entity_id) > 0
               and math.ceil(math.hypot(r.x - pos[0], r.y - pos[1])) <= 10)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "n10_eq1_sparse8_plan_20261113.json")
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
        blocks.append({"id": "E%02d" % (len(blocks) + 1),
                       "seeds": [c["seed"] for c in chunk],
                       "bands": sorted({c["band"] for c in chunk})})
    blocks = blocks[:31]
    out = {"registry": "docs/481", "family": FAMILY, "bands": BANDS,
           "screened": screened, "n10_hist": hist, "qualifying": len(pool),
           "block_size": BLOCK, "blocks": blocks, "used_seeds": len(blocks) * BLOCK}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("screened %d | hist %s | n10=1 %d | blocks %d"
          % (screened, dict(sorted(hist.items())), len(pool), len(blocks)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
