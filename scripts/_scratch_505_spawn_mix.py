"""docs/505 probe: why do 371's bands give +8.7pp while 1024000-1027000 give +14.0pp?

Both are sparse_short6. docs/469/477/479 measured the effect by spawn bucket:
  n10=0  -> +0.13105
  n10=1  -> +0.22682
  n10>=2 -> +0.06099
If the two band sets differ in their SPAWN MIX, the weighted prediction should reproduce
the two observed effects without any new mechanism.

This builds the worlds only (no episodes), computes n10 per seed, and compares
  - observed effect for each set (371: +0.0872 on 6 blocks; docs/502: +0.1404 on 31)
  - predicted effect = sum_b share_b * delta_b

output: results/spawn_mix_20261113.json  (refuses to overwrite)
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
OLD = [949220, 949300, 949400, 949440]            # docs/371's four bands (6 blocks)
NEW = [1024000 + 100 * i for i in range(31)]       # docs/502/503 blocks
N = 32
DELTA = {"0": 0.13105, "1": 0.22682, ">=2": 0.06099}
OBS = {"old": 0.0872, "new": 0.14037}


def n10(seed):
    cfg = transfer_world(FAMILY, seed)
    env = ViabilityEnv(cfg)
    pos = env.reset().position
    return sum(1 for r in cfg.resources
               if env.resource_remaining(r.entity_id) > 0
               and math.ceil(math.hypot(r.x - pos[0], r.y - pos[1])) <= 10)


def bucket(k):
    return "0" if k == 0 else ("1" if k == 1 else ">=2")


def mix(bands):
    hist = {"0": 0, "1": 0, ">=2": 0}
    n = 0
    for b in bands:
        for i in range(N):
            hist[bucket(n10(b + i))] += 1
            n += 1
    share = {k: v / n for k, v in hist.items()}
    pred = sum(share[k] * DELTA[k] for k in share)
    return {"bands": bands, "seeds": n, "hist": hist, "share": share,
            "predicted": round(pred, 5)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "spawn_mix_20261113.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    m_old = mix(OLD)
    m_new = mix(NEW)
    out = {"registry": "docs/505", "family": FAMILY,
           "bucket_delta": DELTA, "observed": OBS,
           "old": m_old, "new": m_new,
           "note": "worlds built only; no episodes"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for tag, m in (("371 bands", m_old), ("1024-1027 bands", m_new)):
        print("%-16s seeds %3d | n10 0/1/>=2 = %.3f/%.3f/%.3f | predicted %+.4f | observed %+.4f"
              % (tag, m["seeds"], m["share"]["0"], m["share"]["1"], m["share"][">=2"],
                 m["predicted"], OBS["old" if tag.startswith("371") else "new"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
