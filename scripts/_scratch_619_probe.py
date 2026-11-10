"""docs/619 probe: is band 1327900 a different regime, or is the harness wrong?

Re-runs value / cells / nearest on the band docs/606 already used (1214400) with the
same code path as axisA_sense_arms. If it reproduces 606's numbers (value ~0.807,
cells a no-op), the harness is fine and 1327900 is simply a different band.
"""
from __future__ import annotations

import json
import os
import sys
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.axisA_sense_arms import ARMS, diffrate, run   # noqa: E402

BAND, BLOCKS, SEEDS = 1214400, 6, 8
ARMS = {k: ARMS[k] for k in ("value", "cells", "nearest")}


def cell(args):
    b, s = args
    out = {k: run(BAND + 100 * b + s, p, m) for k, (p, m) in ARMS.items()}
    return {"block": b, "alive": {k: v[0] for k, v in out.items()},
            "seq": {k: v[1] for k, v in out.items()}}


def main() -> int:
    with Pool(6) as pool:
        rows = pool.map(cell, [(b, s) for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=2)
    blocks = sorted({r["block"] for r in rows})
    per = {b: {k: sum(r["alive"][k] for r in rows if r["block"] == b)
               / len([r for r in rows if r["block"] == b]) for k in ARMS} for b in blocks}
    out = {"band": BAND, "blocks": BLOCKS,
           "survival": {k: round(sum(per[b][k] for b in blocks) / len(blocks), 4) for k in ARMS},
           "device": {k: round(sum(diffrate(r["seq"]["value"], r["seq"][k]) for r in rows)
                               / len(rows), 4) for k in ARMS}}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    print("docs/606 recorded: value 0.8073, nearest 0.8333, cells device 0.000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
