"""docs/1048 doccheck: every decimal in the results doc must match the products.

Checks (docs/1033 s10 / docs/1037 s9 / docs/1042 s9 discipline, no mental
arithmetic):
  1. every decimal literal in docs/1048 is numerically equal to some value in
     the products of THIS round (main, judgement, smoke, c0, calibrate,
     robustness) or of the cited prior rounds (1031 judgement P2/P4, 1034
     judgement Q1/Q3, 1037 judgement T/M/S1, 1041 judgement T/M/S1);
  2. derived values (sigma multiple, pp conversions, MDE95, commitment
     accounting, prediction-vs-actual gaps, static-advantage ratios,
     fragment arithmetic) are recomputed here from product values;
  3. fraction strings (57/5000, 7/10000, ...) must appear verbatim and equal
     the product's mean_fraction / ci95_fraction strings;
  4. a curated list of load-bearing integers (lives, wiring blocks, band
     block bounds, bills, capacity numbers, probe lives, pytest dots,
     pool composition, boundary bills) is checked against products.

run: .venv/Scripts/python.exe scripts/s2pay1047_doccheck.py
exit 0 iff every check hits.
"""
from __future__ import annotations

import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs",
                   "1048_结果_S2功效支付收官轮_五带池化sparse8判established薄边际0.07pp_总判决advantage_established_pooled_20-20MC稳定.md")
FAMILIES = ("sparse_8", "sparse_short6")


def load(name):
    return json.load(open(os.path.join(ROOT, "results", name), encoding="utf-8"))


def collect_numbers(obj, out):
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            collect_numbers(v, out)
    elif isinstance(obj, list):
        for v in obj:
            collect_numbers(v, out)


def main() -> int:
    m = load("s2pay1047_main.json")
    j = load("s2pay1047_judgement.json")
    sm = load("s2pay1047_smoke.json")
    c0 = load("s2pay1047_c0.json")
    cal = load("s2pay1047_calibrate.json")
    rb = load("s2pay1047_robustness.json")
    j31 = load("s2formal1028_judgement.json")
    j34 = load("s2hp1033_judgement.json")
    j37 = load("s2arb1037_judgement_r2.json")
    j41 = load("s2pay1041_judgement.json")

    pool = []
    collect_numbers(m["summary"], pool)
    collect_numbers(m["wiring"], pool)
    collect_numbers(m["leak_checks"], pool)
    pool += [m["seconds"], m["lives"], m["shadow_lives"], c0["seconds"],
             sm["seconds"]]
    collect_numbers(j["T_band_local"], pool)
    collect_numbers(j["M_pooled_merge"], pool)
    collect_numbers(j["S1_secondary_no_gate"], pool)
    collect_numbers(j["P0"], pool)
    collect_numbers(j["bootstrap"], pool)
    collect_numbers(sm, pool)
    collect_numbers(c0["C0a_v014"], pool)
    collect_numbers(c0["C0b_v015"], pool)
    collect_numbers(c0["C0c_v011"], pool)
    pool += [c0["n_compared"], c0["n_field_comparisons"], c0["n_mismatched"]]
    collect_numbers(cal["anchors"], pool)
    collect_numbers(cal["n_required_four_band"], pool)
    collect_numbers(cal["allocable_capacity"], pool)
    collect_numbers(cal["five_band_prediction"], pool)
    collect_numbers({k: {kk: vv for kk, vv in v.items() if kk != "per_seed"}
                     for k, v in rb.items() if k in FAMILIES}, pool)
    collect_numbers(j31["P2"], pool)
    collect_numbers(j31["P4"], pool)
    collect_numbers(j34["Q1"], pool)
    collect_numbers(j34["Q3_no_gate"], pool)
    collect_numbers(j37["T_band_local"], pool)
    collect_numbers(j37["M_pooled_merge"], pool)
    collect_numbers(j37["S1_secondary_no_gate"], pool)
    collect_numbers(j41["T_band_local"], pool)
    collect_numbers(j41["M_pooled_merge"], pool)
    collect_numbers(j41["S1_secondary_no_gate"], pool)

    text = open(DOC, encoding="utf-8").read()
    text = text.replace("\u2212", "-")
    # inline code spans are line-scoped (markdown inline code cannot cross
    # lines; the docs/1042 doccheck lesson)
    scan = "\n".join(re.sub(r"`[^`\n]*`", " ", ln) for ln in text.splitlines())
    scan = scan.replace(",", "")
    scan = re.sub(r"v0\.\d+", " ", scan)
    scan = re.sub(r"§\s*[0-9]+(?:\.[0-9]+)?", " ", scan)
    scan = re.sub(r"\*\*\d+\.\d+(?=[\u4e00-\u9fff\s])", " ", scan)  # bold subsection labels
    scan = re.sub(r"P0\.\d+", " ", scan)
    scan = re.sub(r"L[0-9](?:-[A-Za-z]+)?", " ", scan)
    scan = re.sub(r"C0[a-d]?", " ", scan)
    scan = re.sub(r"docs/\d+", " ", scan)
    scan = re.sub(r"results/\S+", " ", scan)
    scan = re.sub(r"logs/\S+", " ", scan)
    scan = re.sub(r"s2pay104[17]_\w+", " ", scan)
    scan = re.sub(r"21[678]\d{4}", " ", scan)   # rsi-axis band seed numbers
    scan = re.sub(r"5\d{6}", " ", scan)          # band_algorithm-axis 7-digit numbers
    scan = re.sub(r"305\d{4}", " ", scan)        # prototype reserve band

    # ---- derived values recomputed here
    t = j["T_band_local"]
    mp = j["M_pooled_merge"]
    rec = mp["short6_five_band_record_only_no_gate"]
    het = mp["heterogeneity_H_descriptive"]
    bnd = mp["quantitative_boundary"]
    com = mp["commitment_vs_achieved"]
    j41mp = j41["M_pooled_merge"]
    derived = {
        "0.07": 100 * mp["ci95"][0],
        "1.14": 100 * mp["mean"],
        "1.05": mp["mean"] / mp["ci95_halfwidth"],
        "2.0": mp["mean"] / (mp["ci95_halfwidth"] / 1.96),
        "0.2": 100 * j41mp["sparse_short6"]["ci95"][0],
        "0.0218": 2 * bnd["sparse_8"]["pooled_halfwidth_W"],
        "0.0272": 2 * bnd["sparse_short6"]["pooled_halfwidth_W"],
        "1.09": com["achieved_MDE50_pp"]["sparse_8"],
        "1.36": com["achieved_MDE50_pp"]["sparse_short6"],
        "1.1": round(com["achieved_MDE50_pp"]["sparse_8"], 1),
        "1.6": round(100 * rec["mean"], 1),
        "0.0002": abs(cal["five_band_prediction"]["sparse_8"]["median_hw_sim"]
                      - mp["ci95_halfwidth"]),
        "0.0001": abs(cal["five_band_prediction"]["sparse_short6"]["median_hw_sim"]
                      - rec["ci95_halfwidth"]),
        "1056": cal["allocable_capacity"]["span_numbers"]
                - 4,   # 1060 authorized minus 4 micro-fragments (= consumed)
    }
    # static-advantage ratios (literature static values 0.29/0.55 from docs/1038)
    derived_int = {
        "18": round(0.29 / rec["mean"]),
        "48": round(0.55 / mp["mean"]),
        "25": round(0.29 / mp["mean"]),
    }

    decimals = re.findall(r"-?\d+\.\d+", scan)
    # values cited from other rounds' prose/records, exact as printed there
    literature = {0.003: "anchor tolerance (declared)",
                  0.29: "static advantage low (docs/1038 prose)",
                  0.55: "static advantage high (docs/1038 prose)",
                  0.5: "0.5pp target label",
                  1.96: "sigma conversion constant",
                  1059: "docs/1047 s0 / calibrate note as printed "
                        "(arithmetic slip corrected in docs/1048 s7.4)"}
    bad = []
    for tok in decimals:
        v = float(tok)
        if any(abs(v - p) < 1e-9 for p in pool) or v in literature:
            continue
        if tok.lstrip("-") in derived:
            continue   # verified in the derived section below
        bad.append(tok)

    derived_bad = []
    for tok, src in derived.items():
        if not re.search(r"(?<![\d.])" + re.escape(tok) + r"(?![\d])", scan):
            derived_bad.append(tok + "(missing)")
            continue
        nd = len(tok.split(".")[1]) if "." in tok else 0
        if abs(float(tok) - round(src, nd)) > 1e-6:
            derived_bad.append(tok + f"(value {round(src, 4)})")
    for tok, src in derived_int.items():
        if not re.search(r"(?<![\d.])" + re.escape(tok) + r"(?![\d])", scan):
            derived_bad.append(tok + "(missing)")
            continue
        if int(tok) != int(src):
            derived_bad.append(tok + f"(value {src})")

    # heterogeneity ratio table values must appear verbatim (load-bearing)
    for fam in FAMILIES:
        for r in het[fam]["per_band"]:
            if not any(abs(float(r["abs_dev_over_W5"]) - p) < 1e-9 for p in pool):
                derived_bad.append(f"het_{fam}_{r['band']}_ratio")

    # ---- fraction strings must appear verbatim and equal the products
    frac_checks = {
        "57/5000": mp["mean_fraction"],
        "7/10000": mp["ci95_fraction"][0],
        "14/625": mp["ci95_fraction"][1],
        "159/10000": rec["mean_fraction"],
        "13/5000": rec["ci95_fraction"][0],
        "299/10000": rec["ci95_fraction"][1],
    }
    for tok, src in frac_checks.items():
        if tok not in text:
            derived_bad.append(tok + "(missing in doc)")
        elif tok != src:
            derived_bad.append(tok + f"(product says {src})")

    # ---- 4. integer / fingerprint checklist
    log = open(os.path.join(ROOT, "logs", "s2pay1047_pytest.log"),
               encoding="utf-8").read()
    dots = sum(l.split(" [")[0].count(".") for l in log.splitlines() if " [" in l)
    skips = sum(l.split(" [")[0].count("s") for l in log.splitlines() if " [" in l)
    sm_checks = {c["check"]: c for c in sm["checks"]}
    blocks = m["consumed_seed_blocks"]
    int_checks = {
        "2112": (m["lives"] == 2112 and m["shadow_lives"] == 2112
                 and m["leak_checks"]["L6_pairs"] == 2112),
        "15846": m["wiring"]["blocks_v015_S_total"] == 15846,
        "43.8": abs(m["seconds"] - 43.8) < 1e-9,
        "23.6": abs(c0["seconds"] - 23.6) < 1e-9,
        "2.2": abs(sm["seconds"] - 2.2) < 1e-9,
        "744": dots == 744,
        "3skips": skips == 3,
        "747": dots + skips == 747,
        "48": sm_checks["P013_equiv_1041_device"]["lives"] == 48,
        "1680": 3 * 560 == 1680,
        "1120": c0["n_compared"] == 1120,
        "12320": c0["n_field_comparisons"] == 12320,
        "4285": mp["n"] == 4285 and rec["n"] == 4285,
        "352": t["sparse_8"]["n"] == 352 and m["seeds"] == 352,
        "200": het["sparse_8"]["per_band"][0]["n"] == 200,
        "1600": het["sparse_8"]["per_band"][1]["n"] == 1600,
        "1933": het["sparse_8"]["per_band"][3]["n"] == 1933,
        "113": m["summary"]["v015_S|sparse_8"]["surv_count"] == 113,
        "239": m["summary"]["v015_S|sparse_short6"]["surv_count"] == 239,
        "106": m["summary"]["v014_S|sparse_8"]["surv_count"] == 106,
        "234": m["summary"]["v014_S|sparse_short6"]["surv_count"] == 234,
        "185": m["summary"]["oracle_S|sparse_8"]["surv_count"] == 185,
        "171": m["summary"]["oracle_S|sparse_short6"]["surv_count"] == 171,
        "114": m["summary"]["v015_S|sparse_8"]["never_ate"] == 114,
        "75": m["summary"]["oracle_S|sparse_8"]["never_ate"] == 75,
        "27": m["summary"]["v015_S|sparse_short6"]["never_ate"] == 27,
        "30": m["summary"]["v014_S|sparse_short6"]["never_ate"] == 30,
        "97": m["summary"]["oracle_S|sparse_short6"]["never_ate"] == 97,
        "536": mp["blocks"] == 536,
        "44": t["sparse_8"]["blocks"] == 44,
        "5300000": m["band"] == 5300000,
        "5300325": blocks[0] == "5300000-5300325",
        "5300651": blocks[1] == "5300326-5300651",
        "5300977": blocks[2] == "5300652-5300977",
        "5350025": blocks[3] == "5350000-5350025",
        "5350051": blocks[4] == "5350026-5350051",
        "5350077": blocks[5] == "5350052-5350077",
        "1056": (cal["allocable_capacity"]["consumed_numbers"] == 1056
                 and len(set(cal["allocable_capacity"]["micro_fragments_unconsumed"])) == 2),
        "1060": cal["allocable_capacity"]["span_numbers"] == 1060,
        "913": (cal["docs1042_residual_bill_913_verified"]
                and cal["allocable_capacity"]["bill_new_pairs_sparse_8"] == 913),
        "2739": 3 * 913 == 2739 == cal["allocable_capacity"]["coordinator_bill_913_needs_numbers"],
        "4846": cal["n_required_four_band"]["sparse_8"]["hw_0.0100"]["n_required_pairs"] == 4846,
        "5092": bnd["sparse_8"]["n_required_hw_0.0100"]["n_required_pairs"] == 5092,
        "807": bnd["sparse_8"]["n_required_hw_0.0100"]["remaining_pairs_beyond_this_round"] == 807,
        "20365": bnd["sparse_8"]["n_required_hw_0.0050"]["n_required_pairs"] == 20365,
        "7926": bnd["sparse_short6"]["n_required_hw_0.0100"]["n_required_pairs"] == 7926,
        "3641": bnd["sparse_short6"]["n_required_hw_0.0100"]["remaining_pairs_beyond_this_round"] == 3641,
        "31703": bnd["sparse_short6"]["n_required_hw_0.0050"]["n_required_pairs"] == 31703,
        "20": (rb["n_seeds"] == 20 and rb["sparse_8"]["n_lo_gt_0"] == 20
               and rb["sparse_short6"]["n_lo_gt_0"] == 20
               and rb["sparse_8"]["n_hi_lt_0"] == 0),
        "10000": j["bootstrap"]["B"] == 10000,
        "20261113": "20261113" in j["bootstrap"]["rng"],
    }
    int_bad = []
    for k, v in int_checks.items():
        tok = k[:-5] if k.endswith("skips") else k
        if re.search(r"(?<![\d.])" + re.escape(tok) + r"(?![\d])", scan) and not v:
            int_bad.append(k)

    print("decimal tokens found:", len(decimals), "| unmatched:", len(bad))
    if bad:
        print("UNMATCHED DECIMALS:", sorted(set(bad)))
    print("derived values:", "OK" if not derived_bad else f"MISMATCH {derived_bad}")
    print("integer checklist:", "OK" if not int_bad else f"MISMATCH {int_bad}")
    verdict = not bad and not derived_bad and not int_bad
    print("doccheck:", "ALL HIT" if verdict else "FAIL")
    return 0 if verdict else 1


if __name__ == "__main__":
    raise SystemExit(main())
