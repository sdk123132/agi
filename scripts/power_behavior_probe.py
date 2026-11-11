"""docs/830 R1: snapshot what power.py does, so "wording only" can be checked rather than promised.

The probe records, for a fixed grid, either the returned integer or the exception message.
Run it before and after a change and compares the two JSON files byte for byte (apart from
the output path).
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from viability_agi.theory.power import bands_needed, blocks_needed, mde, se_of_estimate  # noqa: E402

TARGETS = (0.03, 0.02, 0.004, 0.002, 0.001)
SIGMAS = (0.2, 0.006373)
TAUS = (0.0, 0.05, 0.001321)
M = 24
K = 6


def call(fn, *args, **kwargs):
    try:
        return {"value": fn(*args, **kwargs)}
    except Exception as exc:  # the exception text is part of the contract
        return {"error": f"{type(exc).__name__}: {exc}"}


def main() -> int:
    out = sys.argv[1] if len(sys.argv) > 1 else "results/power_behavior_after_20261120.json"
    rows = []
    for sigma in SIGMAS:
        for tau in TAUS:
            for target in TARGETS:
                rows.append({
                    "fn": "bands_needed", "sigma": sigma, "tau": tau,
                    "m": M, "target": target,
                    "result": call(bands_needed, target, M, sigma, tau),
                })
                rows.append({
                    "fn": "blocks_needed", "sigma": sigma, "tau": tau,
                    "k": K, "target": target,
                    "result": call(blocks_needed, target, K, sigma, tau),
                })
            rows.append({"fn": "mde", "sigma": sigma, "tau": tau, "m": M, "k": K,
                         "result": call(mde, K, M, sigma, tau)})
            rows.append({"fn": "se_of_estimate", "sigma": sigma, "tau": tau, "m": M, "k": K,
                         "result": call(se_of_estimate, K, M, sigma, tau)})

    blob = {"rows": rows, "count": len(rows),
            "grid": {"targets": TARGETS, "sigmas": SIGMAS, "taus": TAUS, "m": M, "k": K}}
    path = os.path.join(ROOT, out)
    json.dump(blob, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    errs = sum(1 for r in rows if "error" in r["result"])
    print("rows %d | raises %d | json %s" % (len(rows), errs, out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
