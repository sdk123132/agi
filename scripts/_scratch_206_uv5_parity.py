"""Port parity check: lab's uv5 vs the ported uv5, same engine, same seeds.

Purpose: prove (or disprove) that the 12 ported modules behave identically to the lab
originals. Both sides run under the SAME frozen engine (al26_bind pins
scripts.curiosity_exploration to the md5 814c252d copy), so any difference is
attributable to the port alone - not to engine drift.

Pilot scale by default (3 seeds x 1 condition); --full runs the 7x80 band.
Compares: steps, survived, energy, integrity, discovered, final_digest.
Writes results/uv5_port_parity_20261107.json. Never writes the judgment output.

usage:
  python scripts/_scratch_206_uv5_parity.py            # pilot: clean x 973000..973002
  python scripts/_scratch_206_uv5_parity.py --full     # 7 conditions x 80 seeds
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "algo_lab", "algo_lab/algorithms", "algo_lab/algorithms/uv5"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

from al26_bind import bind_module  # noqa: E402

BIND = bind_module()

from algorithms.uv5.loop_uv5 import UV5LifeConfig as LabCfg, run_uv5_life as lab_run  # noqa: E402
from viability_agi.uv5.loop_uv5 import UV5LifeConfig as PortCfg, run_uv5_life as port_run  # noqa: E402

FIELDS = ("steps", "survived", "energy", "integrity", "discovered")
BASE = 973_000
N_SEEDS = 80
CONDITIONS = ("clean", "p_resource_layout", "p_dynamics", "p_vision", "p_hazard",
              "p_body", "p_scarcity")


def one(run, cfg_cls, cond: str, seed: int) -> dict:
    r = run(cfg_cls(condition=cond, seed=seed, treatment="loop", injector=None,
                    verify_every=100, verify_channels="CB"))
    r.pop("events", None)
    r.pop("wall_s", None)
    return {k: r.get(k) for k in FIELDS + ("final_digest",)}


def main() -> int:
    full = "--full" in sys.argv
    conds = CONDITIONS if full else ("clean",)
    n = N_SEEDS if full else 3

    t0 = time.time()
    rows, mismatches = [], 0
    for cond in conds:
        for i in range(n):
            seed = BASE + i
            a = one(lab_run, LabCfg, cond, seed)
            b = one(port_run, PortCfg, cond, seed)
            same = a == b
            if not same:
                mismatches += 1
            rows.append({"condition": cond, "seed": seed, "identical": same,
                         "lab": a if not same else None,
                         "port": b if not same else None})

    total = len(rows)
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "what": "port parity - lab uv5 vs ported uv5 under the same frozen engine",
        "engine_binding": {k: BIND.get(k) for k in ("bound", "frozen_crlf_md5") if isinstance(BIND, dict)},
        "scale": {"conditions": list(conds), "seeds_per_condition": n, "lives_per_arm": total},
        "compared_fields": list(FIELDS) + ["final_digest"],
        "identical": total - mismatches,
        "total": total,
        "mismatches": mismatches,
        "all_identical": mismatches == 0,
        "details": [r for r in rows if not r["identical"]][:10],
        "seconds": round(time.time() - t0, 1),
    }
    out = ROOT / "results" / ("uv5_port_parity_full_20261107.json" if full
                              else "uv5_port_parity_20261107.json")
    if out.exists():
        print(f"REFUSING to overwrite {out}", file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"identical {total - mismatches}/{total}  seconds={payload['seconds']}")
    if mismatches:
        print(json.dumps(payload["details"][:2], ensure_ascii=False, indent=2))
    print("wrote", out)
    return 0 if mismatches == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
