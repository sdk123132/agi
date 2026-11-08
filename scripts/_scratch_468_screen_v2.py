"""docs/468 screen (v2): pool n10=0 seeds across the audited bands into blocks of 16.

v1 asked for 32 seeds per band and found none: the n10=0 rate is ~20/100, so a band
holds 15-26 qualifying seeds. Pooling gives more blocks, which is what block-level
inference wants. Blocks are filled in screening order (band-major); a block may mix
bands, which is declared in docs/468 搂2.

Only the world is built and the spawn read - no episode runs here.

output: results/n10_seed_plan_v2_20261113.json  (refuses to overwrite)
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
BANDS = [999100, 999200, 999300, 999400, 999600, 999700, 999800, 999900,
         1000100, 1000200, 1000300, 1000400, 1000500, 1000600, 1000700, 1000800,
         1000900, 1001000, 1001100, 1001200, 1001300, 1001400, 1001500, 1001600]
BLOCK = 16


def n10_at_spawn(seed):
    cfg = transfer_world(FAMILY, seed)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    pos = obs.position
    n = 0
    for r in cfg.resources:
        if env.resource_remaining(r.entity_id) <= 0:
            continue
        if math.ceil(math.hypot(r.x - pos[0], r.y - pos[1])) <= 10:
            n += 1
    return n


def main() -> int:
    out_path = os.path.join(ROOT, "results", "n10_seed_plan_v2_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    pool = []
    for band in BANDS:
        for i in range(100):
            seed = band + i
            if n10_at_spawn(seed) == 0:
                pool.append({"seed": seed, "band": band})
    blocks = []
    for j in range(0, len(pool) - BLOCK + 1, BLOCK):
        chunk = pool[j:j + BLOCK]
        blocks.append({"id": "B%02d" % (len(blocks) + 1),
                       "seeds": [c["seed"] for c in chunk],
                       "bands": sorted({c["band"] for c in chunk})})
    out = {"registry": "docs/468", "family": FAMILY, "bands": BANDS,
           "qualifying_seeds": len(pool), "block_size": BLOCK, "blocks": blocks,
           "used_seeds": len(blocks) * BLOCK}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("qualifying %d seeds -> %d blocks x %d (used %d)"
          % (len(pool), len(blocks), BLOCK, out["used_seeds"]))
    print("block bands sample", [b["bands"] for b in blocks[:3]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
