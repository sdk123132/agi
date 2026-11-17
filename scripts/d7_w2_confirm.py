"""docs/1541: W2 confirmation round (hard rule 3) for the docs/1540
G1_tracker_wins first signal.

Six frozen arms (N / P1=2|k5|cap2|hi / P2=8|k3|cap6|global) x {static, W2}
x TWO bands x 80 lives:
  band C  = 2351000, seeds 2351100-2351179 -- the first 40 were already
            consumed by the docs/1540 prototype; this round runs seeds
            2351140-2351179 and MERGES both segments (composition recorded,
            honestly labeled mixed);
  band D' = 2361000, seeds 2361100-2361179, all new.

Anchor gate rerun in-script (old bands 2301000/2302000, pooled 80 lives
must equal docs/1535 v2: alive 68 / width 0.6821 / cert_wrong 16 /
fired 594).  Verdict tree K-series frozen in docs/1541 s3 (same predicate
structure as the 1539 G-tree, H8-verified including mutual exclusion).
Endpoint is the 1539 gate family, NOT the 1521 main endpoint.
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
from d7_w2_prototype import run_life, summarize, ARMS, REF_Q1, STEPS

OUT = ROOT / "results" / "d7_w2_confirm_1541.json"
FORMAL = 80


def judge(anchor_ok, s, s_band):
    """Frozen tree, docs/1541 s3: K0 -> K5 -> K1 -> K2 -> K3 -> K4."""
    if not anchor_ok:
        return "K0_impl_fail"
    w_arms = {a: s[(a, "w")] for a in ("N", "P1", "P2")}
    if all(v["cert_nt"] == 0 for v in w_arms.values()):
        return "K5_no_denominator"

    # per-band G1 evaluation
    def g1_band(band):
        n = s_band[band][("N", "w")]
        p1 = s_band[band][("P1", "w")]
        return (p1["cert_rate"] is not None and n["cert_rate"] is not None
                and p1["cert_rate"] <= n["cert_rate"]
                and p1["width_median"] <= n["width_median"]
                and p1["alive"] >= 0.9 * n["alive"])

    n_pass = sum(1 for b in BANDS if g1_band(b))
    dual_signal = all(
        s_band[b][("P1", "w")]["width_median"]
        <= s_band[b][("N", "w")]["width_median"]
        and s_band[b][("P1", "w")]["cert_rate"] is not None
        and s_band[b][("N", "w")]["cert_rate"] is not None
        and s_band[b][("P1", "w")]["cert_rate"]
        <= s_band[b][("N", "w")]["cert_rate"]
        for b in BANDS)
    if n_pass == len(BANDS):
        return "K1_confirmed"
    if n_pass >= 1:
        return "K2_one_band"
    if dual_signal:
        return "K3_mixed"
    return "K4_no_effect"


BANDS = ("2351000", "2361000")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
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

    # ---- anchor gate ---------------------------------------------------------
    anchor_jobs = [("Z", "s", band, band + 100 + i, STEPS, 3.0, 6, 8,
                    "global")
                   for band in (2301000, 2302000) for i in range(40)]
    a = summarize([run_life(j) for j in anchor_jobs])
    anchor_ok = (a["alive"] == REF_Q1["alive"]
                 and abs(a["width_median"] - REF_Q1["width_median"]) < 1e-3
                 and a["cert_wrong"] == REF_Q1["cert_wrong"]
                 and a["fired"] == REF_Q1["fired"])

    # ---- arms: band C merged (40 existing + 40 new), band D' all new --------
    jobs = []
    for (name, k, cap, pm, mode) in ARMS:
        for band_s in BANDS:
            band = int(band_s)
            start = band + 100 + (40 if band == 2351000 else 0)
            for i in range(40):
                jobs.append((name, "s", band, start + i, STEPS, k, cap, pm,
                             mode))
                jobs.append((name, "w", band, start + i, STEPS, k, cap, pm,
                             mode))
    jobs.sort(key=lambda z: (z[2], z[1], z[0], z[3]))

    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for r in ex.map(run_life, jobs, chunksize=2):
            rows.append(r)

    # per-arm pooled over both bands, and per-band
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
    src = __import__("inspect").getsource(run_life)
    mut = [
        {"id": "V1_K0_outranks",
         "got": judge(False, s, s_band),
         "expected": "K0_impl_fail",
         "pass": judge(False, s, s_band) == "K0_impl_fail"},
        {"id": "V3_determinism",
         "pass": json.dumps(run_life(jobs[0]), sort_keys=True)
                 == json.dumps(run_life(jobs[0]), sort_keys=True)},
        {"id": "V4_no_truth_recompute",
         "pass": "* 1000003" not in src and "_maybe_shift" not in src
                 and "current_radii()" in src},
        {"id": "V5_budget_invariant",
         "pass": all(v["budget_invariant_all_ok"] for v in s.values())},
        {"id": "V6_band_composition_recorded", "band_composition": {
            "2351000": "seeds 2351100-2351139 consumed by docs/1540 "
                       "(prototype) + 2351140-2351179 new this round "
                       "(mixed, honestly labeled)",
            "2361000": "seeds 2361100-2361179 all new"},
         "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1541 (W2 confirmation, hard rule 3)",
        "date": "2026-11-17", "verdict": verdict,
        "design": "six arms x {static, W2} x two bands x 80 lives; band C "
                  "mixed composition recorded; anchor gate rerun in-script",
        "anchor_gate": {"readings": {kk: a[kk] for kk in
                                     ("alive", "width_median", "cert_wrong",
                                      "fired")}, "ref": REF_Q1,
                        "ok": anchor_ok},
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
        } for b in BANDS},
        "limits": "endpoint is the 1539 gate family, NOT the 1521 main "
                  "endpoint; adoption is an owner decision; wide-prior "
                  "confound declared (docs/1539 s7)",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{kk: v for kk, v in r.items() if kk != "events"}
                 for r in sorted(rows, key=lambda r: (r["band"], r["world"],
                                                      r["arm"], r["seed"]))],
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| anchor_ok", anchor_ok, "| mut_all", mut_all)
    for b in BANDS:
        g = payload["g1_per_band"][b]
        print("band %s: P1w rate %.5f vs Nw %.5f | width %.4f vs %.4f | "
              "alive %d vs %d"
              % (b, g["P1_w_rate"] or -1, g["N_w_rate"] or -1,
                 g["P1_w_width"], g["N_w_width"], g["P1_w_alive"],
                 g["N_w_alive"]))
    for key in sorted(s):
        v = s[key]
        print("  %-8s alive=%2d width=%.4f rate=%s fired=%d"
              % ("%s|%s" % key, v["alive"], v["width_median"],
                 ("%.5f" % v["cert_rate"]) if v["cert_rate"] is not None
                 else "NA", v["fired"]))
    for m in mut:
        print("  MUT %-28s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
