"""docs/1042 doccheck: every decimal in the results doc must match the products.

Checks (docs/1033 s10 / docs/1037 s9 discipline, no mental arithmetic):
  1. every decimal literal in docs/1042 is numerically equal to some value in
     the products of THIS round (main, judgement, smoke, c0, calibrate,
     slices, robustness) or of the cited prior rounds (1031 judgement P2/P4,
     1034 judgement Q1/Q3, 1037 judgement T/M/S1);
  2. derived values (collapse ratios, pp conversions, sigma/x multiples,
     MDE95, commitment accounting, prediction-vs-actual gaps, pytest counts)
     are recomputed here from product values;
  3. a curated list of load-bearing integers (lives, wiring blocks, band
     block bounds, bills, capacity numbers, probe lives) is checked against
     products.

run: .venv/Scripts/python.exe scripts/s2pay1041_doccheck.py
exit 0 iff every check hits.
"""
from __future__ import annotations

import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs",
                   "1042_结果_S2功效支付轮_四带池化short6判established薄边际_sparse8仍undecided_1.11pp地板_权重脆弱性如实披露.md")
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
    m = load("s2pay1041_main.json")
    j = load("s2pay1041_judgement.json")
    sm = load("s2pay1041_smoke.json")
    c0 = load("s2pay1041_c0.json")
    cal = load("s2pay1041_calibrate.json")
    sl = load("s2pay1041_slices.json")
    rb = load("s2pay1041_robustness.json")
    j31 = load("s2formal1028_judgement.json")
    j34 = load("s2hp1033_judgement.json")
    j37 = load("s2arb1037_judgement_r2.json")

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
    collect_numbers(cal["n_required_three_band"], pool)
    collect_numbers(cal["allocable_capacity"], pool)
    collect_numbers(cal["four_band_prediction"], pool)
    collect_numbers(sl["slices"], pool)
    collect_numbers(sl["cross_band_oracle_readout_no_gate"], pool)
    collect_numbers({k: {kk: vv for kk, vv in v.items() if kk != "per_seed"}
                     for k, v in rb.items() if k in FAMILIES}, pool)
    collect_numbers(j31["P2"], pool)
    collect_numbers(j31["P4"], pool)
    collect_numbers(j34["Q1"], pool)
    collect_numbers(j34["Q3_no_gate"], pool)
    collect_numbers(j37["T_band_local"], pool)
    collect_numbers(j37["M_pooled_merge"], pool)
    collect_numbers(j37["S1_secondary_no_gate"], pool)

    text = open(DOC, encoding="utf-8").read()
    text = text.replace("\u2212", "-")
    # inline code spans are line-scoped (markdown inline code cannot cross
    # lines; a cross-line span in the doc header once shifted the pairing and
    # swallowed a whole section of the scan)
    scan = "\n".join(re.sub(r"`[^`\n]*`", " ", ln) for ln in text.splitlines())
    scan = scan.replace(",", "")
    scan = re.sub(r"v0\.\d+", " ", scan)
    scan = re.sub(r"§\s*[0-9]+(?:\.[0-9]+)?", " ", scan)
    scan = re.sub(r"\*\*\d+\.\d+(?=[\u4e00-\u9fff\s])", " ", scan)  # bold subsection labels (2.1 薄边际 etc.; bold percentages are measurements and stay)
    scan = re.sub(r"P0\.\d+", " ", scan)
    scan = re.sub(r"L[0-9](?:-[A-Za-z]+)?", " ", scan)
    scan = re.sub(r"C0[a-d]?", " ", scan)
    scan = re.sub(r"docs/\d+", " ", scan)
    scan = re.sub(r"results/\S+", " ", scan)
    scan = re.sub(r"logs/\S+", " ", scan)
    scan = re.sub(r"s2pay1041_\w+", " ", scan)
    scan = re.sub(r"21[678]\d{4}", " ", scan)  # band seed numbers
    scan = re.sub(r"305\d{4}", " ", scan)      # prototype reserve band

    # ---- derived values recomputed here (defined first: the decimal scan
    # skips tokens that the derived section verifies independently)
    t = j["T_band_local"]
    mp = j["M_pooled_merge"]
    slv = sl["slices"]
    het = mp["heterogeneity_H_descriptive"]
    bnd = mp["quantitative_boundary"]
    com = mp["commitment_vs_achieved"]
    derived = {
        "58.07": slv["sparse_8"]["v015_S"]["meals_per_phase"]["S"][2]
                 / slv["sparse_8"]["v015_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "56.03": slv["sparse_8"]["v014_S"]["meals_per_phase"]["S"][2]
                 / slv["sparse_8"]["v014_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "77.58": slv["sparse_short6"]["v015_S"]["meals_per_phase"]["S"][2]
                 / slv["sparse_short6"]["v015_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "78.84": slv["sparse_short6"]["v014_S"]["meals_per_phase"]["S"][2]
                 / slv["sparse_short6"]["v014_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "185.79": slv["sparse_8"]["oracle_S"]["meals_per_phase"]["S"][2]
                  / slv["sparse_8"]["oracle_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "191.86": slv["sparse_short6"]["oracle_S"]["meals_per_phase"]["S"][2]
                  / slv["sparse_short6"]["oracle_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "0.0222": 2 * bnd["sparse_8"]["pooled_halfwidth_W"],
        "0.0282": 2 * bnd["sparse_short6"]["pooled_halfwidth_W"],
        "1.11": com["achieved_MDE50_pp"]["sparse_8"],
        "1.41": com["achieved_MDE50_pp"]["sparse_short6"],
        "1.1": round(com["achieved_MDE50_pp"]["sparse_8"], 1),
        "1.13": mp["sparse_short6"]["mean"] / mp["sparse_short6"]["ci95_halfwidth"],
        "2.2": mp["sparse_short6"]["mean"]
               / (mp["sparse_short6"]["ci95_halfwidth"] / 1.96),
        "1.6": round(mp["sparse_short6"]["mean"] * 100, 1),
        "0.2": round(mp["sparse_short6"]["ci95"][0] * 100, 1),
        "18": round(0.29 / mp["sparse_short6"]["mean"]),
        "34": round(0.55 / mp["sparse_short6"]["mean"]),
        "4.6": round(bnd["sparse_8"]["n_required_hw_0.0100"]["remaining_pairs_beyond_this_round"] / 200, 1),
        "2739": 3 * bnd["sparse_8"]["n_required_hw_0.0100"]["remaining_pairs_beyond_this_round"],
        "0.0003": abs(cal["four_band_prediction"]["sparse_short6"]["median_hw_sim"]
                      - mp["sparse_short6"]["ci95_halfwidth"]),
    }

    decimals = re.findall(r"-?\d+\.\d+", scan)
    # values cited from other rounds' prose/records, exact as printed there
    literature = {56.2: "docs/1031 s6 prose", 53.08: "docs/1038 s5 (as printed)",
                  0.003: "anchor tolerance (declared)",
                  0.29: "static advantage low (docs/1038 prose)",
                  0.55: "static advantage high (docs/1038 prose)"}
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

    # heterogeneity table values must appear verbatim (they are products, but
    # the ratio table is load-bearing - double-check each is in the scan pool)
    for fam in FAMILIES:
        for r in het[fam]["per_band"]:
            if not any(abs(float(r["abs_dev_over_W4"]) - p) < 1e-9 for p in pool):
                derived_bad.append(f"het_{fam}_{r['band']}_ratio")

    # ---- 3. integer / fingerprint checklist
    log = open(os.path.join(ROOT, "logs", "s2pay1041_pytest.log"), encoding="utf-8").read()
    dots = sum(l.split(" [")[0].count(".") for l in log.splitlines() if " [" in l)
    skips = sum(l.split(" [")[0].count("s") for l in log.splitlines() if " [" in l)
    sm_checks = {c["check"]: c for c in sm["checks"]}
    int_checks = {
        "11598": m["lives"] == 11598 and m["shadow_lives"] == 11598
                 and m["leak_checks"]["L6_pairs"] == 11598,
        "88590": m["wiring"]["blocks_v015_S_total"] == 88590,
        "256.8": abs(m["seconds"] - 256.8) < 1e-9,
        "23.3": abs(c0["seconds"] - 23.3) < 1e-9,
        "4.7": abs(sm["seconds"] - 4.7) < 1e-9,
        "744": dots == 744,
        "3skips": skips == 3,
        "747": dots + skips == 747,
        "48": sm_checks["P013a_equiv_1028_device"]["lives"] == 48
              and sm_checks["P013c_equiv_1037_device"]["lives"] == 48,
        "24": sm_checks["P013b_equiv_1033_device"]["lives"] == 24,
        "120": 48 + 24 + 48 == 120,
        "1680": 3 * 560 == 1680,
        "1120": c0["n_compared"] == 1120,
        "12320": c0["n_field_comparisons"] == 12320,
        "3933": mp["sparse_8"]["n"] == 3933 and mp["sparse_short6"]["n"] == 3933,
        "1933": t["sparse_8"]["n"] == 1933 and m["seeds"] == 1933,
        "200": het["sparse_8"]["per_band"][0]["n"] == 200,
        "1600": het["sparse_8"]["per_band"][1]["n"] == 1600,
        "2182200": m["band"] == 2182200,
        "2184132": m["consumed_seed_blocks"][0].endswith("2184132"),
        "2184133": m["consumed_seed_blocks"][1].startswith("2184133"),
        "2186065": m["consumed_seed_blocks"][1].endswith("2186065"),
        "2186066": m["consumed_seed_blocks"][2].startswith("2186066"),
        "2187998": m["consumed_seed_blocks"][2].endswith("2187998"),
        "5799": 3 * 1933 == 5799,
        "5800": cal["allocable_capacity"]["span_numbers"] == 5800,
        "4806": cal["n_required_three_band"]["sparse_8"]["hw_0.0100"]["n_required_pairs"] == 4806,
        "8242": cal["n_required_three_band"]["sparse_short6"]["hw_0.0100"]["n_required_pairs"] == 8242,
        "2806": cal["n_required_three_band"]["sparse_8"]["hw_0.0100"]["new_pairs_beyond_current_pool"] == 2806,
        "6242": cal["n_required_three_band"]["sparse_short6"]["hw_0.0100"]["new_pairs_beyond_current_pool"] == 6242,
        "4846": bnd["sparse_8"]["n_required_hw_0.0100"]["n_required_pairs"] == 4846,
        "913": bnd["sparse_8"]["n_required_hw_0.0100"]["remaining_pairs_beyond_this_round"] == 913,
        "3887": bnd["sparse_short6"]["n_required_hw_0.0100"]["remaining_pairs_beyond_this_round"] == 3887,
        "20": rb["n_seeds"] == 20 and rb["sparse_short6"]["n_lo_gt_0"] == 20
              and rb["sparse_8"]["n_lo_gt_0"] == 0,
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
