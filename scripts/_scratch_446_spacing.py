"""docs/446 probe: what would a family-level SPACING payload actually carry?

docs/444/445 showed the existing payloads are inert: pseudo-counts in the numerator
of rho_hat (denominator hundreds of cells) and a 0.5% body-cost tweak.

The candidate that could matter is the spacing between resources, because the sweep
horizon h is currently a constant 12 and h is a distance. This probe measures, for
each family, the true nearest-neighbour spacing among resources and the h that
"two spacings ahead" would imply - so we can see whether such a payload would even
differ from 12 before wiring anything.

output: results/spacing_probe_20261112.json
"""
from __future__ import annotations

import json
import math
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.perturbations import transfer_world

FAMILIES = ["sparse_short6", "sparse_mid", "sparse_8", "sparse_short", "sense_long"]
SEEDS = [949_220, 949_300, 949_400, 949_500, 949_600]


def main() -> int:
    out_path = os.path.join(ROOT, "results", "spacing_probe_20261112.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    rows = []
    for fam in FAMILIES:
        spacings = []
        for seed in SEEDS:
            cfg = transfer_world(fam, seed)
            pts = [(r.x, r.y) for r in cfg.resources]
            nn = []
            for i, (x, y) in enumerate(pts):
                d = min(math.hypot(x - u, y - v) for j, (u, v) in enumerate(pts) if j != i)
                nn.append(d)
            spacings.append(st.median(nn))
        med = st.median(spacings)
        h_2sp = 2.0 * med / 1.0          # stride is 1.0 in every family here
        rows.append({"family": fam, "n_resources": len(cfg.resources),
                     "median_nn_spacing": round(med, 2),
                     "per_seed": [round(s, 2) for s in spacings],
                     "h_if_2_spacings": round(h_2sp, 1),
                     "delta_vs_12": round(h_2sp - 12.0, 1)})

    out = {"registry": "docs/446", "seeds": SEEDS, "rows": rows,
           "note": "stride is 1.0 in all families, so spacing in world units = steps"}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("%-14s %4s %10s %10s %10s" % ("family", "n", "spacing", "h=2*sp", "vs 12"))
    for r in rows:
        print("%-14s %4d %10.2f %10.1f %+10.1f"
              % (r["family"], r["n_resources"], r["median_nn_spacing"],
                 r["h_if_2_spacings"], r["delta_vs_12"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
