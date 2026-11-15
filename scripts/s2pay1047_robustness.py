"""docs/1048 appendix (post-verdict descriptive diagnostic, NOT preregistered,
does not enter any gate or verdict): Monte-Carlo stability of the four-band
pooled CI endpoints under alternative bootstrap rng seeds.

Why: the frozen verdict (docs/1041 s5.2, rng seed 20261113) put the short6
pooled lower bound at +0.002 (Fraction > 0 => advantage_established) and the
sparse_8 lower bound at -0.0003.  Both endpoints sit within a fraction of a
bootstrap percentile SE of 0, so this diagnostic quantifies how often the
same frozen procedure with a different rng seed would land on each side of
0 - purely descriptive fragility quantification for docs/1042 and the
handoff.  Zero new worlds (offline resampling of the already-consumed
products), zero influence on the frozen verdict.

out: results/s2pay1047_robustness.json
run: .venv/Scripts/python.exe scripts/s2pay1047_robustness.py
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import _PLAN  # noqa: E402

_PLAN[0] = True

import json as _json

MAIN = os.path.join(ROOT, "results", "s2pay1047_main.json")
M_1031 = os.path.join(ROOT, "results", "s2formal1028_main_r2.json")
M_1034 = os.path.join(ROOT, "results", "s2hp1033_main_r2.json")
M_1037 = os.path.join(ROOT, "results", "s2arb1037_main.json")
M_1041 = os.path.join(ROOT, "results", "s2pay1041_main.json")
FAMILIES = ["sparse_8", "sparse_short6"]


def diff_vec_from(path: str, fam: str) -> np.ndarray:
    d = _json.load(open(path, encoding="utf-8"))
    idx = {}
    for r in d["seed_rows"]:
        if r["family"] == fam and r["cell"] in ("v015_S", "v014_S"):
            idx.setdefault(r["seed"], {})[r["cell"]] = int(bool(r["alive"]))
    seeds = sorted(idx)
    assert len(seeds) == len(idx), f"pairing broken in {path} {fam}"
    return np.array([idx[s]["v015_S"] - idx[s]["v014_S"] for s in seeds],
                    dtype=float)

OUT = os.path.join(ROOT, "results", "s2pay1047_robustness.json")
BOOT = 10000
CHUNK = 2000
SEEDS_DIAG = [20261113] + [20261114 + k for k in range(19)]   # frozen seed + 19 others


def boot_lo_hi(diffs: np.ndarray, rng: np.random.Generator):
    n = len(diffs)
    means = []
    for _ in range(0, BOOT, CHUNK):
        b = min(CHUNK, BOOT - len(means))
        idx = rng.integers(0, n, size=(b, n))
        means.extend(diffs[idx].mean(axis=1).tolist())
    s = np.sort(np.array(means))
    lo = float(s[int(round(0.025 * (BOOT - 1)))])
    hi = float(s[int(round(0.975 * (BOOT - 1)))])
    return lo, hi


def main() -> int:
    pool = {}
    for fam in FAMILIES:
        vecs = [diff_vec_from(p, fam) for p in (M_1031, M_1034, M_1037, M_1041, MAIN)]
        pool[fam] = np.concatenate(vecs)

    out = {"registry": "docs/1048 appendix (post-verdict descriptive "
                       "diagnostic, not preregistered, no gate/verdict impact)",
           "B": BOOT, "n_seeds": len(SEEDS_DIAG),
           "seeds": [SEEDS_DIAG[0]] + ["20261114..20261132 (19 alternatives)"],
           "note": "lo>0 count / hi<0 count describe how often the same "
                   "procedure with a different rng seed lands established / "
                   "refuted; the verdict uses ONLY the frozen seed 20261113"}
    for fam in FAMILIES:
        rows = []
        for sd in SEEDS_DIAG:
            rng = np.random.default_rng(sd)
            lo, hi = boot_lo_hi(pool[fam], rng)
            rows.append({"seed": sd, "lo": round(lo, 4), "hi": round(hi, 4),
                         "lo_gt_0": bool(lo > 0), "hi_lt_0": bool(hi < 0),
                         "hw": round((round(hi, 4) - round(lo, 4)) / 2, 4)})
        out[fam] = {
            "per_seed": rows,
            "n_lo_gt_0": sum(r["lo_gt_0"] for r in rows),
            "n_hi_lt_0": sum(r["hi_lt_0"] for r in rows),
            "n_undecided": sum(not r["lo_gt_0"] and not r["hi_lt_0"] for r in rows),
            "lo_range": [min(r["lo"] for r in rows), max(r["lo"] for r in rows)],
            "point_mean": round(float(pool[fam].mean()), 4),
        }
    with open(OUT, "w", encoding="utf-8") as f:
        _json.dump(out, f, ensure_ascii=False, indent=1)
    for fam in FAMILIES:
        e = out[fam]
        print(f"[{fam}] mean {e['point_mean']:+.4f} | lo>0 in {e['n_lo_gt_0']}/{len(SEEDS_DIAG)} "
              f"seeds, hi<0 in {e['n_hi_lt_0']} | lo range {e['lo_range']}")
    print("saved ->", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
