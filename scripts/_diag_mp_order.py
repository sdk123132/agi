"""One-shot diagnostic: does a 6-worker Pool change life outcomes vs single process?

docs/872 G1 failed only under the curve script's Pool pattern while both single-process
orders reproduce the stored numbers exactly, so the suspect is multiprocessing itself
(worker spawn re-imports, or anything process-scoped).  Single process reference first,
then the same job list through a Pool; per-seed diff printed.

usage: python scripts/_diag_mp_order.py
"""
from __future__ import annotations

import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from multiprocessing import Pool

from scripts.causal_scm_ablate_run import run_life_in

FAMILY = "sparse_8"
BAND = 2155000
JOBS = [(s, {"frontier_pick": "cells"}) for s in range(200)] + [(s, {}) for s in range(200)]


def run_one(job):
    s, kw = job
    r = run_life_in(FAMILY, BAND + s, kw)
    return (s, "cells" if kw else "value", r["alive"], r["steps"])


def main() -> int:
    ref = {}
    for s, kw in JOBS:
        r = run_life_in(FAMILY, BAND + s, kw)
        ref[(s, "cells" if kw else "value")] = (r["alive"], r["steps"])
    ref_cells = sum(1 for (s, a), v in ref.items() if a == "cells" and v[0] == 1)
    ref_value = sum(1 for (s, a), v in ref.items() if a == "value" and v[0] == 1)
    print("single: cells alive %d, value alive %d, net %+d"
          % (ref_cells, ref_value, ref_cells - ref_value))

    with Pool(6) as pool:
        got = pool.map(run_one, JOBS, chunksize=4)
    mism = [(s, a, g, ref[(s, a)]) for (s, a, al, st) in got
            if (al, st) != ref[(s, a)] for g in [(al, st)]]
    got_cells = sum(1 for (s, a, al, st) in got if a == "cells" and al == 1)
    got_value = sum(1 for (s, a, al, st) in got if a == "value" and al == 1)
    print("pool  : cells alive %d, value alive %d, net %+d"
          % (got_cells, got_value, got_cells - got_value))
    print("mismatches:", len(mism))
    for m in mism[:10]:
        print("  seed %d arm %s pool%s single%s" % m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
