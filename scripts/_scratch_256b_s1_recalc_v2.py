"""docs/256: recompute S1 with AL48's actual RMSE definition.

AL48 analyze_al48.rmse(rec, truth, c0) measures sqrt(mean((plan-truth)^2)) over
[c0, n), where c0 is the change point t1 (F3_drift uses 40). My docs/255 S1 ran the
window from 0, which includes the convergence phase and cannot be zero by
construction. Same rule, same bands, same seeds - only the window fixed.

output: results/selector_s1_recalc_v2_20261107.json
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

DYN = ("F1_step_up", "F2_step_back", "F3_drift")
BANDS = {"registered": 973_360, "independent": 973_440}
N = 16


def _lab():
    if "lab_al48b" in sys.modules:
        return sys.modules["lab_al48b"]
    p = ROOT / "algo_lab" / "algorithms" / "al48_selector" / "al48_agent.py"
    spec = importlib.util.spec_from_file_location("lab_al48b", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["lab_al48b"] = mod
    spec.loader.exec_module(mod)
    return mod


def c0_of(fam, rec):
    if fam == "F3_drift":
        return 40
    ch = rec.get("changes") or {}
    return int(ch.get("t1") or 40)


def rmse_c0(rec, c0):
    tp = rec.get("traj_plan") or []
    truth = rec.get("truth_traj") or []
    n = min(len(tp), len(truth))
    if n <= c0:
        return None
    seg = [(float(tp[t]) - float(truth[t])) ** 2 for t in range(c0, n)]
    return math.sqrt(sum(seg) / len(seg)) if seg else None


def job(t):
    band, fam, seed = t
    A = _lab()
    out = {"band": band, "family": fam, "seed": seed}
    for arm, key in (("selector", "sel"), ("rls_restart_v2", "v2")):
        rec = A.run_job({"arm": arm, "family": fam, "band": band, "seed": seed})
        c0 = c0_of(fam, rec)
        out[key] = {"c0": c0, "rmse": rmse_c0(rec, c0)}
    a, b = out["sel"]["rmse"], out["v2"]["rmse"]
    out["diff"] = None if (a is None or b is None) else a - b
    return out


def main() -> int:
    tasks = [(band, fam, band + i)
             for band in BANDS.values() for fam in DYN for i in range(N)]
    with Pool(6) as pool:
        rows = pool.map(job, tasks, chunksize=4)

    per_band = {}
    for band in BANDS:
        base = BANDS[band]
        rs = [r for r in rows if r["band"] == base]
        diffs = [r["diff"] for r in rs if r["diff"] is not None]
        per_band[band] = {
            "n": len(diffs),
            "max_abs_diff": max((abs(d) for d in diffs), default=None),
            "all_zero": all(d == 0.0 for d in diffs),
            "n_zero": sum(1 for d in diffs if d == 0.0),
            "mean": (sum(diffs) / len(diffs)) if diffs else None,
            "per_family": {
                fam: {
                    "n": len([r for r in rs if r["family"] == fam and r["diff"] is not None]),
                    "n_zero": sum(1 for r in rs if r["family"] == fam and r["diff"] == 0.0),
                    "max_abs": max((abs(r["diff"]) for r in rs
                                    if r["family"] == fam and r["diff"] is not None),
                                   default=None),
                } for fam in DYN
            },
        }

    payload = {
        "registry": "docs/256",
        "metric": ("AL48 analyze_al48.rmse: sqrt(mean((traj_plan-truth)^2)) over "
                   "[c0, n), c0 = change point t1 (F3_drift: 40)"),
        "bands": BANDS, "seeds": N, "families": list(DYN),
        "per_band": per_band,
        "S1_pass": all(v["all_zero"] for v in per_band.values()),
        "rows": rows,
    }
    out = ROOT / "results" / "selector_s1_recalc_v2_20261107.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for band, v in per_band.items():
        print(f"{band}: n={v['n']} zero={v['n_zero']} max_abs={v['max_abs_diff']} "
              f"all_zero={v['all_zero']}")
        for fam, s in v["per_family"].items():
            print(f"   {fam:16s} n={s['n']} zero={s['n_zero']} max_abs={s['max_abs']}")
    print("S1_pass", payload["S1_pass"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

