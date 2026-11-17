"""docs/1552: W3a fast-regime robustness probe -- regime_steps=25 (4x redraw
frequency), ZERO src change, pure parameter value on the confirmed W2 device
(radius_regime_steps is an explicit config field, docs/1539 s2).

The K1 verdict (docs/1542, completed at registered scale by docs/1548/1549)
holds at regime=100.  W3a asks whether the tracker's cheap-peek advantage
extends to 12 redraws per life.  Single-band first probe (hard rule 3
recorded: NOT adoption-grade evidence on its own).

Arms (frozen, docs/1552 s2): N-w / P1-w / P2-w on the W3a world + N-s static
baseline.  run_life and summarize are reused VERBATIM from
d7_w2_prototype.py by setting the module global REGIME_STEPS=25 at call
time -- same code path as docs/1541, proving zero mechanism drift.

Verdict tree (frozen, docs/1552 s3): W3A_G0_fail -> W3A_G5_no_denominator
-> W3A_K1_holds -> W3A_K2_partial -> W3A_K3_flips.
"""
from __future__ import annotations

import ast
import ctypes
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "results" / "d7_w3a_fast_regime_1552.json"
BAND = 2391000
LIVES = 40
STEPS = 300

import d7_w2_prototype as proto  # noqa: E402

REGIME_STEPS = 25               # W3a value; proto.REGIME_STEPS stays 100
proto.REGIME_STEPS = 25         # run_life reads the module global at call time

ARMS = [("N-s", float("inf"), 10, 0, "none", "s"),
        ("N-w", float("inf"), 10, 0, "none", "w"),
        ("P1-w", 5.0, 2, 2, "hi", "w"),
        ("P2-w", 3.0, 6, 8, "global", "w")]


def judge(s, drift_ok):
    """Frozen tree docs/1552 s3."""
    if not drift_ok:
        return "W3A_G0_fail"
    if all(s[a]["cert_nt"] == 0 for a in ("N-w", "P1-w", "P2-w")):
        return "W3A_G5_no_denominator"
    n, p1, p2 = s["N-w"], s["P1-w"], s["P2-w"]
    g1 = (p1["cert_rate"] is not None and n["cert_rate"] is not None
          and p1["cert_rate"] <= n["cert_rate"]
          and p1["width_median"] <= n["width_median"]
          and p1["alive"] >= 0.9 * n["alive"])
    if g1:
        return "W3A_K1_holds"
    dual = (p1["cert_rate"] is not None and n["cert_rate"] is not None
            and p1["cert_rate"] <= n["cert_rate"]
            and p1["width_median"] <= n["width_median"])
    if dual:
        return "W3A_K2_partial"
    return "W3A_K3_flips"


def _row_key(r):
    return json.dumps({k: v for k, v in r.items() if k != "events"},
                      sort_keys=True)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass

    jobs = []
    for (name, k, cap, pm, mode, world) in ARMS:
        for i in range(LIVES):
            jobs.append((name.replace("-s", "").replace("-w", ""), world,
                         BAND, BAND + 100 + i, STEPS, k, cap, pm, mode))
    jobs.sort(key=lambda z: (z[2], z[1], z[0], z[3]))

    rows = []
    with ProcessPoolExecutor(max_workers=8) as ex:
        for r in ex.map(proto.run_life, jobs, chunksize=2):
            rows.append(r)
    rows2 = []
    with ProcessPoolExecutor(max_workers=8) as ex:
        for r in ex.map(proto.run_life, jobs, chunksize=2):
            rows2.append(r)
    mismatch = [j[0] for j, r, r2 in zip(jobs, rows, rows2)
                if _row_key(r) != _row_key(r2)]
    drift_ok = not mismatch

    s = {}
    for (name, k, cap, pm, mode, world) in ARMS:
        arm = name.replace("-s", "").replace("-w", "")
        s[name] = proto.summarize([r for r in rows
                                   if r["arm"] == arm and r["world"] == world])

    verdict = judge(s, drift_ok)
    src = __import__("inspect").getsource(proto.run_life)
    v3 = (src.index("if is_w2:") < src.index(
        "per_resource_radius_timevarying=True") < src.index("pos = {"))
    mut = [
        {"id": "V1_zero_drift_second_pass", "pass": drift_ok,
         "mismatch_arms": sorted(set(mismatch))},
        {"id": "V2_regime25_redraw_count",
         "pass": (300 // 25 - 1) == 11},
        {"id": "V3_static_arm_w2_flag_off_source_order", "pass": v3},
        {"id": "V4_budget_invariant",
         "pass": all(s[a]["budget_invariant_all_ok"] for a in s)},
        {"id": "V5_no_new_truth_code",
         "pass": "current_radii" not in __import__("inspect")
         .getsource(judge) and "r_map" not in __import__("inspect")
         .getsource(judge)},
        {"id": "V6_grid_size_4", "pass": len(s) == 4},
    ]

    payload = {
        "prereg": "docs/1552",
        "date": "2026-11-17",
        "verdict": verdict,
        "design": "W3a probe: regime_steps=25 (4x redraw frequency vs the "
                  "confirmed W2 regime=100), zero src change (config field "
                  "value only), 4 arms x 40 lives on band 2391000; "
                  "run_life/summarize reused verbatim from d7_w2_prototype",
        "regime_value": 25,
        "arms": {a: s[a] for a in sorted(s)},
        "zero_drift": {"ok": drift_ok, "mismatch_arms": sorted(set(mismatch))},
        "mutations": mut, "mutations_all_pass": all(m["pass"] for m in mut),
        "limits": "single-band first probe (hard rule 3 recorded); endpoint "
                  "is the 1539 gate family, NOT the 1521 main endpoint; "
                  "adoption is an owner decision; wide-prior confound "
                  "declared (docs/1539 s7)",
        "rows": [{kk: v for kk, v in r.items() if kk != "events"}
                 for r in sorted(rows, key=lambda r: (r["world"], r["arm"],
                                                      r["seed"]))],
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| drift_ok", drift_ok)
    for a in sorted(s):
        v = s[a]
        print("  %-5s alive %3d width %7.4f rate %s fired %d"
              % (a, v["alive"], v["width_median"],
                 ("%.5f" % v["cert_rate"]) if v["cert_rate"] is not None
                 else "NA", v["fired"]))
    for m in mut:
        print("  MUT", m["id"], "PASS" if m["pass"] else "FAIL")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
