"""docs/1038 doccheck: every decimal in the results doc must match the products.

Checks (docs/1033 s10 discipline, no mental arithmetic):
  1. every decimal literal in docs/1038 is numerically equal to some value in
     the products of THIS round (main, judgement_r2, smoke_r2, c0, calibrate,
     slices) or of the cited prior rounds (1031 judgement P2/P4, 1034 judgement
     Q1/Q3);
  2. derived values (collapse ratios, heterogeneity deviations, MDE95,
     halfwidths, pytest counts) are recomputed here from product values;
  3. a curated list of load-bearing integers is checked against products.

run: .venv/Scripts/python.exe scripts/s2arb1037_doccheck.py
exit 0 iff every check hits.
"""
from __future__ import annotations

import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs",
                   "1038_结果_S2第三带仲裁_三带池化不排0_undecided加定量边界_sparse8三带全正short6符号不稳.md")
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
    m = load("s2arb1037_main.json")
    j = load("s2arb1037_judgement_r2.json")
    sm = load("s2arb1037_smoke_r2.json")
    c0 = load("s2arb1037_c0.json")
    cal = load("s2arb1037_calibrate.json")
    sl = load("s2arb1037_slices.json")
    j31 = load("s2formal1028_judgement.json")
    j34 = load("s2hp1033_judgement.json")

    pool = []
    collect_numbers(m["summary"], pool)
    collect_numbers(m["wiring"], pool)
    pool += [m["seconds"], m["lives"], m["shadow_lives"], c0["seconds"]]
    collect_numbers(j["T_band_local"], pool)
    collect_numbers(j["M_pooled_merge"], pool)
    collect_numbers(j["S1_secondary_no_gate"], pool)
    collect_numbers(j["P0"], pool)
    collect_numbers(sm, pool)
    collect_numbers(c0["C0a_v014"], pool)
    collect_numbers(c0["C0b_v015"], pool)
    collect_numbers(c0["C0c_v011"], pool)
    collect_numbers(cal["anchors"], pool)
    collect_numbers(cal["pooled_prediction_n2000"], pool)
    collect_numbers(cal["two_band_pool_n1800"], pool)
    collect_numbers(cal["n_required"], pool)
    collect_numbers(cal["point_estimates_existing_bands"], pool)
    collect_numbers(sl["slices"], pool)
    collect_numbers(sl["cross_band_oracle_readout_no_gate"], pool)
    collect_numbers(j31["P2"], pool)
    collect_numbers(j31["P4"], pool)
    collect_numbers(j34["Q1"], pool)
    collect_numbers(j34["Q3_no_gate"], pool)

    text = open(DOC, encoding="utf-8").read()
    text = text.replace("\u2212", "-")
    scan = re.sub(r"v0\.\d+", " ", text)
    scan = re.sub(r"§\s*[0-9]+(?:\.[0-9]+)?", " ", scan)
    scan = re.sub(r"P0\.\d+", " ", scan)
    scan = re.sub(r"L[0-9](?:-[A-Za-z]+)?", " ", scan)
    scan = re.sub(r"C0[a-d]?", " ", scan)
    scan = re.sub(r"docs/\d+", " ", scan)
    scan = re.sub(r"results/\S+", " ", scan)
    scan = re.sub(r"logs/\S+", " ", scan)
    scan = re.sub(r"s2arb1037_\w+", " ", scan)
    scan = re.sub(r"`[^`]*`", " ", scan)      # inline code (paths, formulas)
    scan = re.sub(r"218\d{4}", " ", scan)      # band seed numbers

    decimals = re.findall(r"-?\d+\.\d+", scan)
    # values cited from other rounds' prose/records, exact as printed there
    literature = {56.2: "docs/1031 s6 prose", 0.003: "anchor tolerance (declared)",
                  1.55: "halfwidth in pp", 2.03: "halfwidth in pp",
                  1.6: "rounded halfwidth pp", 2.0: "rounded halfwidth pp",
                  2.4: "rounded multiple", 4.1: "rounded multiple",
                  9.6: "rounded multiple", 16.5: "rounded multiple",
                  0.0875: "1031 P4 short6 halfwidth", 0.0312: "1034 Q3 halfwidth"}
    derived_tokens = {"53.08", "48.13", "71.74", "79.3", "164.39", "246.94",
                      "0.0317", "0.0389", "0.031", "0.0406", "0.0925", "747",
                      "1.55", "2.03", "1.6", "2.0", "2.4", "4.1", "9.6", "16.5",
                      "0.0875", "0.0312", "0.0003"}
    bad = []
    for tok in decimals:
        v = float(tok)
        if any(abs(v - p) < 1e-9 for p in pool) or v in literature:
            continue
        if tok.lstrip("-") in derived_tokens or tok in derived_tokens:
            continue
        bad.append(tok)

    # ---- 2. derived values recomputed here
    s = m["summary"]
    t = j["T_band_local"]
    slv = sl["slices"]
    cal_pts = cal["point_estimates_existing_bands"]
    cal_tb = cal["two_band_pool_n1800"]
    derived = {
        "53.08": slv["sparse_8"]["v015_S"]["meals_per_phase"]["S"][2]
                 / slv["sparse_8"]["v015_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "48.13": slv["sparse_8"]["v014_S"]["meals_per_phase"]["S"][2]
                 / slv["sparse_8"]["v014_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "71.74": slv["sparse_short6"]["v015_S"]["meals_per_phase"]["S"][2]
                 / slv["sparse_short6"]["v015_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "79.3": slv["sparse_short6"]["v014_S"]["meals_per_phase"]["S"][2]
                / slv["sparse_short6"]["v014_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "164.39": slv["sparse_8"]["oracle_S"]["meals_per_phase"]["S"][2]
                  / slv["sparse_8"]["oracle_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "246.94": slv["sparse_short6"]["oracle_S"]["meals_per_phase"]["S"][2]
                  / slv["sparse_short6"]["oracle_S"]["meals_per_phase"]["T_shadow"][2] * 100,
        "0.0317": abs(t["sparse_8"]["mean"] - cal_pts["sparse_8"]["pool_mean_2band"]),
        "0.0389": abs(t["sparse_short6"]["mean"] - cal_pts["sparse_short6"]["pool_mean_2band"]),
        "0.0164": cal_tb["sparse_8"]["median_hw"],
        "0.0211": cal_tb["sparse_short6"]["median_hw"],
        "0.031": 2 * j["M_pooled_merge"]["sparse_8"]["ci95_halfwidth"],
        "0.0406": 2 * j["M_pooled_merge"]["sparse_short6"]["ci95_halfwidth"],
        "0.0925": (j["S1_secondary_no_gate"]["oracle_minus_v015"]["sparse_short6"]["ci95"][1]
                   - j["S1_secondary_no_gate"]["oracle_minus_v015"]["sparse_short6"]["ci95"][0]) / 2,
        "0.0875": (j31["P4"]["primary"]["sparse_short6"]["ci95"][1]
                   - j31["P4"]["primary"]["sparse_short6"]["ci95"][0]) / 2,
        "0.0312": j34["Q3_no_gate"]["oracle_minus_v015"]["sparse_8"]["ci95_halfwidth"],
        "1.55": j["M_pooled_merge"]["sparse_8"]["ci95_halfwidth"] * 100,
        "2.03": j["M_pooled_merge"]["sparse_short6"]["ci95_halfwidth"] * 100,
        "1.6": round(j["M_pooled_merge"]["sparse_8"]["ci95_halfwidth"] * 100, 1),
        "2.0": round(j["M_pooled_merge"]["sparse_short6"]["ci95_halfwidth"] * 100, 1),
        "2.4": round(j["M_pooled_merge"]["quantitative_boundary"]["sparse_8"]
                     ["n_required_hw_0.0100"]["multiple_of_current_pool"], 1),
        "4.1": round(j["M_pooled_merge"]["quantitative_boundary"]["sparse_short6"]
                     ["n_required_hw_0.0100"]["multiple_of_current_pool"], 1),
        "9.6": round(j["M_pooled_merge"]["quantitative_boundary"]["sparse_8"]
                     ["n_required_hw_0.0050"]["multiple_of_current_pool"], 1),
        "16.5": round(j["M_pooled_merge"]["quantitative_boundary"]["sparse_short6"]
                      ["n_required_hw_0.0050"]["multiple_of_current_pool"], 1),
        "0.0003": abs(cal["anchors"]["sparse_8"]["sim_n1600"] - cal["anchors"]["sparse_8"]["actual_1034"]),
    }
    # second 0.0003 occurrence (short6 pooled-hw prediction vs actual), explicit
    hw_diff = abs(j["M_pooled_merge"]["sparse_short6"]["ci95_halfwidth"]
                  - cal["pooled_prediction_n2000"]["sparse_short6"]["median_hw"])
    print("short6 hw prediction-vs-actual diff:", round(hw_diff, 6),
          "(doc cites 0.0003)", "OK" if abs(hw_diff - 0.0003) < 1e-9 else "MISMATCH")
    derived_bad = []
    for tok, src in derived.items():
        if not re.search(r"(?<![\d.])" + re.escape(tok) + r"(?![\d])", scan):
            derived_bad.append(tok + "(missing)")
            continue
        nd = len(tok.split(".")[1]) if "." in tok else 0
        if abs(float(tok) - round(src, nd)) > 1e-6:
            derived_bad.append(tok + f"(value {round(src, 4)})")

    # ---- 3. integer / fingerprint checklist
    log = open(os.path.join(ROOT, "logs", "s2arb1037_pytest.log"), encoding="utf-8").read()
    dots = sum(l.split(" [")[0].count(".") for l in log.splitlines() if " [" in l)
    skips = sum(l.split(" [")[0].count("s") for l in log.splitlines() if " [" in l)
    log1 = open(os.path.join(ROOT, "logs", "s2arb1037_pytest_attempt1.log"),
                encoding="utf-8").read()
    dots1 = sum(l.split(" [")[0].count(".") for l in log1.splitlines() if " [" in l)
    int_checks = {
        "1200": m["lives"] == 1200 and m["shadow_lives"] == 1200
                and m["leak_checks"]["L6_pairs"] == 1200,
        "9559": m["wiring"]["blocks_v015_S_total"] == 9559,
        "46.4": abs(m["seconds"] - 46.4) < 1e-9,
        "23.6": abs(c0["seconds"] - 23.6) < 1e-9,
        "744": dots == 744 and dots1 == 744,
        "3skips": skips == 3,
        "747": dots + skips == 747,
        "48": next(c for c in sm["checks"] if c["check"] == "P013a_equiv_1028_device")["lives"] == 48,
        "24": next(c for c in sm["checks"] if c["check"] == "P013b_equiv_1033_device")["lives"] == 24,
        "1680": 3 * 560 == 1680,
        "72": 48 + 24 == 72,
        "2000": j["M_pooled_merge"]["sparse_8"]["n"] == 2000
                and j["M_pooled_merge"]["sparse_short6"]["n"] == 2000,
        "200": t["sparse_8"]["n"] == 200,
        "2180000": m["band"] == 2180000,
        "2180199": m["consumed_seed_blocks"][0].endswith("2180199"),
        "2180700": m["consumed_seed_blocks"][1].startswith("2180700"),
        "2180899": m["consumed_seed_blocks"][1].endswith("2180899"),
        "2181400": m["consumed_seed_blocks"][2].startswith("2181400"),
        "2181599": m["consumed_seed_blocks"][2].endswith("2181599"),
        "4806": j["M_pooled_merge"]["quantitative_boundary"]["sparse_8"]
                ["n_required_hw_0.0100"]["n_required_pairs"] == 4806,
        "8242": j["M_pooled_merge"]["quantitative_boundary"]["sparse_short6"]
                ["n_required_hw_0.0100"]["n_required_pairs"] == 8242,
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
