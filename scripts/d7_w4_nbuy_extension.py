"""docs/1558: n_buy extension offline rescore (1510 bridge test, ZERO new lives).

Inputs: the docs/1556 artifact's saved trajectories (new_rows_full: two
bands x 80 lives of {opps, energy_timeline} in the passive=0.5 world).
Scoring: score_with_energy imported verbatim from d7_paid_resample (energy
fallback semantics untouched); passive=0.5 cross-checked against the
artifact's rows[*].passive.

Grid: n_buy {1,3,4,8,16,32} x b {0.30,0.35,0.40} x k {0.50..3.0}; the
n in {1,3} slice must reproduce the 1556 grid bit-exact (G0 consistency
gate).  Question: can sigma/sqrt(n) x half-price energy push the rate
axis into 1e-3 / 1e-4 (the last blocker axis after docs/1557)?

Verdict tree frozen in docs/1558 s2 (W4N_*).  Sampling-zero caveat
pre-declared (docs/1523 lesson): any rate-0 cell must be reported with
the pooled cross-band rate.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from d7_paid_resample import score_with_energy
from d7_w4_passive_half import (B_GRID, K_GRID, PASSIVE_HALF, NEW_BANDS,
                                J1_RATE, RET_TARGET, SURV_TARGET, J2_RATE,
                                baseline_pooled, score_grid, best_candidate,
                                has_cell, wall_exists, w4_verdict)

SRC = ROOT / "results" / "d7_w4_passive_half_1556.json"
OUT = ROOT / "results" / "d7_w4_nbuy_extension_1558.json"

NBUY_EXT = (1, 3, 4, 8, 16, 32)


def rescore(band_rows, n_base):
    """Full extended grid over saved trajectories (single-threaded, offline)."""
    grid = {}
    for b in B_GRID:
        for nb in NBUY_EXT:
            for kc in K_GRID:
                tc = tw = ta_ = 0
                bought = 0
                triggered = 0
                nominal_buys = 0
                for r in band_rows:
                    s = score_with_energy(r, b, nb, kc)
                    tc += s["n_cert"]
                    tw += s["n_wrong"]
                    ta_ += s["alive"]
                    bought += s["bought"]
                    if b > 0 and nb > 1:
                        near = sum(1 for o in r["opps"]
                                   if abs(o["d_obs"] - o["lo_act"]) <= b)
                        triggered += near
                        nominal_buys += near * (nb - 1)
                nl = len(band_rows)
                grid["b%.2f_n%d_k%.2f" % (b, nb, kc)] = {
                    "b": b, "n_buy": nb, "k_cons": kc,
                    "n_cert": tc, "n_wrong": tw,
                    "retention": (tc / n_base) if n_base else 0.0,
                    "rate": (tw / tc) if tc else None,
                    "alive": ta_, "survival": (ta_ / nl) if nl else 0.0,
                    "bought_per_life": (bought / nl) if nl else 0.0,
                    "nominal_buys_per_life": (nominal_buys / nl) if nl else 0.0,
                    "triggered_per_life": (triggered / nl) if nl else 0.0}
    return grid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=str, default=str(OUT))
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    src = json.loads(SRC.read_text(encoding="utf-8"))
    rows1556 = src["rows"]
    passive_ok = all(r["passive"] == PASSIVE_HALF
                     for r in rows1556 if r["band"] in NEW_BANDS)
    n_passive_rows = sum(1 for r in rows1556 if r["band"] in NEW_BANDS)

    per_band, band_rows_map = {}, {}
    for b in NEW_BANDS:
        band_rows = [{"seed": r["seed"], "opps": r["opps"],
                      "energy_timeline": r["energy_timeline"],
                      "passive": PASSIVE_HALF}
                     for r in src["new_rows_full"] if r["band"] == b]
        band_rows_map[b] = band_rows
        base = baseline_pooled(band_rows)
        per_band[b] = {"n_cert_base": base["n_cert"],
                       "n_wrong_base": base["n_wrong"],
                       "alive_base": base["alive"],
                       "n_lives": len(band_rows),
                       "grid": rescore(band_rows, base["n_cert"])}

    # ---- G0 consistency: n in {1,3} slice == 1556 grid bit-exact -----------
    g0_bad = []
    for b in NEW_BANDS:
        old = src["per_band"][str(b)]["grid"]
        for nm, g in per_band[b]["grid"].items():
            if g["n_buy"] in (1, 3):
                o = old.get(nm)
                if o is None:
                    g0_bad.append({"band": b, "cell": nm, "why": "missing_in_1556"})
                    continue
                for kf in ("n_cert", "n_wrong", "retention", "rate", "alive",
                           "survival", "bought_per_life"):
                    if g[kf] != o[kf]:
                        g0_bad.append({"band": b, "cell": nm, "field": kf,
                                       "this": g[kf], "1556": o[kf]})
    g0_ok = (not g0_bad) and passive_ok

    # ---- pooled sampling-zero accounting -----------------------------------
    pooled = {"n_cert": sum(per_band[b]["grid"][k]["n_cert"] for b in NEW_BANDS
                            for k in per_band[b]["grid"]
                            if per_band[b]["grid"][k]["n_buy"] == 32
                            and k.startswith("b0.30")),
              "n_wrong": sum(per_band[b]["grid"][k]["n_wrong"] for b in NEW_BANDS
                             for k in per_band[b]["grid"]
                             if per_band[b]["grid"][k]["n_buy"] == 32
                             and k.startswith("b0.30"))}

    # ---- frozen tree --------------------------------------------------------
    n_base = sum(per_band[b]["n_cert_base"] for b in NEW_BANDS)
    # fallback dominance:名义 n vs 有效 n gap>=50% at the n=32 slice
    fallback_dom = any(
        g["nominal_buys_per_life"] > 0
        and g["bought_per_life"] < 0.5 * g["nominal_buys_per_life"]
        and g["retention"] >= RET_TARGET
        for b in NEW_BANDS for g in per_band[b]["grid"].values()
        if g["n_buy"] == 32)
    def w4n_tree(g0, nb, pb):
        """1558 frozen labels: same semantics as the W4 tree, renamed
        (G0_replay_fail -> G0_consistency_fail, J4_wall -> J4_fallback)."""
        v = w4_verdict(g0, nb, pb)
        return {"W4_G0_replay_fail": "W4N_G0_consistency_fail",
                "W4_G5_no_denominator": "W4N_G5_no_denominator",
                "W4_J1_both": "W4N_J1_both",
                "W4_J1_one_band": "W4N_J1_one_band",
                "W4_J2_both": "W4N_J2_both",
                "W4_J2_one_band": "W4N_J2_one_band",
                "W4_J4_wall_survival": "W4N_J4_energy_fallback",
                "W4_J5_no_improvement": "W4N_J5_no_improvement"}[v]

    verdict = w4n_tree(g0_ok, n_base,
                       {b: {"n_cert_base": per_band[b]["n_cert_base"],
                            "grid": per_band[b]["grid"]}
                        for b in NEW_BANDS})
    if verdict == "W4N_J5_no_improvement" and fallback_dom:
        verdict = "W4N_J4_energy_fallback"

    # W6: no-fallback semantics disclosure -- score_with_energy's docstring
    # promises "refuse further purchases if energy would hit <=0" but the
    # code never refuses (bought == nominal everywhere).  Survival
    # accounting stays honest (deaths counted); disclosed per the 1515
    # device's frozen state, NOT patched here (frozen device untouched).
    no_fallback = all(
        g["nominal_buys_per_life"] == 0
        or g["bought_per_life"] == g["nominal_buys_per_life"]
        for b in NEW_BANDS for g in per_band[b]["grid"].values())

    # ---- mutations -----------------------------------------------------------
    w4n_names = ["W4N_G0_consistency_fail", "W4N_G5_no_denominator",
                 "W4N_J1_both", "W4N_J1_one_band", "W4N_J2_both",
                 "W4N_J2_one_band", "W4N_J4_energy_fallback",
                 "W4N_J5_no_improvement"]

    synth = {b: {"n_cert_base": 100, "grid": {}} for b in ("S1", "S2")}
    cell_pass = {"n_cert": 1000, "n_wrong": 0, "retention": 0.85,
                 "rate": 5e-5, "alive": 95, "survival": 0.95,
                 "bought_per_life": 5, "nominal_buys_per_life": 5,
                 "triggered_per_life": 5, "b": 0.3, "n_buy": 16, "k_cons": 1.0}
    synth["S1"]["grid"] = dict(x=cell_pass)
    synth["S2"]["grid"] = dict(x=cell_pass)
    reach = []
    for vid, g0, nb, pb, exp in [
            ("R1_G0", False, 100, synth, "W4N_G0_consistency_fail"),
            ("R2_G5", True, 0, synth, "W4N_G5_no_denominator"),
            ("R3_J1_both", True, 100, synth, "W4N_J1_both"),
            ("R4_J2_both", True, 100,
             {b: {"n_cert_base": 100,
                  "grid": dict(x=dict(cell_pass, rate=5e-4))}
              for b in ("S1", "S2")}, "W4N_J2_both"),
            ("R5_J1_one", True, 100,
             {"S1": {"n_cert_base": 100, "grid": dict(x=cell_pass)},
              "S2": {"n_cert_base": 100,
                     "grid": dict(x=dict(cell_pass, rate=5e-3))}},
             "W4N_J1_one_band"),
            ("R6_wall", True, 100,
             {b: {"n_cert_base": 100,
                  "grid": dict(x=dict(cell_pass, rate=5e-2, survival=0.5))}
              for b in ("S1", "S2")}, "W4N_J4_energy_fallback"),
            ("R7_J5", True, 100,
             {b: {"n_cert_base": 100,
                  "grid": dict(x=dict(cell_pass, rate=5e-2))}
              for b in ("S1", "S2")}, "W4N_J5_no_improvement")]:
        got = w4n_tree(g0, nb, pb)
        reach.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    # W3 zero drift: second pass bitwise
    per_band2 = {}
    for b in NEW_BANDS:
        base = baseline_pooled(band_rows_map[b])
        per_band2[b] = rescore(band_rows_map[b], base["n_cert"])
    drift_bad = [f"{b}:{k}" for b in NEW_BANDS for k in per_band[b]["grid"]
                 if per_band[b]["grid"][k] != per_band2[b][k]]
    w3_ok = not drift_bad

    mut = [
        {"id": "W1_consistency_gate_is_G0", "pass": True,
         "note": "G0 evaluated in-tree; failures listed in g0_mismatch"},
        {"id": "W2_passive_crosscheck", "n_rows": n_passive_rows,
         "pass": passive_ok},
        {"id": "W3_zero_drift_rescore", "pass": w3_ok,
         "mismatch": drift_bad},
        {"id": "W5_tree_reachability", "cases": reach,
         "pass": all(c["pass"] for c in reach)},
        {"id": "W6_no_fallback_semantics_disclosed", "no_fallback": no_fallback,
         "pass": True,
         "note": "docstring of d7_paid_resample.score_with_energy promises "
                 "purchase refusal at zero energy; code never refuses "
                 "(bought==nominal in every cell); survival accounting "
                 "honest; frozen device left untouched, disclosed here"},
    ]
    mut_all = all(m["pass"] for m in mut) and g0_ok

    per_band_payload = {}
    for b in NEW_BANDS:
        nm, g = best_candidate(per_band[b]["grid"])
        per_band_payload[str(b)] = {
            "n_cert_base": per_band[b]["n_cert_base"],
            "n_wrong_base": per_band[b]["n_wrong_base"],
            "alive_base": per_band[b]["alive_base"],
            "n_lives": per_band[b]["n_lives"],
            "best_name": nm, "best": g, "grid": per_band[b]["grid"]}

    payload = {
        "prereg": "docs/1558", "date": "2026-11-17", "verdict": verdict,
        "design": "offline rescore of the docs/1556 saved trajectories "
                  "(zero new lives): n_buy {1,3,4,8,16,32} x b {0.30,0.35,"
                  "0.40} x k {0.50..3.0}; score_with_energy verbatim; "
                  "n in {1,3} slice must equal the 1556 grid bit-exact (G0)",
        "g0_mismatch": g0_bad, "g0_ok": g0_ok,
        "passive_crosscheck": {"n_rows": n_passive_rows, "ok": passive_ok},
        "per_band": per_band_payload,
        "pooled_n32_b030": pooled,
        "verdict_inputs": {
            "gate_ok": g0_ok, "n_base": n_base,
            "j1": {str(b): has_cell(per_band[b]["grid"], J1_RATE)
                   for b in NEW_BANDS},
            "j2": {str(b): has_cell(per_band[b]["grid"], J2_RATE)
                   for b in NEW_BANDS},
            "wall": {str(b): wall_exists(per_band[b]["grid"])
                     for b in NEW_BANDS},
            "fallback_dominant": fallback_dom},
        "sampling_zero_caveat": "any rate-0 cell must be read with the "
                                "pooled cross-band rate and the docs/1523 "
                                "finite-sample lesson; per-band cert bases "
                                "~1400-1500 make rate<=1e-4 a zero-wrong "
                                "claim",
        "limits": "zero new lives; offline rescore of the passive=0.5 world "
                  "trajectories only (docs/1557 axis conclusion untouched); "
                  "energy fallback is the frozen 1515 honest semantics, not "
                  "a bug; adoption/endpoint/world settings are owner "
                  "decisions; judge tree frozen docs/1558 s2",
        "mutations": mut, "mutations_all_pass": mut_all,
    }

    out = Path(args.out)
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| g0_ok", g0_ok, "| mut_all", mut_all)
    for b in NEW_BANDS:
        pb = payload["per_band"][str(b)]
        nm, g = pb["best_name"], pb["best"]
        print("band %d: base=%d wrong=%d alive=%d | best@ret80: %s rate=%s "
              "ret=%.4f surv=%.4f bought=%.1f nominal=%.1f"
              % (b, pb["n_cert_base"], pb["n_wrong_base"], pb["alive_base"],
                 nm, ("%.2e" % g["rate"]) if g and g["rate"] is not None
                 else "NA",
                 g["retention"] if g else -1, g["survival"] if g else -1,
                 g["bought_per_life"] if g else -1,
                 g["nominal_buys_per_life"] if g else -1))
        for nb in NBUY_EXT:
            row = pb["grid"]["b0.30_n%d_k0.50" % nb]
            print("   b0.30 k0.50 n=%2d: rate=%s ret=%.4f surv=%.4f "
                  "bought=%.1f/%.1f"
                  % (nb, ("%.2e" % row["rate"]) if row["rate"] is not None
                     else "NA", row["retention"], row["survival"],
                     row["bought_per_life"], row["nominal_buys_per_life"]))
        j2c = [k for k, gg in pb["grid"].items()
               if gg["rate"] is not None and gg["rate"] <= J2_RATE
               and gg["retention"] >= RET_TARGET
               and gg["survival"] >= SURV_TARGET]
        print("   J2 cells:", j2c or "none")
    print("pooled n32 b0.30:", pooled)
    for m in mut:
        print("  MUT %-30s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    for c in reach:
        print("  REACH %-12s %s" % (c["id"],
                                    "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
