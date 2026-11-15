"""docs/1148 (main line): stratified re-decomposition of the sparse_8 capture-rate
decline.  PURE OFFLINE -- zero new band, zero new lives, zero src/ changes.

Reuses capdecl1049_decomp's own loaders/factor definitions VERBATIM (import), so
the unstratified baseline must reproduce docs/1050 bit-for-bit (gate G0).

Strata (docs/1148 s2):
  L1 world layout : switches[0].res_positions_sha   (pre-treatment, exogenous)
  L2 pre-phase    : meals_per_phase[0] bins 0/1-2/>=3 (strictly pre-treatment)
  L3 fire lag     : first_fire_step-100 bins 0-2/3-9/>=10 (POST-treatment:
                    descriptive only, never drives the main verdict)

Verdict tree frozen in docs/1148 s3.  Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import sys
import time
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import capdecl1049_decomp as D  # noqa: E402  (top-level is constants only)

PREREG = ROOT / "docs" / ("1148_预注册_主线捕获率递减分层再分解_复用1049口径_"
                          "世界难度分层能否分离收益因子_零新带.md")
OUT = ROOT / "results" / "capstrat1148_stratified_v2_20261114.json"
FIRST_RUN = ROOT / "results" / "capstrat1148_stratified_20261114.json"
BASE = ROOT / "results" / "capdecl1049_decomp.json"
FAM = "sparse_8"
CTRL = "sparse_short6"
MIN_FIRED = 10
BIDX = (1, 2, 3)


def stratum_of(row, lives_row, dim):
    if dim == "L1_layout":
        sw = row.get("switches") or []
        return sw[0].get("res_positions_sha") if sw else None
    if dim == "L2_prephase":
        mp = row.get("meals_per_phase") or [0]
        m0 = int(mp[0])
        return "m0=0" if m0 == 0 else ("m0=1-2" if m0 <= 2 else "m0>=3")
    if dim == "L3_lag":
        # CORRECTED to docs/1050 q2_slices verbatim: lag is relative to the
        # CONTAINING phase start (ffs - (ffs//100)*100), and only ffs>100 counts.
        # The first run wrongly used ffs-100 (equivalent for phase 1 only), which
        # mis-binned phase-2 fires.  See docs/1149 s4 (execution deviation).
        ffs = lives_row.get("ffs")
        if ffs is None or int(ffs) <= D.STEPS_PER_PHASE:
            return "early"
        lag = int(ffs) - (int(ffs) // D.STEPS_PER_PHASE) * D.STEPS_PER_PHASE
        return "lag0-2" if lag <= 2 else ("lag3-9" if lag <= 9 else "lag10+")
    raise ValueError(dim)


def benefit_ci(vals):
    """Frozen docs/1049 s5 method: fresh default_rng(SEEDS[b]) per band."""
    draws = {}
    for b in BIDX:
        arr = np.array(vals[b], dtype=float)
        draws[b] = D.boot_means(arr, np.random.default_rng(D.SEEDS[b]))
    diff = draws[1] - draws[3]
    lo, hi, lo4, hi4 = D.pct_ci(diff)
    means = {b: D.r4(float(np.mean(vals[b]))) for b in BIDX}
    mono = means[1] > means[2] > means[3]
    return {"n_fired": {b: len(vals[b]) for b in BIDX},
            "means": means, "diff_b1_b3": D.r4(float(np.mean(diff))),
            "ci95": [lo4, hi4], "excludes_zero": D.ci_excludes_0(lo4, hi4),
            "monotone_decline": bool(mono)}


def collect(bands, fam, dim):
    """Return {stratum: {band: [alive_t - alive_c for fired lives]}} + counts."""
    vals, counts = {}, {}
    for b in BIDX:
        band = bands[b]
        lives = D.paired(band, fam)
        for lr in lives:
            row = band["index"][(fam, lr["s"], "v015t_S")]
            key = stratum_of(row, lr, dim)
            if key is None:
                key = "_none_"
            counts.setdefault(key, {}).setdefault(b, 0)
            counts[key][b] += 1
            if lr["fired"]:
                vals.setdefault(key, {}).setdefault(b, []).append(lr["at"] - lr["ac"])
    for k in vals:
        for b in BIDX:
            vals[k].setdefault(b, [])
    return vals, counts


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1148 on disk first"
    assert BASE.exists(), "docs/1050 baseline product required for G0"
    t0 = time.time()

    bands = {i + 1: D.load_band(e) for i, e in enumerate(D.BANDS)}
    base = json.loads(BASE.read_text(encoding="utf-8"))

    # ---- G0 reconciliation + unstratified baseline (must equal docs/1050) ----
    lives_all = {b: {f: D.paired(bands[b], f) for f in (FAM, CTRL)} for b in BIDX}
    fts = {b: {f: D.factor_table(bands[b], f, lives_all[b][f]) for f in (FAM, CTRL)}
           for b in BIDX}
    def _fval(d):
        # verified: rate_*/benefit/denominator use "float"; D_trig/D_q2 use "float4"
        return d["float"] if "float" in d else d["float4"]

    g0_bad, g1_bad, g0_checked = [], [], 0
    for b in BIDX:
        for f in (FAM, CTRL):
            ft = fts[b][f]
            ref_block = base["factor_tables"][str(b)][f]   # verified real structure
            for k in ("rate_exposed", "exposure_share", "fired_benefit",
                      "denominator_dq2", "rate_all", "D_trig", "D_q2"):
                ref = ref_block[k]
                assert ref is not None, "G0 must actually compare"
                g0_checked += 2
                fv, rv = _fval(ft[k]), _fval(ref)
                if abs(fv - rv) > 1e-9:
                    g0_bad.append((b, f, k, "float", fv, rv))
                if str(ft[k]["fraction"]) != str(ref["fraction"]):
                    g0_bad.append((b, f, k, "fraction",
                                   str(ft[k]["fraction"]), str(ref["fraction"])))
            g0_checked += 2
            if str(ft["cap_exact"]) != str(ref_block["cap_exact"]):
                g0_bad.append((b, f, "cap_exact",
                               str(ft["cap_exact"]), str(ref_block["cap_exact"])))
            if abs(float(ft["cap_judge_style"])
                   - float(ref_block["cap_judge_style"])) > 1e-9:
                g0_bad.append((b, f, "cap_judge_style",
                               ft["cap_judge_style"], ref_block["cap_judge_style"]))
            for ck, cv in ft["counts"].items():
                g0_checked += 1
                if int(cv) != int(ref_block["counts"][ck]):
                    g0_bad.append((b, f, "counts." + ck, cv, ref_block["counts"][ck]))
            if ft["counts"]["nonfired_alive_violations"] != 0:
                g1_bad.append((b, f, "nonfired_alive"))
            # identity D_trig = rate_all x fired_benefit (exact Fractions)
            ident = (Fraction(ft["rate_all"]["fraction"])
                     * Fraction(ft["fired_benefit"]["fraction"]))
            if ident != Fraction(ft["D_trig"]["fraction"]):
                g1_bad.append((b, f, "identity_D_trig"))
    sep_base = D.separability(lives_all, FAM)
    base_ci = sep_base["fired_benefit"]["ci95"]
    expect_ci = [-0.0234, 0.1873]
    baseline_match = (abs(base_ci[0] - expect_ci[0]) < 1e-9
                      and abs(base_ci[1] - expect_ci[1]) < 1e-9)

    # ---- stratified analysis ----
    dims = {}
    for dim in ("L1_layout", "L2_prephase", "L3_lag"):
        vals, counts = collect(bands, FAM, dim)
        kept, dropped = {}, {}
        for k, v in vals.items():
            if all(len(v[b]) >= MIN_FIRED for b in BIDX):
                kept[k] = benefit_ci(v)
                kept[k]["n_all"] = counts.get(k, {})
            else:
                dropped[k] = {"n_fired": {b: len(v[b]) for b in BIDX}}
        total = sum(sum(c.values()) for c in counts.values())
        expect_total = sum(bands[b]["n"] for b in BIDX)
        dims[dim] = {"n_strata_total": len(counts), "kept": kept, "dropped": dropped,
                     "n_dropped": len(dropped),
                     "G2_complete": total == expect_total,
                     "rows_total": total, "rows_expected": expect_total}

    pre = ("L1_layout", "L2_prephase")
    hits = [(d, k) for d in pre for k, r in dims[d]["kept"].items()
            if r["excludes_zero"] and r["monotone_decline"]]
    late = dims["L3_lag"]["kept"].get("lag10+")
    late_hit = bool(late and late["excludes_zero"] and late["monotone_decline"])
    n_kept_pre = sum(len(dims[d]["kept"]) for d in pre)
    any_mono = any(r["monotone_decline"] for d in pre
                   for r in dims[d]["kept"].values())
    g2_ok = all(dims[d]["G2_complete"] for d in dims)

    if g0_bad or not baseline_match:
        verdict = "reconciliation_failed_refused"
    elif g1_bad:
        verdict = "identity_violation_refused"
    elif n_kept_pre == 0:
        verdict = "no_stratum_with_enough_fired_lives"
    elif hits:
        verdict = "stratified_separation_found"
    elif late_hit:
        verdict = "late_fire_decline_confirmed_descriptive"
    elif any_mono:
        verdict = "still_underpowered_after_stratification"
    else:
        verdict = "stratification_dissolves_trend"

    payload = {"probe": "capstrat1148_stratified", "prereg": "docs/1148",
               "line": "main_algorithm", "verdict": verdict,
               "verdict_tree": "docs/1148 s3 first match frozen",
               "offline": True, "new_band": False, "new_lives": 0,
               "src_modified": False, "device_modified": False,
               "reuse": "capdecl1049_decomp.load_band/paired/factor_table/"
                        "separability/boot_means/pct_ci imported verbatim",
               "family_verdict": FAM, "family_control": CTRL,
               "min_fired_per_band": MIN_FIRED, "boot": D.BOOT,
               "seeds": D.SEEDS,
               "gates": {"G0_reconciliation": {"pass": not g0_bad and baseline_match,
                                               "mismatches": g0_bad,
                                               "unstratified_benefit_ci": base_ci,
                                               "expected_docs1050": expect_ci,
                                               "baseline_match": baseline_match},
                         "G1_identity": {"pass": not g1_bad, "violations": g1_bad},
                         "G2_strata_complete": {"pass": g2_ok},
                         "G3_determinism": "fixed default_rng seeds per band"},
               "unstratified_separability": sep_base,
               "factor_tables": {b: {f: fts[b][f] for f in (FAM, CTRL)} for b in BIDX},
               "dimensions": dims,
               "pre_treatment_hits": hits, "late_fire_hit": late_hit,
               "limits": ["L3 is POST-treatment: descriptive only, never the verdict",
                          "stratification lowers within-stratum variance but adds no samples",
                          "multiple comparisons across strata: any positive finding is "
                          "EXPLORATORY and needs a fresh independent band (hard rule 3)",
                          "docs/1050 verdict and trend warning left unchanged"],
               "resource": "free mem 12.54GB -> workers<=4; single offline process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str),
                   encoding="utf-8")
    print("G0:", not g0_bad, "baseline_match:", baseline_match, "CI:", base_ci)
    print("G1:", not g1_bad, "G2:", g2_ok)
    for d, v in dims.items():
        print(f"{d}: strata {v['n_strata_total']} kept {len(v['kept'])} "
              f"dropped {v['n_dropped']} complete {v['G2_complete']}")
        for k, r in v["kept"].items():
            print(f"   {k}: n={r['n_fired']} means={r['means']} "
                  f"d={r['diff_b1_b3']} CI={r['ci95']} "
                  f"excl0={r['excludes_zero']} mono={r['monotone_decline']}")
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())