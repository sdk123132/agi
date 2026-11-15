"""docs/1050 doccheck: every decimal in the results doc must be matched
against results/capdecl1049_decomp.json + results/capdecl1049_judgement.json
(+ the three band judgement products for cross-band citations), and the
frozen-word / gate / exact-ratio / integer claims must match too.

New script (docs/1049 s11); no existing script or product is modified.
usage: .venv/Scripts/python.exe scripts/capdecl1049_doccheck.py
"""
from __future__ import annotations

import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs", "1050_结果_捕获率递减归因_sparse8_decomposition_underpowered_四因子全不可分离_分母反而抵消36%.md")
DECOMP = os.path.join(ROOT, "results", "capdecl1049_decomp.json")
JUDGE = os.path.join(ROOT, "results", "capdecl1049_judgement.json")
J39 = os.path.join(ROOT, "results", "multitrig1039_judgement.json")
J43 = os.path.join(ROOT, "results", "blind1043_judgement.json")
J45 = os.path.join(ROOT, "results", "arb1045_judgement.json")

FACTORS = ["rate_exposed", "fired_benefit", "exposure_share", "denominator_dq2"]
VERSION_TOKENS = ["v0.16", "v0.15", "v0.14", "v0.11", "v0.5"]


def collect_floats(obj, out):
    if isinstance(obj, dict):
        for v in obj.values():
            collect_floats(v, out)
    elif isinstance(obj, list):
        for v in obj:
            collect_floats(v, out)
    elif isinstance(obj, bool):
        pass
    elif isinstance(obj, int):
        pass
    elif isinstance(obj, float):
        out.add(round(obj, 6))
        out.add(round(obj, 4))
    elif isinstance(obj, str):
        m = re.fullmatch(r"-?\d+\.\d+(e-?\d+)?", obj)
        if m:
            out.add(round(float(obj), 6))
            out.add(round(float(obj), 4))


def main() -> int:
    dec = json.load(open(DECOMP, encoding="utf-8"))
    jud = json.load(open(JUDGE, encoding="utf-8"))
    j39 = json.load(open(J39, encoding="utf-8"))
    j43 = json.load(open(J43, encoding="utf-8"))
    j45 = json.load(open(J45, encoding="utf-8"))

    expected = set()
    for prod in (dec, jud, j39, j43, j45):
        collect_floats(prod, expected)
    # computed values cited in the doc but stored only as derived forms
    ft = jud["factor_tables"]
    # CI overlap of D_trig judge CIs (band1 vs band3, sparse_8) - descriptive
    ci1 = j39["StageB"]["sparse_8"]["ci95"]
    ci3 = j45["StageB_third_band"]["sparse_8"]["ci95"]
    expected.add(round(max(ci1[0], ci3[0]), 6))
    expected.add(round(min(ci1[1], ci3[1]), 6))
    # share-variant residuals cited in e-notation: mantissa/exp checked apart
    resid_s8 = jud["shares"]["sparse_8"]["primary_band1_to_band3"]["s_resid"]
    resid_s6 = jud["shares"]["sparse_short6"]["primary_band1_to_band3"]["s_resid"]

    text = open(DOC, encoding="utf-8").read()
    norm = text.replace("\u2212", "-").replace("\u2013", "-")
    for vt in VERSION_TOKENS:
        norm = norm.replace(vt, "")

    # --- e-notation tokens (s_resid citations) ---
    bad_en = []
    for mant, exp in re.findall(r"(\d+\.\d+)e(-?\d+)", norm):
        ok = False
        for r in (resid_s8, resid_s6):
            if exp == "-16" and abs(abs(r) * 10 ** 16 - float(mant)) < 0.005:
                ok = True
        if not ok:
            bad_en.append(mant + "e" + exp)
    norm = re.sub(r"\d+\.\d+e-?\d+", "", norm)
    # prose magnitudes that are not product values (declared allowlist)
    norm = norm.replace("1e-4", "").replace("1e-9", "")

    # --- plain decimal coverage ---
    tokens = re.findall(r"-?\d+\.\d+", norm)
    unmatched = []
    for t in tokens:
        v = float(t)
        if not any(abs(v - e) < 1e-9 for e in expected):
            unmatched.append(t)

    # --- explicit claims ---
    claims = []
    claims.append(("verdict word", jud["verdict"]["word"]
                   == "decomposition_underpowered"))
    claims.append(("G0 pass", jud["gates"]["G0_crosscheck"]["pass"] is True))
    claims.append(("G0 checks = 42",
                   sum(len(v["checks"]) for v in
                       jud["gates"]["G0_crosscheck"]["per_band_family"]
                       .values()) == 42))
    claims.append(("G1 pass", jud["gates"]["G1_identity"]["pass"] is True))
    for b, fam, nn in ((1, "sparse_8", 189), (2, "sparse_8", 174),
                       (3, "sparse_8", 183), (1, "sparse_short6", 88),
                       (2, "sparse_short6", 100), (3, "sparse_short6", 89)):
        e = jud["gates"]["G1_identity"]["per_band_family"]["band%d|%s" % (b, fam)]
        claims.append(("G1 viol band%d %s 0/%d" % (b, fam, nn),
                       e["violations"] == 0 and e["n_nonfired"] == nn
                       and e["identity_Dtrig_equals_rate_all_times_benefit"]))
    claims.append(("exact cap ratio 170/117",
                   jud["shares"]["sparse_8"]["primary_band1_to_band3"]
                   ["ratios_exact"]["cap_ratio"] == "170/117"))
    rex = jud["shares"]["sparse_8"]["primary_band1_to_band3"]["ratios_exact"]
    claims.append(("exact rate ratio 47897/45123",
                   rex["rate_exposed"] == "47897/45123"))
    claims.append(("exact benefit ratio 2873/1899",
                   rex["fired_benefit"] == "2873/1899"))
    claims.append(("exact exposure ratio 5874/5675",
                   rex["exposure_share"] == "5874/5675"))
    claims.append(("exact denom ratio 125/143",
                   rex["denominator_dq2"] == "125/143"))
    claims.append(("Q4 ceil D_trig = 7",
                   dec["q4_extrapolation"]["D_trig_fit"]["zero_at_band_ceil"] == 7))
    claims.append(("Q4 ceil capture = 8",
                   dec["q4_extrapolation"]["capture_fit"]["zero_at_band_ceil"] == 8))
    claims.append(("factor tables family key",
                   all(set(ft[b].keys()) == {"sparse_8", "sparse_short6"}
                       for b in ("1", "2", "3"))))

    failed = [name for name, ok in claims if not ok]
    print("doccheck: %d decimals scanned, unmatched: %s"
          % (len(tokens), unmatched if unmatched else "none"))
    print("e-notation tokens unmatched: %s"
          % (bad_en if bad_en else "none"))
    print("explicit claims: %d checked, failed: %s"
          % (len(claims), failed if failed else "none"))
    if unmatched or bad_en or failed:
        print("DOCFAIL")
        return 1
    print("DOCOK - all decimals matched products, all claims verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
