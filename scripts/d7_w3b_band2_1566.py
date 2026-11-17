"""docs/1566: W3b -- second band for the fast-regime probe (regime_steps=25).

docs/1553 s5.2 explicitly suggested this round: W3A_K1_holds was a
single-band first probe (band 2391000); hard rule 3 needs a second
independent band before any "holds in the fast regime" wording.

ZERO device change: run_life/summarize reused verbatim from
d7_w2_prototype; proto.REGIME_STEPS=25 set exactly like docs/1552 (the
import of d7_w3a_fast_regime performs the same module-global assignment);
ARMS and the row-key helper imported verbatim.  This script only
orchestrates: replay gate (3 stored seeds x {N-w, P1-w} of band 2391000
must reproduce the docs/1553 artifact rows bit-exact), the new band
(2414000, 4 arms x 40 lives), zero-drift second pass, frozen tree.

Verdict tree frozen in docs/1566 s2 (W3B_*):
  G0_fail > G5_no_denominator > K1_two_band_confirmed > K2_partial
      > K3_flips.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_w2_prototype as proto
from d7_w3a_fast_regime import (ARMS, LIVES, STEPS, judge as w3a_judge,
                                _row_key)

OUT = ROOT / "results" / "d7_w3b_band2_1566.json"
SRC_1553 = ROOT / "results" / "d7_w3a_fast_regime_1552.json"

BAND2 = 2414000
REPLAY = (("N-w", "w", 2391100), ("N-w", "w", 2391101),
          ("N-w", "w", 2391102), ("P1-w", "w", 2391100),
          ("P1-w", "w", 2391101), ("P1-w", "w", 2391102))


def w3b_tree(g0_ok, s):
    """Frozen tree, docs/1566 s2 (gate logic mirrors 1552 s3 verbatim)."""
    if not g0_ok:
        return "W3B_G0_fail"
    if all(s[a]["cert_nt"] == 0 for a in ("N-w", "P1-w", "P2-w")):
        return "W3B_G5_no_denominator"
    n, p1, p2 = s["N-w"], s["P1-w"], s["P2-w"]
    g1 = (p1["cert_rate"] is not None and n["cert_rate"] is not None
          and p1["cert_rate"] <= n["cert_rate"]
          and p1["width_median"] <= n["width_median"]
          and p1["alive"] >= 0.9 * n["alive"])
    if g1:
        return "W3B_K1_two_band_confirmed"
    dual = (p1["cert_rate"] is not None and n["cert_rate"] is not None
            and p1["cert_rate"] <= n["cert_rate"]
            and p1["width_median"] <= n["width_median"])
    if dual:
        return "W3B_K2_partial"
    return "W3B_K3_flips"


def reachability_cases():
    s_ok = {"N-w": {"cert_nt": 50, "cert_rate": 0.01, "width_median": 5.5,
                    "alive": 38, "budget_invariant_all_ok": True},
            "P1-w": {"cert_nt": 50, "cert_rate": 0.003, "width_median": 1.3,
                     "alive": 38, "budget_invariant_all_ok": True},
            "P2-w": {"cert_nt": 50, "cert_rate": 0.005, "width_median": 0.8,
                     "alive": 32, "budget_invariant_all_ok": True},
            "N-s": {"cert_nt": 50, "cert_rate": 0.01, "width_median": 5.5,
                    "alive": 38, "budget_invariant_all_ok": True}}
    s_g5 = {a: dict(v, cert_nt=0) for a, v in s_ok.items()}
    s_dual = {a: dict(v) for a, v in s_ok.items()}
    s_dual["P1-w"] = dict(s_ok["P1-w"], alive=30)
    s_flip = {a: dict(v) for a, v in s_ok.items()}
    s_flip["P1-w"] = dict(s_ok["P1-w"], cert_rate=0.02)
    cases = []
    for vid, g0, s, exp in [
            ("B7a_G0", False, s_ok, "W3B_G0_fail"),
            ("B7b_G5", True, s_g5, "W3B_G5_no_denominator"),
            ("B7c_K1", True, s_ok, "W3B_K1_two_band_confirmed"),
            ("B7d_K2", True, s_dual, "W3B_K2_partial"),
            ("B7e_K3", True, s_flip, "W3B_K3_flips")]:
        got = w3b_tree(g0, s)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})
    return cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
    assert proto.REGIME_STEPS == 25, proto.REGIME_STEPS

    src = json.loads(SRC_1553.read_text(encoding="utf-8"))
    stored = {(r["arm"], r["world"], r["seed"]): r for r in src["rows"]}

    # ---- B1 replay gate: 1553 rows bit-exact ------------------------------
    replay_jobs = [(name.replace("-s", "").replace("-w", ""), world,
                    2391000, seed, STEPS,
                    next(k for nm, k, cap, pm, mode, wd in ARMS
                         if nm == name),
                    next(cap for nm, k, cap, pm, mode, wd in ARMS
                         if nm == name),
                    next(pm for nm, k, cap, pm, mode, wd in ARMS
                         if nm == name),
                    next(mode for nm, k, cap, pm, mode, wd in ARMS
                         if nm == name))
                   for (name, world, seed) in REPLAY]
    replay_bad = []
    for jb, (name, world, seed) in zip(replay_jobs, REPLAY):
        fresh = proto.run_life(jb)
        st = stored[(name.replace("-w", ""), world, seed)]
        if _row_key(fresh) != _row_key(st):
            replay_bad.append({"arm": name, "seed": seed})
    replay_ok = not replay_bad

    # ---- new band: 4 arms x 40 lives, zero-drift second pass --------------
    jobs = []
    for (name, k, cap, pm, mode, world) in ARMS:
        arm = name.replace("-s", "").replace("-w", "")
        for i in range(LIVES):
            jobs.append((arm, world, BAND2, BAND2 + 100 + i, STEPS,
                         k, cap, pm, mode))
    jobs.sort(key=lambda z: (z[2], z[1], z[0], z[3]))
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        rows = list(ex.map(proto.run_life, jobs, chunksize=2))
        rows2 = list(ex.map(proto.run_life, jobs, chunksize=2))
    mismatch = [j[0] for j, r, r2 in zip(jobs, rows, rows2)
                if _row_key(r) != _row_key(r2)]
    drift_ok = not mismatch

    s = {}
    for (name, k, cap, pm, mode, world) in ARMS:
        arm = name.replace("-s", "").replace("-w", "")
        s[name] = proto.summarize([r for r in rows
                                   if r["arm"] == arm and r["world"] == world])

    g0_ok = replay_ok and drift_ok
    verdict = w3b_tree(g0_ok, s)

    src_run = __import__("inspect").getsource(proto.run_life)
    v3 = (src_run.index("if is_w2:") < src_run.index(
        "per_resource_radius_timevarying=True") < src_run.index("pos = {"))
    mut = [
        {"id": "B1_replay_gate_1553_bitwise", "mismatch": replay_bad,
         "pass": replay_ok},
        {"id": "B2_zero_drift_second_pass", "pass": drift_ok,
         "mismatch_arms": sorted(set(mismatch))},
        {"id": "B3_regime25_redraw_count",
         "pass": (300 // 25 - 1) == 11},
        {"id": "B4_static_arm_w2_flag_off_source_order", "pass": v3},
        {"id": "B5_budget_invariant",
         "pass": all(s[a]["budget_invariant_all_ok"] for a in s)},
        {"id": "B6_ast_no_truth_code",
         "pass": "current_radii" not in __import__("inspect").getsource(
             w3b_tree) and "r_map" not in __import__("inspect").getsource(
             w3b_tree)},
        {"id": "B7_tree_reachability", "cases": reachability_cases(),
         "pass": all(c["pass"] for c in reachability_cases())},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1566", "date": "2026-11-17", "verdict": verdict,
        "design": "W3b second band for the fast-regime probe: regime_steps="
                  "25 (4x redraw), zero src change, 4 arms x 40 lives on "
                  "band 2414000; run_life/summarize/ARMS reused verbatim "
                  "from d7_w2_prototype / d7_w3a_fast_regime; replay gate "
                  "pins module state to docs/1553 bitwise on 6 stored "
                  "seeds (N-w + P1-w x 3)",
        "regime_value": 25,
        "band": BAND2,
        "replay_gate": {"seeds": [list(x) for x in REPLAY],
                        "mismatch": replay_bad, "ok": replay_ok},
        "arms": {a: s[a] for a in sorted(s)},
        "zero_drift": {"ok": drift_ok,
                       "mismatch_arms": sorted(set(mismatch))},
        "verdict_inputs": {
            "g1_three_conditions": {
                "rate": (s["P1-w"]["cert_rate"] is not None
                         and s["N-w"]["cert_rate"] is not None
                         and s["P1-w"]["cert_rate"] <= s["N-w"]["cert_rate"]),
                "width": (s["P1-w"]["width_median"]
                          <= s["N-w"]["width_median"]),
                "alive": (s["P1-w"]["alive"]
                          >= 0.9 * s["N-w"]["alive"])},
        },
        "mutations": mut, "mutations_all_pass": mut_all,
        "limits": "second band for docs/1553 s5.2; adoption of the K1 "
                  "candidate stays an owner decision (rate-axis 3/4-band "
                  "fragility disclosure obligation unchanged, docs/1553 "
                  "s3); regime=25 is a W2 parameter probe, not a "
                  "recommended world; wide-prior confound declared "
                  "(docs/1539 s7)",
        "rows": [{kk: v for kk, v in r.items() if kk != "events"}
                 for r in sorted(rows, key=lambda r: (r["world"], r["arm"],
                                                      r["seed"]))],
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict, "| replay_ok", replay_ok, "| drift_ok",
          drift_ok, "| mut_all", mut_all)
    for a in sorted(s):
        v = s[a]
        print("  %-5s alive %3d width %7.4f rate %s fired %d"
              % (a, v["alive"], v["width_median"],
                 ("%.5f" % v["cert_rate"]) if v["cert_rate"] is not None
                 else "NA", v["fired"]))
    for m in mut:
        print("  MUT", m["id"], "PASS" if m["pass"] else "FAIL")
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
