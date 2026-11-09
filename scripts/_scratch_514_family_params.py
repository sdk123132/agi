"""docs/514: what actually separates the five families? (zero-run: build the configs only)

docs/511 read the map as "fewer resources -> more likely to gain", but sparse_short and
sparse_short6 BOTH have 6 resources and land on opposite sides (+0.13 vs -0.02). The family
derivations in src/viability_agi/perturbations.py show why: sparse_short6 is sparse_short
with sensor_radius 6.0 instead of 2.5 - one constant.

This dumps the structural parameters of every family used in docs/469-511 so the map can be
read against them, and re-checks the claim. No episodes.

output: results/family_params_20261115.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.perturbations import transfer_world

FAMILIES = ["sparse_short6", "sparse_short", "sparse_8", "sparse_mid", "sense_long"]
EFFECT = {"sparse_short6": 0.13029, "sparse_short": -0.02017, "sparse_8": -0.01966,
          "sparse_mid": -0.07635, "sense_long": -0.04865}
SEED = 1024000


def main() -> int:
    out_path = os.path.join(ROOT, "results", "family_params_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    rows = []
    for fam in FAMILIES:
        c = transfer_world(fam, SEED)
        res = list(c.resources)
        rows.append({"family": fam, "resources": len(res),
                     "energy_each": round(res[0].energy, 1),
                     "total_energy": round(sum(r.energy for r in res), 1),
                     "sensor_radius": c.sensor_radius,
                     "interaction_radius": c.interaction_radius,
                     "move_distance": c.max_move_distance,
                     "grid_n": getattr(c, "grid_n", None),
                     "delta": EFFECT[fam]})
    out = {"registry": "docs/514", "seed": SEED, "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("%-14s res  each  total  sensor  inter  move  | delta" % "family")
    for r in rows:
        print("%-14s %3d  %5.1f %6.1f  %5.1f  %5.2f %5.2f  | %+.5f"
              % (r["family"], r["resources"], r["energy_each"], r["total_energy"],
                 r["sensor_radius"], r["interaction_radius"], r["move_distance"], r["delta"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
