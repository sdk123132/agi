"""docs/253 judgment + docs/254 full fidelity, in one pass.

Parity: lab al48 module vs src/viability_agi/al48sel on identical jobs.
S1: selector vs rls_restart per-life RMSE difference must be exactly 0 (dynamic).
S2: selector vs rls_nocap outcomes identical on static families.
S3: selector false restarts on static <= 5%.

Bands 973360 (registered) / 973440 (independent), 16 seeds each, 6 families.

output: results/selector_replication_20261107.json
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("", "src", "scripts"):
    sys.path.insert(0, str(ROOT / p) if p else str(ROOT))

DYN = ("F1_step_up", "F2_step_back", "F3_drift")
STATIC = ("F0_static", "S07_static", "S14_static")
BANDS = {"registered": 973_360, "independent": 973_440}
N = 16
WORKERS = 6


def _lab():
    if "lab_al48" in sys.modules:
        return sys.modules["lab_al48"]
    p = ROOT / "algo_lab" / "algorithms" / "al48_selector" / "al48_agent.py"
    spec = importlib.util.spec_from_file_location("lab_al48", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["lab_al48"] = mod
    spec.loader.exec_module(mod)
    return mod


def _ported():
    from viability_agi.al48sel import agent as A
    return A


def rmse(rec):
    plan = rec.get("traj_plan") or []
    truth = rec.get("truth_traj") or []
    n = min(len(plan), len(truth))
    if n == 0:
        return float("nan")
    return math.sqrt(sum((float(plan[i]) - float(truth[i])) ** 2 for i in range(n)) / n)


def outcome(rec):
    return (rec["steps"], rec["survived"],
            [round(float(v), 9) for v in (rec.get("traj_plan") or [])][:60])


def job(t):
    band, family, seed, arm = t
    j = {"arm": arm, "family": family, "band": band, "seed": seed}
    lab_rec = _lab().run_job(j)
    port_rec = _ported().run_job(j)
    return {"band": band, "family": family, "seed": seed, "arm": arm,
            "parity": outcome(lab_rec) == outcome(port_rec)
                      and lab_rec.get("det_log") == port_rec.get("det_log"),
            "lab": {"steps": lab_rec["steps"], "survived": lab_rec["survived"],
                    "rmse": rmse(lab_rec),
                    "restarts": len([d for d in (lab_rec.get("det_log") or [])
                                     if isinstance(d, dict) and d.get("trigger")])},
            "ported": {"steps": port_rec["steps"], "survived": port_rec["survived"],
                       "rmse": rmse(port_rec),
                       "restarts": len([d for d in (port_rec.get("det_log") or [])
                                        if isinstance(d, dict) and d.get("trigger")])}}


def main() -> int:
    t0 = time.time()
    tasks = []
    for band in BANDS.values():
        for fam in DYN + STATIC:
            for i in range(N):
                for arm in ("selector", "rls_nocap", "rls_restart"):
                    tasks.append((band, fam, band + i, arm))
    with Pool(WORKERS) as pool:
        rows = pool.map(job, tasks, chunksize=4)

    parity_ok = sum(1 for r in rows if r["parity"])
    # S1: selector vs rls_restart RMSE equality on dynamic families (ported values)
    s1 = []
    s1_lab = []
    for band in BANDS.values():
        for fam in DYN:
            for i in range(N):
                seed = band + i
                selr = next(r for r in rows if r["band"] == band and r["family"] == fam
                            and r["seed"] == seed and r["arm"] == "selector")
                v2r = next(r for r in rows if r["band"] == band and r["family"] == fam
                           and r["seed"] == seed and r["arm"] == "rls_restart")
                s1.append(abs(selr["ported"]["rmse"] - v2r["ported"]["rmse"]))
                s1_lab.append(abs(selr["lab"]["rmse"] - v2r["lab"]["rmse"]))
    # S2: selector vs rls_nocap outcome equality on static families
    s2_pairs = s2_same = 0
    s2_restarts = 0
    s2_lives = 0
    for band in BANDS.values():
        for fam in STATIC:
            for i in range(N):
                seed = band + i
                sel = next(r for r in rows if r["band"] == band and r["family"] == fam
                           and r["seed"] == seed and r["arm"] == "selector")["ported"]
                noc = next(r for r in rows if r["band"] == band and r["family"] == fam
                           and r["seed"] == seed and r["arm"] == "rls_nocap")["ported"]
                s2_pairs += 1
                s2_same += int(sel["steps"] == noc["steps"] and sel["survived"] == noc["survived"])
                s2_restarts += sel["restarts"]
                s2_lives += 1

    payload = {
        "registry": "docs/253 / docs/254",
        "design": {"bands": BANDS, "families": list(DYN) + list(STATIC), "seeds": N,
                   "arms": ["selector", "rls_nocap", "rls_restart"],
                   "jobs": len(tasks), "lives": len(tasks) * 2, "workers": WORKERS},
        "parity": {"identical": parity_ok, "total": len(rows),
                   "all": parity_ok == len(rows)},
        "S1": {"max_abs_rmse_diff": max(s1), "all_zero": all(d == 0.0 for d in s1),
               "n_pairs": len(s1), "pass": all(d == 0.0 for d in s1),
               "lab_side_max_abs_diff": max(s1_lab),
               "lab_side_all_zero": all(d == 0.0 for d in s1_lab),
               "metric_note": ("rmse = sqrt(mean((traj_plan-truth_traj)^2)); if the lab side is "
                               "also non-zero, this is not the metric AL48 D1 used")},
        "S2": {"pairs": s2_pairs, "outcome_identical": s2_same,
               "all": s2_same == s2_pairs, "pass": s2_same == s2_pairs},
        "S3": {"static_lives": s2_lives, "restarts": s2_restarts,
               "rate": (s2_restarts / s2_lives if s2_lives else float("nan")),
               "pass": (s2_restarts / s2_lives if s2_lives else 1.0) <= 0.05},
        "seconds": round(time.time() - t0, 1),
    }
    out = ROOT / "results" / "selector_replication_v2_20261107.json"
    if out.exists():
        print("REFUSING to overwrite", out, file=sys.stderr)
        return 2
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"parity {parity_ok}/{len(rows)}")
    print("S1", payload["S1"])
    print("S2", payload["S2"])
    print("S3", payload["S3"])
    print("seconds", payload["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
