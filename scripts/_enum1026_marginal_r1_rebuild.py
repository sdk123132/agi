"""Rebuild the overwritten first (buggy-parse) run of the S2 marginal slice as
results/enum1026_stage1_marginal_r1.json, byte-equivalent to what was there
before the parser fix (docs/1023 section 6.1 precedent: r1 rebuilt for the
ledger, citations use the corrected canonical file).

The r1 bug: arm names were split on "_" and rate_rt contains an underscore, so
its axes were misread (frontier_pick lost the _rt suffix, sweep_cutoff read
parts[3][2:] of shifted segments -> spurious 0.0/0.01 keys). The canonical
enum1026_stage1_marginal.json now uses a regex parse and additionally carries
deep_sweep_mean_delta.

Run: .venv/Scripts/python.exe scripts/_enum1026_marginal_r1_rebuild.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.enum1026_grid import REF

AXES = {"fp": "frontier_pick", "mp": "marginal_pricing", "pl": "plan",
        "sc": "sweep_cutoff", "ds": "deep_sweep"}


def parse_axis_r1(name):
    parts = name.split("_")
    return {"frontier_pick": parts[0][2:], "marginal_pricing": parts[1][2:] == "1",
            "plan": parts[2][2:] == "1", "sweep_cutoff": int(parts[3][2:]) / 100,
            "deep_sweep": parts[4][2:] == "1"}


def main():
    d = json.loads((ROOT / "results/enum1026_stage1.json").read_text(encoding="utf-8"))
    ref_surv = {r["seed"]: r["surv"] for r in d["per_life"] if r["arm"] == REF}
    ref_s = sum(ref_surv.values())
    diffs = {}
    for a in d["per_arm"]:
        arm_surv = sum(r["surv"] for r in d["per_life"] if r["arm"] == a)
        diffs[a] = arm_surv - ref_s
    marg = {}
    for axis in AXES.values():
        vals = {}
        for a, dv in diffs.items():
            vals.setdefault(str(parse_axis_r1(a)[axis]), []).append(dv)
        marg[axis] = {v: {"n_arms": len(xs), "mean_diff": sum(xs) / len(xs),
                          "min": min(xs), "max": max(xs)}
                      for v, xs in sorted(vals.items())}
    inter = []
    for a1 in AXES.values():
        for a2 in AXES.values():
            if a1 >= a2:
                continue
            cells = {}
            for a, dv in diffs.items():
                ax = parse_axis_r1(a)
                cells.setdefault((str(ax[a1]), str(ax[a2])), []).append(dv)
            means = {k: sum(v) / len(v) for k, v in cells.items()}
            worst = max(means.items(), key=lambda kv: kv[1])
            inter.append({
                "axis_pair": [a1, a2], "best_cell": list(worst[0]),
                "cell_mean_diff": worst[1], "n_arms_in_cell": len(cells[worst[0]]),
            })
    inter.sort(key=lambda x: -x["cell_mean_diff"])
    out = {"doc": "docs/1026", "mode": "stage1_marginal_slice",
           "ref_arm": REF, "ref_surv": ref_s,
           "marginal": marg,
           "axis_pair_top": inter[:8],
           "declarations": ["descriptive slice, no test, no claim"]}
    dst = ROOT / "results/enum1026_stage1_marginal_r1.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("rebuilt r1 (buggy parse, ledger only) ->", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
