"""docs/1403: independent recheck of the UNREL decoupling report.

The report answers owner's "is this causal inference?" and its numbers are
already quoted by the v3 manuscript material, yet it had never been verified.

Slopes are recomputed by ordinary least squares from the RAW curve mean points
(5 driver-failure rates), never taken from the product's own `slope` field --
the truth is the observed means, not the derived statistic (docs/1387/1402 lesson).

Zero new band, zero new world, zero new lives; inbox read-only.
"""
from __future__ import annotations

import ctypes

_k = ctypes.windll.kernel32
_k.SetProcessAffinityMask(_k.GetCurrentProcess(), 0xFFFF)

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "inbox" / "glm_unrel_out_20261115"
OUT = ROOT / "results" / "unrel_decoupling_recheck_1403_rerun.json"
TOL = 1e-5


def ols_slope(xs, ys):
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    return num / den if den else 0.0


def curve_slope(curve, ps):
    """Toy track stores {mean,sd,n} per point; real track stores a bare float."""
    keys = [str(p) for p in ps]
    if not all(k in curve for k in keys):
        return None
    ys = []
    for k in keys:
        v = curve[k]
        ys.append(v["mean"] if isinstance(v, dict) else float(v))
    return ols_slope(list(ps), ys)


def main():
    toy = json.loads((D / "glm_unrel_toy_resume_20261115.json").read_text(encoding="utf-8"))
    real = json.loads((D / "glm_unrel_real_resume_20261115.json").read_text(encoding="utf-8"))
    ps_t, ps_r = toy["ps"], real["ps"]

    # --- C1: toy slopes recomputed from raw curves ---
    toy_rows, toy_bad, missing = [], [], []
    p1 = toy["WU_curves"]["P1"]
    for name, curve in p1.items():
        s = curve_slope(curve, ps_t)
        rep = toy["WU_slopes_P1"].get(name, {}).get("slope")
        if s is None:
            missing.append(name)
            continue
        # docs/1404 §3 self-correction: BASE series carry no reported slope at
        # all. Treating "not reported" as a mismatch adds a constraint the
        # report never claimed (institutional patch 4, same pattern as 1391).
        if rep is None:
            toy_rows.append({"series": name, "recomputed": round(s, 6),
                             "reported": None, "status": "not_reported"})
            continue
        ok = abs(s - rep) <= TOL
        toy_rows.append({"series": name, "recomputed": round(s, 6),
                         "reported": rep, "status": "match" if ok else "MISMATCH"})
        if not ok:
            toy_bad.append(name)

    def get(series):
        for r in toy_rows:
            if r["series"] == series:
                return r["recomputed"]
        return None

    d_f1, m_f1, m_f2 = get("D|f1"), get("M|f1"), get("M|f2")
    ratio_f1 = (d_f1 / m_f1) if (d_f1 and m_f1) else None
    ratio_f2 = (get("D|f2") / m_f2) if (get("D|f2") and m_f2) else None
    c1 = (not toy_bad) and ratio_f1 is not None and abs(ratio_f1 - 29.62) < 0.1 \
        and ratio_f2 is not None and abs(ratio_f2 - 24.66) < 0.1

    # --- C2/C3: real track verdicts and M slopes ---
    verdicts = real["real_verdicts"]
    n_combos = len(verdicts)
    n_dec = sum(1 for v in verdicts.values() if v.get("class") == "DECOUPLED")
    real_rows, real_bad = [], []
    for name, curve in real["real_curves_wrong_rate"].items():
        s = curve_slope(curve, ps_r)
        rep = real["real_slopes_wrong_rate"].get(name, {}).get("slope")
        if s is None:
            missing.append(name)
            continue
        if rep is None:
            real_rows.append({"series": name, "recomputed": round(s, 6),
                              "reported": None, "status": "not_reported"})
            continue
        ok = abs(s - rep) <= TOL
        real_rows.append({"series": name, "recomputed": round(s, 6),
                          "reported": rep, "status": "match" if ok else "MISMATCH"})
        if not ok:
            real_bad.append(name)
    m_all_zero = all(r["recomputed"] == 0.0 for r in real_rows if r["series"].endswith("|M"))
    c2 = (n_combos == 9 and n_dec == 8)
    c3 = m_all_zero
    c4 = (real.get("recon_all_ok") is True)

    # --- C5: does the report itself state the semantic limit? ---
    rep_txt = (ROOT / "inbox" / "glm_unrel_report_20261115.md").read_text(
        encoding="utf-8", errors="replace")
    c5 = ("不是「系统是否语义正确」" in rep_txt or "语义正确" in rep_txt) and "M6" in rep_txt

    if missing:
        verdict = "V4_missing_points"
    elif toy_bad or real_bad:
        verdict = "V3_slope_refuted"
    elif c1 and c2 and c3 and c4 and c5:
        verdict = "V1_all_confirmed"
    else:
        verdict = "V2_partial"

    res = {
        "docs": "1403", "date": "2026-11-15",
        "method": "OLS on raw curve means; truth is the observed means, not the reported slope",
        "tolerance": TOL,
        "C1_toy": {"rows": toy_rows, "mismatches": toy_bad,
                   "compression_f1": ratio_f1, "compression_f2": ratio_f2,
                   "claimed": [29.62, 24.66], "match": c1},
        "C2_real_combos": {"total": n_combos, "decoupled": n_dec, "match": c2},
        "C3_all_M_slopes_zero": c3,
        "C4_p0_reconciliation_ok": c4,
        "C5_report_states_semantic_limit": c5,
        "real_rows": real_rows, "real_mismatches": real_bad,
        "missing_points": missing,
        "verdict": verdict,
        "caveats": [
            "real track replays already-consumed H4 rows; NOT a new-life experiment, "
            "no survival extrapolation",
            "toy track is a toy world, not the repository world",
            "decoupling covers 'driver skips the check', NOT semantic correctness "
            "(RED M6 shows all-green invariants with probe 0/6)",
            "verifying the report does NOT promote the v3 manuscript material to adopted",
        ],
    }
    if OUT.exists():
        print("refuse to overwrite existing product:", OUT)
        return 1
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("verdict", verdict)
    print("C1 toy mismatches", toy_bad, "| compression f1", ratio_f1, "f2", ratio_f2)
    print("C2 combos", n_combos, "decoupled", n_dec, "| C3 all M zero", c3,
          "| C4 recon", c4, "| C5 limit stated", c5)
    print("real mismatches", real_bad, "| missing", missing)
    return 0


if __name__ == "__main__":
    sys.exit(main())