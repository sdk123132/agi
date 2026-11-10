"""docs/707 correction: name the verdict after the champion that was actually used, and
compute the Q2 counter the pre-registration asked for.

The derived script inherited the 705 champion name and printed "v17_is_local_best" even
though the champion here is cells, and it never counted how many of the top six poses are
members of the nearest family, which is Q2 of docs/707.

reads:  results/axisA_mining_707_20261119.json
writes: results/axisA_mining_707_20261119_b.json
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "results", "axisA_mining_707_20261119.json")
DST = os.path.join(ROOT, "results", "axisA_mining_707_20261119_b.json")


def main() -> int:
    if os.path.exists(DST):
        print("REFUSING to overwrite", DST)
        return 2
    d = json.load(open(SRC, encoding="utf-8"))
    ranked = d["stage1"]["ranking"]
    top6 = ranked[:6]
    k = sum(1 for x in top6 if x.startswith("nearest|"))
    champ = "cells|h1.0"
    champ_rank = ranked.index(champ) + 1

    passed = [x for x, v in d["stage2"]["results"].items() if v["pass"]]
    q1 = "candidate_found" if passed else "cells_is_local_best"
    q2 = ("nearest_dominates_again" if k >= 5 else
          "nearest_is_sparse8_bound" if k <= 2 else "undecidable")

    out = {"registry": "docs/707 (correction)", "source": os.path.basename(SRC),
           "family": d["family"], "champion": champ, "champion_rank": champ_rank,
           "top6": top6, "nearest_in_top6": k,
           "q1": q1, "q1_passed": passed,
           "q2": q2, "stage2": d["stage2"]["results"],
           "supersedes": "the printed verdict v17_is_local_best was a leftover label; "
                         "the champion on this family is cells"}
    json.dump(out, open(DST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("champion", champ, "rank", champ_rank, "of", len(ranked))
    print("top6:", top6)
    print("nearest in top6:", k, "-> Q2", q2)
    print("Q1", q1, "| passed:", passed or "none")
    print("json", DST)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
