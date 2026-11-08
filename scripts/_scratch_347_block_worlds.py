"""docs/347: where does the seed-block trend come from? World construction stats only.

Builds worlds for three seed blocks (docs/346's block +20.. and two fresh ones) and
records resource/hazard counts and distance statistics. No lives.

output: results/seed_block_worlds_20261109.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.perturbations import transfer_world  # noqa: E402

KIND = "sparse_short6"
BLOCKS = {"+20": 949_120, "+40": 949_140, "+60": 949_160}
N = 16


def main() -> int:
    out_path = ROOT / "results" / "seed_block_worlds_20261109.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2

    blocks = {}
    for tag, base in BLOCKS.items():
        rows = []
        for i in range(N):
            seed = base + i
            cfg = transfer_world(KIND, seed)
            sx, sy = cfg.initial_position
            dists = [math.hypot(r.x - sx, r.y - sy) for r in cfg.resources]
            hdists = [math.hypot(h.x - sx, h.y - sy) for h in cfg.hazards]
            rows.append({
                "seed": seed,
                "n_resources": len(cfg.resources),
                "n_hazards": len(cfg.hazards),
                "res_dist_mean": sum(dists) / len(dists) if dists else None,
                "res_dist_min": min(dists) if dists else None,
                "res_energy_total": sum(getattr(r, "energy", 0.0) for r in cfg.resources),
                "hazard_dist_mean": sum(hdists) / len(hdists) if hdists else None,
                "initial_energy": cfg.initial_energy,
            })
        blocks[tag] = rows

    summary = {}
    for tag, rows in blocks.items():
        summary[tag] = {
            "n_resources_mean": sum(r["n_resources"] for r in rows) / len(rows),
            "n_hazards_mean": sum(r["n_hazards"] for r in rows) / len(rows),
            "res_dist_mean_mean": sum(r["res_dist_mean"] for r in rows) / len(rows),
            "res_energy_total_mean": sum(r["res_energy_total"] for r in rows) / len(rows),
        }

    means = [summary[t]["n_resources_mean"] for t in BLOCKS]
    dmeans = [summary[t]["res_dist_mean_mean"] for t in BLOCKS]
    s1 = (max(means) - min(means) >= 1.0) or (max(dmeans) - min(dmeans) >= 1.0)
    out = {"registry": "docs/347", "kind": KIND, "blocks": blocks, "summary": summary,
           "verdict": {"S1_construction_varies": bool(s1)}}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for tag in BLOCKS:
        s = summary[tag]
        print(tag, "n_res %.2f n_haz %.2f dist %.2f energy %.1f" % (
            s["n_resources_mean"], s["n_hazards_mean"],
            s["res_dist_mean_mean"], s["res_energy_total_mean"]))
    print("S1", s1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
