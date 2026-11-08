"""docs/468 screen: pick 24 blocks of worlds whose SPAWN has no stock within 10 steps.

docs/464: survival is graded by initial stock within 10 steps (n10). The worst bucket
(n10 = 0) survives 0.228. This screen builds the seed plan for the docs/468 experiment:
for each of 24 clean bands, take the first 32 seeds whose spawn has n10 = 0.

No episode is run here - only the world is built and the spawn position read, so the
screen costs nothing and cannot bias the treatment.

output: results/n10_seed_plan_20261113.json  (refuses to overwrite)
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
NEED = 32


def n10_at_spawn(seed):
    cfg = transfer_world(FAMILY, seed)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    pos = obs.position
    stride = 1.0
    n = 0
    for r in cfg.resources:
        if env.resource_remaining(r.entity_id) <= 0:
            continue
        if math.ceil(math.hypot(r.x - pos[0], r.y - pos[1]) / stride) <= 10:
            n += 1
    return n


def main() -> int:
    out_path = os.path.join(ROOT, "results", "n10_seed_plan_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    plan = []
    screened = 0
    for band in BANDS:
        picked = []
        for i in range(100):
            seed = band + i
            screened += 1
            if n10_at_spawn(seed) == 0:
                picked.append(seed)
                if len(picked) == NEED:
                    break
        plan.append({"band": band, "seeds": picked, "found": len(picked)})
        print("band %d -> %d seeds with n10=0" % (band, len(picked)))
    complete = [b for b in plan if b["found"] == NEED]
    out = {"registry": "docs/468", "family": FAMILY, "bands": BANDS,
           "need_per_band": NEED, "screened_seeds": screened,
           "blocks_complete": len(complete), "plan": plan}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("screened %d seeds, %d/%d bands gave %d seeds" % (screened, len(complete), len(BANDS), NEED))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
