"""docs/1548: completion run of the docs/1541 frozen W2-confirmation design.

docs/1542 advertised "two bands x 80 lives, 960 lives + anchors" but
scripts/d7_w2_confirm.py (lines 103-107) actually ran only 40 lives per
band (rows=480 + 80 anchor), and band C readings were never merged with
the docs/1540 prototype segment (2351100-1139).  That execution-scale
deviation is recorded by correction doc 1547; THIS script completes the
frozen 1541 design without touching either prior script:

  band C  = 2351000, ALL seeds 2351100-2351179 rerun (80 lives):
            2351100-1139 = deterministic replay of the docs/1540 prototype
            segment; 2351140-1179 = deterministic replay of the docs/1542
            confirm segment;
  band D' = 2361000, ALL seeds 2361100-2361179 (80 lives):
            2361100-1139 = deterministic replay of the docs/1542 confirm
            segment; 2361140-1179 = the only NEWLY EXECUTED lives (40 seeds
            x 6 arm-worlds = 240 new lives);
  anchors = 2301000/2302000 Q1 replay (80 lives, deterministic replay too).

Execution scale: rows = 960 + 80 anchor replay rows; newly executed lives
= 240; no new band (all seeds inside the 1541-registered segments).

ZERO-DRIFT GATE (execution guard, NOT a verdict-tree node): overlapping
seed segments must match prior artifacts bit-exact on all 16 row fields --
  2351100-1139 == results/d7_w2_prototype_1539.json (docs/1540)
  2351140-1179 == results/d7_w2_confirm_1541.json  band C (docs/1542)
  2361100-1139 == results/d7_w2_confirm_1541.json  band D'(docs/1542)
Any mismatch => stop, no artifact, no verdict (audit for owner).

VERDICT: the frozen docs/1541 K-tree re-evaluated on 80-lives-per-band
full readings.  judge()/BANDS are imported verbatim from
d7_w2_confirm.py (NOT reimplemented, NOT modified).

MUTATIONS (docs/1541 s4, six items): V2 ("K5/K1/K2/K3/K4 reachable via
synthetic readings") was MISSING from the 1542 artifact (only 5 items);
this run supplies it, style-aligned with the docs/1539 s5 H8 3-case
verdict-tree check.  K0 reachability is covered by V1 per 1541 s4.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from d7_w2_prototype import run_life, summarize, ARMS, REF_Q1, STEPS
from d7_w2_confirm import judge, BANDS

OUT = ROOT / "results" / "d7_w2_confirm_full_1548.json"
LIVES = 80  # per band, per arm, per world -- the frozen 1541 scale

PROTO = ROOT / "results" / "d7_w2_prototype_1539.json"
CONFIRM = ROOT / "results" / "d7_w2_confirm_1541.json"

# all fields stored in prior artifacts' rows (rows exclude "events")
ROW_FIELDS = ("arm", "world", "band", "seed", "alive", "meals", "energy",
              "lo_know", "hi", "width", "dp_med", "fired", "probe_hit",
              "probe_miss", "blocked", "budget_ok")


def row_equal(a, b):
    """Bit-exact comparison on all stored fields (floats: exact ==)."""
    for f in ROW_FIELDS:
        if a[f] != b[f]:
            return False, f, a[f], b[f]
    return True, None, None, None


def zero_drift_check(rows):
    """Three overlapping segments must match prior artifacts bit-exact."""
    prior = {}
    proto = json.loads(PROTO.read_text(encoding="utf-8"))
    for r in proto["rows"]:
        prior[("proto", r["band"], r["world"], r["arm"], r["seed"])] = r
    conf = json.loads(CONFIRM.read_text(encoding="utf-8"))
    for r in conf["rows"]:
        prior[("confirm", r["band"], r["world"], r["arm"], r["seed"])] = r

    mine = {(r["band"], r["world"], r["arm"], r["seed"]): r for r in rows}
    segments = [
        ("2351100-2351139_vs_d7_w2_prototype_1539_docs1540", "proto", 2351000,
         range(2351100, 2351140)),
        ("2351140-2351179_vs_d7_w2_confirm_1541_docs1542_bandC", "confirm",
         2351000, range(2351140, 2351180)),
        ("2361100-2361139_vs_d7_w2_confirm_1541_docs1542_bandD", "confirm",
         2361000, range(2361100, 2361140)),
    ]
    seg_reports, all_ok = [], True
    for name, src, band, seeds in segments:
        matched = mismatched = missing = 0
        first_bad = None
        for seed in seeds:
            for (arm, _k, _cap, _pm, _mode) in ARMS:
                for world in ("s", "w"):
                    key = (band, world, arm, seed)
                    p = prior.get((src, band, world, arm, seed))
                    m = mine.get(key)
                    if p is None or m is None:
                        missing += 1
                        all_ok = False
                        continue
                    ok, field, va, vb = row_equal(p, m)
                    if ok:
                        matched += 1
                    else:
                        mismatched += 1
                        all_ok = False
                        if first_bad is None:
                            first_bad = {"key": [band, world, arm, seed],
                                         "field": field, "prior": va,
                                         "this": vb}
        seg_reports.append({"segment": name, "matched": matched,
                            "mismatched": mismatched, "missing": missing,
                            "ok": mismatched == 0 and missing == 0,
                            "first_mismatch": first_bad})
    return {"segments": seg_reports, "matched_total": sum(
                s["matched"] for s in seg_reports),
            "ok": all_ok}


# ---- V2: synthetic readings for the frozen judge (docs/1539 s5 style) ----
def _rd(rate, width, alive, nt=50):
    return {"n_lives": 80, "alive": alive, "width_median": width,
            "cert_nt": nt, "cert_rate": rate}


def _sbands(bc, bd):
    """Per-band W2 readings: bc/bd = (p1_rate, p1_width, p1_alive,
    n_rate, n_width, n_alive)."""
    out = {}
    for band, v in (("2351000", bc), ("2361000", bd)):
        p1r, p1w, p1a, nr, nw, na = v
        out[band] = {("N", "w"): _rd(nr, nw, na),
                     ("P1", "w"): _rd(p1r, p1w, p1a),
                     ("P2", "w"): _rd(0.01, 1.0, 70)}
    return out


def _spooled(nt=50):
    return {("N", "w"): _rd(0.010, 5.5, 160, nt),
            ("P1", "w"): _rd(0.007, 1.8, 160, nt),
            ("P2", "w"): _rd(0.008, 0.7, 130, nt)}


def _jsonable(o):
    """JSON-safe copy: tuple keys -> "N|w" strings (serialization only;
    judge inputs are untouched).  Fix for the tuple-key crash found on the
    first execution attempt (no artifact existed yet; design/tree zero
    change; disclosed in the results doc)."""
    if isinstance(o, dict):
        return {("%s|%s" % k if isinstance(k, tuple) else k): _jsonable(v)
                for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    return o


def v2_cases():
    """Five synthetic cases, one per verdict K5/K1/K2/K3/K4 (K0 -> V1)."""
    k1 = ((0.007, 1.8, 80, 0.010, 5.5, 80), (0.007, 1.8, 80, 0.010, 5.5, 80))
    k2 = ((0.007, 1.8, 80, 0.010, 5.5, 80), (0.012, 1.8, 80, 0.010, 5.5, 80))
    k3 = ((0.007, 1.8, 60, 0.010, 5.5, 80), (0.007, 1.8, 60, 0.010, 5.5, 80))
    k4 = ((0.012, 1.8, 80, 0.010, 5.5, 80), (0.007, 1.8, 60, 0.010, 5.5, 80))
    cases = [
        {"id": "V2_K5_no_denominator", "expected": "K5_no_denominator",
         "s": _spooled(nt=0), "s_band": _sbands(*k1),
         "reason": "all W2 pooled cert_nt=0 (s_band unreachable)"},
        {"id": "V2_K1_confirmed", "expected": "K1_confirmed",
         "s": _spooled(), "s_band": _sbands(*k1),
         "reason": "both bands pass G1 (rate/width/alive)"},
        {"id": "V2_K2_one_band", "expected": "K2_one_band",
         "s": _spooled(), "s_band": _sbands(*k2),
         "reason": "band D' fails G1 via rate, band C passes"},
        {"id": "V2_K3_mixed", "expected": "K3_mixed",
         "s": _spooled(), "s_band": _sbands(*k3),
         "reason": "both bands fail G1 via alive only, dual signal holds"},
        {"id": "V2_K4_no_effect", "expected": "K4_no_effect",
         "s": _spooled(), "s_band": _sbands(*k4),
         "reason": "no band passes, band C loses the rate axis too"},
    ]
    for c in cases:
        got = judge(True, c["s"], c["s_band"])
        c["got"] = got
        c["pass"] = got == c["expected"]
    return cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    # ---- anchor gate (deterministic replay of the 1541 anchor) --------------
    anchor_jobs = [("Z", "s", band, band + 100 + i, STEPS, 3.0, 6, 8,
                    "global")
                   for band in (2301000, 2302000) for i in range(40)]
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        anchor_rows = list(ex.map(run_life, anchor_jobs, chunksize=2))
    a = summarize(anchor_rows)
    anchor_ok = (a["alive"] == REF_Q1["alive"]
                 and abs(a["width_median"] - REF_Q1["width_median"]) < 1e-3
                 and a["cert_wrong"] == REF_Q1["cert_wrong"]
                 and a["fired"] == REF_Q1["fired"])

    # ---- full frozen-scale jobs: 3 arms x 2 worlds x 2 bands x 80 seeds ----
    jobs = []
    for band_s in BANDS:
        band = int(band_s)
        for (name, k, cap, pm, mode) in ARMS:
            for i in range(LIVES):
                jobs.append((name, "s", band, band + 100 + i, STEPS, k, cap,
                             pm, mode))
                jobs.append((name, "w", band, band + 100 + i, STEPS, k, cap,
                             pm, mode))
    jobs.sort(key=lambda z: (z[2], z[1], z[0], z[3]))
    assert len(jobs) == 960, len(jobs)

    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for r in ex.map(run_life, jobs, chunksize=2):
            rows.append(r)

    # ---- zero-drift gate (execution guard; RED => stop, no artifact) -------
    zd = zero_drift_check(rows)
    if not zd["ok"]:
        print("ZERO-DRIFT GATE RED -- stop, no artifact, no verdict")
        print(json.dumps(zd, ensure_ascii=False, indent=1))
        return 2

    # ---- readings: pooled over both bands (160) and per band (80) ----------
    s = {}
    s_band = {b: {} for b in BANDS}
    for (name, k, cap, pm, mode) in ARMS:
        for world in ("s", "w"):
            sub = [r for r in rows if r["arm"] == name and r["world"] == world]
            s[(name, world)] = summarize(sub)
            for b in BANDS:
                sb = [r for r in sub if r["band"] == int(b)]
                s_band[b][(name, world)] = summarize(sb)

    verdict = judge(anchor_ok, s, s_band)

    v2c = v2_cases()
    mut = [
        {"id": "V1_K0_outranks",
         "got": judge(False, s, s_band),
         "expected": "K0_impl_fail",
         "pass": judge(False, s, s_band) == "K0_impl_fail"},
        {"id": "V2_K_tree_reachable_synthetic",
         "pass": all(c["pass"] for c in v2c),
         "cases": [_jsonable(c) for c in v2c]},
        {"id": "V3_determinism",
         "pass": json.dumps(run_life(jobs[0]), sort_keys=True)
                 == json.dumps(run_life(jobs[0]), sort_keys=True)},
        {"id": "V4_no_truth_recompute",
         "pass": "* 1000003" not in __import__("inspect").getsource(run_life)
                 and "_maybe_shift" not in __import__("inspect")
                 .getsource(run_life)
                 and "current_radii()" in __import__("inspect")
                 .getsource(run_life)},
        {"id": "V5_budget_invariant",
         "pass": all(v["budget_invariant_all_ok"]
                     for v in list(s.values())
                     + [vv for b in BANDS for vv in s_band[b].values()])},
        {"id": "V6_band_composition_recorded", "band_composition": {
            "2351000": "all 80 seeds rerun this round: 2351100-1139 (40 "
                       "consumed by docs/1540 prototype) + 2351140-1179 (40 "
                       "consumed by docs/1542 confirm) -- both segments "
                       "deterministic replays, zero-drift verified "
                       "bit-exact vs prior artifacts",
            "2361000": "all 80 seeds: 2361100-1139 (40 consumed by "
                       "docs/1542 confirm, deterministic replay, zero-drift "
                       "verified) + 2361140-1179 (40 newly executed this "
                       "round)"},
         "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1548 (completion of the docs/1541 frozen design; "
                  "docs/1542 execution-scale deviation recorded by "
                  "correction doc 1547)",
        "date": "2026-11-17", "verdict": verdict,
        "design": "completion run of docs/1541 frozen design: six arms x "
                  "{static, W2} x two bands x 80 lives = 960 rows + 80 "
                  "anchor replay rows; judge imported verbatim from "
                  "d7_w2_confirm.py (tree unchanged); zero-drift gate on "
                  "three overlapping segments (execution guard, not a "
                  "tree node)",
        "execution_scale": {
            "rows": len(rows), "anchor_rows": len(anchor_rows),
            "lives_total": len(rows) + len(anchor_rows),
            "newly_executed_lives": 240,
            "newly_executed_seeds": "2361140-2361179 x 6 arm-worlds",
            "deterministic_replay_lives": 720 + 80,
            "new_bands": 0,
            "note": "completes the advertised 1541 scale; docs/1542 "
                    "actually ran rows=480+80 anchors (40 lives/band, "
                    "band C not merged with the 1540 segment)"},
        "contract_tests": {"files": ["tests/test_timevarying_radius.py",
                                     "tests/test_per_resource_radius_"
                                     "contract.py"],
                           "recorded_separately_in_results_doc": True},
        "anchor_gate": {"readings": {kk: a[kk] for kk in
                                     ("alive", "width_median", "cert_wrong",
                                      "fired")}, "ref": REF_Q1,
                        "ok": anchor_ok},
        "zero_drift_gate": zd,
        "band_composition": mut[-1]["band_composition"],
        "arms_pooled": {"%s|%s" % key: s[key] for key in sorted(s)},
        "arms_per_band": {b: {"%s|%s" % key: s_band[b][key]
                              for key in sorted(s_band[b])}
                          for b in BANDS},
        "g1_per_band": {b: {
            "N_w_rate": s_band[b][("N", "w")]["cert_rate"],
            "P1_w_rate": s_band[b][("P1", "w")]["cert_rate"],
            "N_w_width": s_band[b][("N", "w")]["width_median"],
            "P1_w_width": s_band[b][("P1", "w")]["width_median"],
            "N_w_alive": s_band[b][("N", "w")]["alive"],
            "P1_w_alive": s_band[b][("P1", "w")]["alive"],
            "N_w_cert_nt": s_band[b][("N", "w")]["cert_nt"],
            "P1_w_cert_nt": s_band[b][("P1", "w")]["cert_nt"],
        } for b in BANDS},
        "limits": "endpoint is the 1539 gate family, NOT the 1521 main "
                  "endpoint; adoption is an owner decision; wide-prior "
                  "confound declared (docs/1539 s7); this is a completion "
                  "run of the frozen 1541 design, NOT a new experiment "
                  "round",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{kk: v for kk, v in r.items() if kk != "events"}
                 for r in sorted(rows, key=lambda r: (r["band"], r["world"],
                                                      r["arm"], r["seed"]))],
        "anchor_rows": [{kk: v for kk, v in r.items() if kk != "events"}
                        for r in sorted(anchor_rows,
                                        key=lambda r: (r["band"], r["seed"],
                                                       r["world"],
                                                       r["arm"]))],
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| anchor_ok", anchor_ok,
          "| zero_drift_ok", zd["ok"], "| mut_all", mut_all)
    for b in BANDS:
        g = payload["g1_per_band"][b]
        print("band %s: P1w rate %.5f vs Nw %.5f | width %.4f vs %.4f | "
              "alive %d vs %d | nt %d vs %d"
              % (b, g["P1_w_rate"] or -1, g["N_w_rate"] or -1,
                 g["P1_w_width"], g["N_w_width"], g["P1_w_alive"],
                 g["N_w_alive"], g["P1_w_cert_nt"], g["N_w_cert_nt"]))
    for key in sorted(s):
        v = s[key]
        print("  %-8s alive=%3d width=%.4f rate=%s fired=%d"
              % ("%s|%s" % key, v["alive"], v["width_median"],
                 ("%.5f" % v["cert_rate"]) if v["cert_rate"] is not None
                 else "NA", v["fired"]))
    for seg in zd["segments"]:
        print("  ZD %-52s matched=%d mis=%d miss=%d %s"
              % (seg["segment"], seg["matched"], seg["mismatched"],
                 seg["missing"], "OK" if seg["ok"] else "RED"))
    for m in mut:
        print("  MUT %-34s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
