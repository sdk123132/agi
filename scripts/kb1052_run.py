"""docs/1052 execution.  Staged so the pre-registered HARD gates run before the
endpoint (docs/1052 s5.2 "门先于端点判"):

  --stage static  Stage A2: kb1_T on source/same_density, 200 seeds each (400 lives)
  --stage quiet   T cells x 2 families x 1500 = 12000 lives, then evaluate Q1/Q2
  --stage drift   S cells x 2 families x 1500 = 15000 lives (REFUSES if Q1/Q2 red)
  --stage main    merge quiet+drift, summary, leak checks, 40-life zero-drift rerun

Every stage refuses to overwrite an existing artifact and asserts docs/1052 is on
disk (arb1045_run.py:88-94 verbatim discipline).  Deterministic reduction by
(cell, family, s) - hard rule 5.  Local only, workers <= 6.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
from multiprocessing import Pool

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import kb1052_device as K  # noqa: E402

PREREG = os.path.join(
    ROOT, "docs",
    "1052_预注册_KB阈值穷举_B最小证据数1_新带5400000_n1500_静界构造性验证_判词封顶single_band.md")
RES = os.path.join(ROOT, "results")
C0 = os.path.join(RES, "kb1052_c0.json")
STATIC_OUT = os.path.join(RES, "kb1052_static.json")
QUIET_OUT = os.path.join(RES, "kb1052_quiet.json")
DRIFT_OUT = os.path.join(RES, "kb1052_drift.json")
MAIN_OUT = os.path.join(RES, "kb1052_main.json")

QUIET_CELLS = ("v015_T", "kb3_T", "kb2_T", "kb1_T")
DRIFT_CELLS = ("v015_S", "v015r_S", "kb3_S", "kb2_S", "kb1_S")
QUIET_BUDGET = 18          # docs/1052 s5.2 Q2: <= 18/1500 = 1.25%


def worker(task):
    fam, s, cell, band, stride = task
    row = K.run_life(fam, s, cell, band=band, stride=stride)
    row["global_s"] = s
    row["segment"] = "single"
    row["band_used"] = band
    row["stride_used"] = stride
    return row


def run_tasks(tasks, workers):
    with Pool(workers) as pool:
        rows = pool.map(worker, tasks, chunksize=16)
    rows.sort(key=lambda r: (r["cell"], r["family"], r["global_s"]))
    return rows


def mean(xs):
    return round(sum(xs) / len(xs), 4) if xs else None


def summarize(rows):
    out = {}
    for cell in sorted({r["cell"] for r in rows}):
        for fam in sorted({r["family"] for r in rows}):
            g = [r for r in rows if r["cell"] == cell and r["family"] == fam]
            if not g:
                continue
            fs = [K.fire_split(r) for r in g]
            out[f"{cell}|{fam}"] = {
                "n": len(g), "mean_alive": mean([r["alive"] for r in g]),
                "mean_steps": mean([r["steps"] for r in g]),
                "mean_meals_total": mean([r["meals_total"] for r in g]),
                "mean_energy_end": mean([r["energy_end"] for r in g]),
                "n_any_fire": sum(f["any_fire_life"] for f in fs),
                "n_b_driven": sum(f["b_driven_life"] for f in fs),
                "n_fires_total": sum(f["n_fires"] for f in fs),
                "n_fires_b_driven": sum(f["n_b_driven"] for f in fs),
                "n_fires_a_only": sum(f["n_a_only"] for f in fs),
            }
    return out


def common_guards(out_path, workers, pytest_exit):
    assert workers <= 6, "resources: local only, workers <= 6"
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        raise SystemExit(2)
    assert os.path.exists(PREREG), "hard rule 2: docs/1052 must be on disk first"
    assert K.device_anchor_ok(), "device drift: multitrig1039_device.py SHA mismatch"
    assert K.check_l3(), "L3: Observation grew a field"
    c0 = json.load(open(C0, encoding="utf-8"))
    assert c0["pass"], "C0 did not pass - Stage B must not run"
    assert pytest_exit == 0, "pytest exit != 0 - Stage B must not run"


def stage_static(args):
    common_guards(STATIC_OUT, args.workers, args.pytest_exit)
    t0 = time.time()
    tasks = [(fam, s, "kb1_T", K.STATIC_BAND, K.STATIC_STRIDE)
             for fam in K.STATIC_FAMILIES for s in range(K.STATIC_N)]
    rows = run_tasks(tasks, args.workers)
    summ = summarize(rows)
    b_driven = sum(1 for r in rows if K.fire_split(r)["b_driven_life"])
    any_fire = sum(1 for r in rows if K.fire_split(r)["any_fire_life"])
    q4 = b_driven == 0
    out = {"doc": "docs/1052 Stage A2 static quiet check", "stage": "static",
           "band": K.STATIC_BAND, "stride": K.STATIC_STRIDE, "n_per_family": K.STATIC_N,
           "consumed": K.STATIC_CONSUMED, "families": K.STATIC_FAMILIES,
           "n_lives": len(rows), "cell": "kb1_T",
           "Q4_static_b_driven_zero": q4, "n_b_driven_lives": b_driven,
           "n_any_fire_lives": any_fire, "summary": summ,
           "scope_note": ("if Q4 red the claim downgrades to 'verified only on the "
                          "S2 sparse families' (docs/1052 s4.1)"),
           "leak_bad": [r["global_s"] for r in rows if K.leak_check(r)],
           "seed_rows": rows, "seconds": round(time.time() - t0, 2)}
    json.dump(out, open(STATIC_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Stage A2: {len(rows)} lives, B-driven fires {b_driven}, any fire {any_fire}")
    for k, v in summ.items():
        print(f"  {k:28s} alive {v['mean_alive']} b_driven {v['n_b_driven']} any {v['n_any_fire']}")
    print("Q4 (static B-driven == 0):", "PASS" if q4 else "RED - scope downgrade")
    print("wrote", os.path.relpath(STATIC_OUT, ROOT), f"({out['seconds']}s)")
    return 0


def stage_quiet(args):
    common_guards(QUIET_OUT, args.workers, args.pytest_exit)
    t0 = time.time()
    tasks = [(fam, s, cell, K.BAND, K.STRIDE)
             for cell in QUIET_CELLS for fam in K.FAMILIES for s in range(K.N)]
    print(f"Stage quiet: {len(tasks)} lives")
    rows = run_tasks(tasks, args.workers)
    summ = summarize(rows)
    q1, q2, detail = True, True, {}
    for cell in ("kb1_T", "kb2_T", "kb3_T"):
        for fam in K.FAMILIES:
            g = [r for r in rows if r["cell"] == cell and r["family"] == fam]
            b = sum(1 for r in g if K.fire_split(r)["b_driven_life"])
            a = sum(1 for r in g if K.fire_split(r)["any_fire_life"])
            detail[f"{cell}|{fam}"] = {"n": len(g), "b_driven_lives": b,
                                       "any_fire_lives": a}
            if b > 0:
                q1 = False
            if a > QUIET_BUDGET:
                q2 = False
    out = {"doc": "docs/1052 Stage B quiet (T protocol)", "stage": "quiet",
           "band": K.BAND, "stride": K.STRIDE, "n": K.N,
           "consumed_phase0": "5400000-5401499", "cells": list(QUIET_CELLS),
           "n_lives": len(rows), "Q1_b_driven_zero": q1, "Q2_budget": q2,
           "quiet_budget": QUIET_BUDGET, "gate_detail": detail, "summary": summ,
           "leak_bad": [r["global_s"] for r in rows if K.leak_check(r)],
           "seed_rows": rows, "seconds": round(time.time() - t0, 2)}
    json.dump(out, open(QUIET_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in detail.items():
        print(f"  {k:22s} n={v['n']} B-driven {v['b_driven_lives']} any {v['any_fire_lives']}")
    print("Q1 (B-driven quiet fires == 0):", "PASS" if q1 else "RED")
    print(f"Q2 (total quiet fires <= {QUIET_BUDGET}/1500):", "PASS" if q2 else "RED")
    print("wrote", os.path.relpath(QUIET_OUT, ROOT), f"({out['seconds']}s)")
    if not (q1 and q2):
        print("GATE RED - drift stage must not run; verdict is quiet_safety_refuted "
              "or quiet_budget_exceeded (docs/1052 s5.3)")
        return 1
    return 0


def stage_drift(args):
    common_guards(DRIFT_OUT, args.workers, args.pytest_exit)
    q = json.load(open(QUIET_OUT, encoding="utf-8"))
    assert q["Q1_b_driven_zero"] and q["Q2_budget"], \
        "quiet gates red - docs/1052 s5.2 forbids measuring the endpoint"
    t0 = time.time()
    tasks = [(fam, s, cell, K.BAND, K.STRIDE)
             for cell in DRIFT_CELLS for fam in K.FAMILIES for s in range(K.N)]
    print(f"Stage drift: {len(tasks)} lives")
    rows = run_tasks(tasks, args.workers)
    summ = summarize(rows)
    out = {"doc": "docs/1052 Stage B drift (S protocol)", "stage": "drift",
           "band": K.BAND, "stride": K.STRIDE, "n": K.N,
           "consumed": K.CONSUMED_BLOCKS, "cells": list(DRIFT_CELLS),
           "n_lives": len(rows), "summary": summ,
           "quiet_gates_at_launch": {"Q1": q["Q1_b_driven_zero"], "Q2": q["Q2_budget"]},
           "leak_bad": [r["global_s"] for r in rows if K.leak_check(r)],
           "seed_rows": rows, "seconds": round(time.time() - t0, 2)}
    json.dump(out, open(DRIFT_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in summ.items():
        print(f"  {k:22s} n={v['n']} alive {v['mean_alive']} fires {v['n_any_fire']} "
              f"B-driven {v['n_b_driven']}")
    print("wrote", os.path.relpath(DRIFT_OUT, ROOT), f"({out['seconds']}s)")
    return 0


def stage_main(args):
    if os.path.exists(MAIN_OUT):
        print("REFUSING to overwrite", MAIN_OUT)
        return 2
    assert os.path.exists(PREREG)
    q = json.load(open(QUIET_OUT, encoding="utf-8"))
    d = json.load(open(DRIFT_OUT, encoding="utf-8"))
    st = json.load(open(STATIC_OUT, encoding="utf-8"))
    rows = q["seed_rows"] + d["seed_rows"]
    rows.sort(key=lambda r: (r["cell"], r["family"], r["global_s"]))
    t0 = time.time()
    # zero-drift: 40 lives rerun bit-exact (hard rule 5)
    probe = [(fam, s, cell, K.BAND, K.STRIDE)
             for cell in ("kb1_S", "kb1_T") for fam in K.FAMILIES for s in range(10)]
    again = run_tasks(probe, args.workers)
    idx = {(r["cell"], r["family"], r["global_s"]):
           json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows}
    bad = []
    for r in again:
        k = (r["cell"], r["family"], r["global_s"])
        if json.dumps(r, sort_keys=True, ensure_ascii=False) != idx[k]:
            bad.append(k)
    leak = sorted({s for r in rows for s in K.leak_check(r)})
    out = {"doc": "docs/1052 main", "prereg": os.path.relpath(PREREG, ROOT),
           "registry": "docs/1052", "band_segment": {"band": K.BAND, "stride": K.STRIDE,
                                                    "n": K.N, "layout": "single"},
           "phase_seed_formula": "band + phase*stride + s",
           "consumed_seed_blocks": K.CONSUMED_BLOCKS + K.STATIC_CONSUMED,
           "reserved_free": K.RESERVED_FREE,
           "families": K.FAMILIES, "cells": list(K.CELLS),
           "kwargs": K.V015, "trigger": K.TRIGGER_NAME,
           "k_b_enumeration": K.K_B_OF,
           "n_lives": len(rows), "n_lives_static": st["n_lives"],
           "Q1_b_driven_zero": q["Q1_b_driven_zero"], "Q2_budget": q["Q2_budget"],
           "Q4_static_b_driven_zero": st["Q4_static_b_driven_zero"],
           "quiet_gate_detail": q["gate_detail"],
           "zero_drift": {"n": len(again), "mismatch": len(bad), "pass": not bad,
                          "examples": bad[:5]},
           "leak_check": {"forbidden_substrings": list(K.FORBIDDEN_INFO_SUBSTRINGS),
                          "bad": leak, "pass": not leak},
           "summary": summarize(rows), "static_summary": st["summary"],
           "c0": os.path.relpath(C0, ROOT),
           "device_sha": K.DEVICE_SHA,
           "seconds": round(time.time() - t0, 2), "seed_rows": rows}
    json.dump(out, open(MAIN_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"main: {len(rows)} lives | zero-drift {len(again) - len(bad)}/{len(again)} "
          f"| leak {'PASS' if not leak else 'RED'}")
    print("wrote", os.path.relpath(MAIN_OUT, ROOT))
    return 0 if (not bad and not leak) else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True,
                    choices=["static", "quiet", "drift", "main"])
    ap.add_argument("--pytest-exit", type=int, default=1)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    return {"static": stage_static, "quiet": stage_quiet,
            "drift": stage_drift, "main": stage_main}[args.stage](args)


if __name__ == "__main__":
    raise SystemExit(main())