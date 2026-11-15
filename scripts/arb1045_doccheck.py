"""docs/1046 doccheck: every decimal in the results doc must match the products.

Checks (docs/1035 s11 / docs/1039 s7b / docs/1044 s7b discipline, no mental
arithmetic):
  1. every decimal literal in docs/1046 is numerically equal to some value in
     the products of this round (arb1045_c0, arb1045_main, arb1045_judgement)
     or of the cross-referenced 1039/1043 rounds (multitrig1039_main,
     multitrig1039_judgement, multitrig1039_slices, multitrig1039_g2_r2,
     multitrig1039_smoke, blind1043_main, blind1043_judgement), or is derived
     here from product values (capture rates, trend mean/range/excursion
     values, pooled n, fires and channel sums, quiet totals, lag share,
     surv-count diffs, shares, C0 life counts, 1039 lives total, L6d pairs);
  2. fraction literals "a/b" in the doc must match a fraction string stored in
     a product, or a/b recomputed from product integer counts (compared after
     reduction); "1/25" comes from the frozen RESOLUTION in the judgement,
     "1/20" from the floor threshold 0.05, "5/400" from the 1039 quiet-gate
     constant (docs/1039 s8);
  3. pytest facts (744 passed / 10 skipped / exit 0 / 77.98s) are re-read from
     logs/arb1045_pytest.log (the cited third, plain-mode run);
  4. the device sha256 in the doc must equal the anchored file hash
     (docs/1039 s3 anchor reused verbatim) and the perturbations.py sha256 /
     git_head prefix must equal the main product's provenance;
  5. load-bearing integers (4224 lives, 1056 raw seeds, 2112 worlds, 352 per
     cell, 1120 C0 lives, 12320 comparisons, 593 fires, 169+263 fired lives,
     702 L6r pairs, 40 L6d pairs, 12 L4 lives, 4 oracle lives, pooled 1104,
     1039 6080 lives total, blind 4224 lives, prior-band surv counts) asserted
     on products.

run: .venv/Scripts/python.exe scripts/arb1045_doccheck.py
exit 0 iff every check hits.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from math import gcd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs",
                   "1046_结果_双信号触发遗忘第三仲裁带_两族D_trig全排0为正_confirmed_three_bands_捕获率趋势判定.md")
FAMILIES = ("sparse_8", "sparse_short6")


def load(name):
    return json.load(open(os.path.join(ROOT, "results", name), encoding="utf-8"))


def red(fr: str) -> str:
    a, b = fr.split("/")
    g = gcd(int(a), int(b))
    return f"{int(a) // g}/{int(b) // g}"


def collect(obj, nums, fracs):
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        nums.append(float(obj))
    elif isinstance(obj, str):
        for m in re.findall(r"\b\d+\.\d+\b", obj):
            nums.append(float(m))
        for m in re.findall(r"(?<!\d)(\d+/\d+)(?!\d)", obj):
            fracs.add(red(m))
    elif isinstance(obj, dict):
        for v in obj.values():
            collect(v, nums, fracs)
    elif isinstance(obj, list):
        for v in obj:
            collect(v, nums, fracs)


def main() -> int:
    c0 = load("arb1045_c0.json")
    main_doc = load("arb1045_main.json")
    judge = load("arb1045_judgement.json")
    m39 = load("multitrig1039_main.json")
    j39 = load("multitrig1039_judgement.json")
    s39 = load("multitrig1039_slices.json")
    g2r2_39 = load("multitrig1039_g2_r2.json")
    smoke39 = load("multitrig1039_smoke.json")
    m43 = load("blind1043_main.json")
    j43 = load("blind1043_judgement.json")

    nums: list[float] = []
    fracs: set = set()
    for doc in (c0, main_doc, judge, m39, j39, s39, g2r2_39, smoke39, m43, j43):
        collect(doc, nums, fracs)

    summary = main_doc["summary"]
    fams = list(FAMILIES)
    ok = True
    bad = []

    def need_decimal(x: float, label: str, tol=1e-9):
        nonlocal ok
        if not any(abs(x - v) <= max(tol, abs(v) * 1e-9) for v in nums):
            bad.append(f"decimal {label}={x} not in products")
            ok = False

    def need_fraction(fr: str, label: str):
        nonlocal ok
        if red(fr) not in fracs:
            bad.append(f"fraction {label}={fr} not in products")
            ok = False

    # ---- derived values recomputed from products --------------------------
    q1, q2 = judge["StageB_third_band"], judge["Q2_replication_readout"]
    cap3 = judge["capture_rate_third_band"]
    for fam in fams:
        nums.append(float(cap3[fam]))          # 0.3856 / 0.6584
    # frozen capture-rate trend values (docs/1045 s6.5), per family
    cap1 = {"sparse_8": 0.5604, "sparse_short6": 0.7273}   # j39 capture field
    cap2 = {"sparse_8": 0.5064, "sparse_short6": 0.4213}   # j43 capture field
    for fam in fams:
        c1 = j39["capture_rate_trigger_over_reset"][fam]
        c2 = j43["capture_rate_trigger_over_reset"][fam]
        if (c1, c2) != (cap1[fam], cap2[fam]):
            bad.append(f"capture band1/2 {fam}: ({c1},{c2}) != ({cap1[fam]},{cap2[fam]})")
            ok = False
        nums.extend([float(c1), float(c2)])
        mean2 = round((c1 + c2) / 2.0, 4)
        range2 = round(abs(c1 - c2), 4)
        nums.extend([mean2, range2, round(mean2 - range2, 4),
                     round(abs(cap3[fam] - mean2), 4)])
        fracs.add(red(judge["capture_rate_trend_frozen_rule"][fam]["mean_two_bands"]))
        fracs.add(red(judge["capture_rate_trend_frozen_rule"][fam]["range_two_bands"]))
    # trend words must be the frozen ones actually judged
    if judge["capture_rate_trend_frozen_rule"]["sparse_8"]["trend_word"] != \
            "capture_rate_declining_trend_warning" or \
            judge["capture_rate_trend_frozen_rule"]["sparse_short6"]["trend_word"] != \
            "capture_rate_fluctuation":
        bad.append("trend words drifted from frozen-rule outcomes")
        ok = False
    pooled_n = judge["pooled_three_bands_descriptive"]["sparse_8"]["n_total"]
    nums.append(float(pooled_n))                   # 1104
    nums.append(float(j43["pooled_two_bands_descriptive"]["sparse_8"]["n_total"]))  # 752
    # fires / channel / fired-lives sums
    fires = {fam: summary[f"v015t_S|{fam}"]["fires_total"] for fam in fams}
    fired = {fam: summary[f"v015t_S|{fam}"]["fired_lives"] for fam in fams}
    fires_total = sum(fires.values())              # 593
    fired_total = sum(fired.values())              # 432
    b_total = sum(summary[f"v015t_S|{fam}"]["fire_channel_attribution"]["b_only"]
                  for fam in fams)                 # 438
    nums.extend([float(fires_total), float(fired_total), float(b_total)])
    fracs.add(red(f"{b_total}/{fires_total}"))     # 438/593
    # quiet totals (both T cells x 2 families)
    quiet_n = sum(judge["quiet_false_fire_thirdband"][fam]["n"] for fam in fams) * 2
    quiet_fired = sum(judge["quiet_false_fire_thirdband"][fam]["fired_lives"]
                      for fam in fams) * 2          # 0 / 1408
    nums.append(float(quiet_n))
    fracs.add(red(f"{quiet_fired}/{quiet_n}"))
    fracs.add(red(f"{quiet_fired}/352"))           # 0/352 per family
    # short6 first-fire lag <= 2 share
    lag = judge["S1_slices"]["sparse_short6"]["first_fire_lag_distribution"]
    lag2 = lag.get("0", 0) + lag.get("1", 0) + lag.get("2", 0)   # 140
    nums.append(float(lag2))
    fracs.add(red(f"{lag2}/{fired['sparse_short6']}"))           # 140/263
    # surv-count paired diffs (27/352 both families)
    d_s8 = summary["v015t_S|sparse_8"]["surv_count"] - summary["v015_S|sparse_8"]["surv_count"]
    d_s6 = summary["v015t_S|sparse_short6"]["surv_count"] - summary["v015_S|sparse_short6"]["surv_count"]
    nums.extend([float(d_s8), float(d_s6)])
    fracs.add(red(f"{d_s8}/352"))
    if d_s8 != d_s6:
        bad.append(f"surv-count diffs differ: {d_s8} vs {d_s6}")
        ok = False
    # early-fire per-family split (0 sparse_8 + 2 short6 = 2)
    exempt = main_doc["leak_checks"]["L6r_trigger_carry"]["early_fire_exempt"]
    e_s8 = sum(1 for e in exempt if e.startswith("sparse_8/"))
    e_s6 = sum(1 for e in exempt if e.startswith("sparse_short6/"))
    nums.extend([float(e_s8), float(e_s6),
                 float(main_doc["leak_checks"]["L6r_trigger_carry"]["early_fire_exempt_count"])])
    # nondiverging per-family split (2 sparse_8 + 1 short6 = 3)
    ndl = main_doc["leak_checks"]["L6r_trigger_carry"]["post_fire_nondiverging_listed"]
    nd_s8 = sum(1 for e in ndl if e["family"] == "sparse_8")
    nd_s6 = sum(1 for e in ndl if e["family"] == "sparse_short6")
    nums.extend([float(nd_s8), float(nd_s6),
                 float(main_doc["leak_checks"]["L6r_trigger_carry"]["post_fire_nondiverging_count"])])
    # perception-rebuild share claim (3/432 ~ 0.7%)
    fracs.add(red(f"{main_doc['leak_checks']['L6r_trigger_carry']['post_fire_nondiverging_count']}"
                  f"/{fired_total}"))              # 3/432
    nums.append(round(100.0 * main_doc["leak_checks"]["L6r_trigger_carry"]
                      ["post_fire_nondiverging_count"] / fired_total, 1))  # 0.7
    # band accounting: raw seeds + worlds + lives
    rows = main_doc["seed_rows"]
    worlds = set()
    for r in rows:
        b, st, s = r["band_used"], r["stride_used"], r["seed"]
        for p in range(3):
            worlds.add((r["family"], b + p * st + s))
    raw_seeds = len({w[1] for w in worlds})        # 1056
    nums.extend([float(raw_seeds), float(len(worlds)), float(main_doc["lives"])])
    fracs.add(red(f"{raw_seeds}/{1060}"))
    # C0 life counts: 1120 compared + 560 v011 = 1680 rerun lives
    v011_n = len(c0["seed_rows_v011"])
    nums.extend([float(v011_n), float(c0["n_compared"] + v011_n)])
    nums.append(float(len(c0["smoke_fields"])))    # 11 fields
    # resolution/floor constants referenced in the doc
    nums.append(float(eval(judge["thresholds"]["resolution"])))   # 1/25 = 0.04
    nums.append(0.05)                                             # floor 1/20
    fracs.add(red(judge["thresholds"]["resolution"]))             # 1/25
    fracs.add(red("1/20"))
    fracs.add(red("5/400"))     # 1039 quiet-gate constant (docs/1039 s8, cited)
    # MDE honesty: predicted half-widths + prior-band observed half-widths
    pred = judge["thresholds"]["predicted_hw95_from_prereg"]
    nums.extend([float(pred["sparse_8"]), float(pred["sparse_short6"])])
    nums.append(float(j43["StageB_blind"]["sparse_8"]["ci95_halfwidth"]))     # 0.0426
    nums.append(float(j43["StageB_blind"]["sparse_short6"]["ci95_halfwidth"]))  # 0.0340
    nums.append(float(j39["StageB"]["sparse_8"]["ci95_halfwidth"]))           # 0.0388
    # L6d total pairs (20 flagoff + 20 cross-device = 40, docs/1046 s7)
    nums.append(float(c0["C0d_l6d_triple"]["flagoff_pairs"]
                      + c0["C0d_l6d_triple"]["cross_device_pairs"]))
    # floor ratio claim (min survival 0.2983 vs floor 1/20)
    min_surv = min(summary[f"{cell}|{fam}"]["survival"]
                   for cell in main_doc["cells"] for fam in fams)
    nums.append(float(min_surv))
    nums.append(round(min_surv / 0.05, 1))         # 6.0
    # 1039 cross-referenced lives total (6080 = 4800 + 1200 + 20*2*2) and blind 4224
    nums.append(float(m39["lives"] + g2r2_39["lives"]
                      + smoke39["seeds_per_family"] * len(smoke39["cells"]) * 2))
    nums.append(float(m43["lives"]))
    # prior-band trigger rates cited in s2 (0.7903/0.8667 and 0.7773/0.8208)
    for fam in fams:
        nums.append(float(j39["trigger_rates_stageB"][fam]["rate_exposed_float"]))
        nums.append(float(j43["trigger_rates_blindband"][fam]["rate_exposed_float"]))

    # ---- pytest log facts --------------------------------------------------
    log = open(os.path.join(ROOT, "logs", "arb1045_pytest.log"),
               encoding="utf-8", errors="replace").read()
    m = re.search(r"(\d+) passed, (\d+) skipped(?:, \d+ warnings)? in (\d+\.\d+)s", log)
    if not m:
        bad.append("pytest summary line not found in logs/arb1045_pytest.log")
        ok = False
    else:
        p, sk, secs = int(m.group(1)), int(m.group(2)), float(m.group(3))
        nums.append(secs)
        if (p, sk) != (744, 10):
            bad.append(f"pytest counts {p}/{sk} != 744/10")
            ok = False

    # ---- sha256 / git head -------------------------------------------------
    def sha256_file(path):
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()

    dev_sha = sha256_file(os.path.join(ROOT, "scripts", "multitrig1039_device.py"))
    pert_sha = sha256_file(os.path.join(ROOT, "src", "viability_agi", "perturbations.py"))
    if dev_sha != main_doc["provenance"]["device_sha256"] or \
            dev_sha != "d1bf58b690a0b1b941b39e4b33ce0fed25f9880a7215505cb1b72ce24f39f42f":
        bad.append("device sha256 drift")
        ok = False
    if pert_sha != main_doc["provenance"]["perturbations_sha256"]:
        bad.append("perturbations sha256 drift")
        ok = False
    if not main_doc["provenance"]["git_head"].startswith("407e756b"):
        bad.append("git head prefix changed (disclose if intentional)")
        ok = False

    # ---- scan the doc ------------------------------------------------------
    # oracle-fidelity fraction "4/4" derived from C0e (checked 4, mismatch 0)
    if c0["C0e_oracle_faithfulness"]["checked"] == 4 and \
            c0["C0e_oracle_faithfulness"]["mismatch_count"] == 0:
        fracs.add(red("4/4"))
    doc = open(DOC, encoding="utf-8").read()
    doc_scan = re.sub(r"§\d+(\.\d+)*", " ", doc)       # section refs are not numbers
    doc_scan = re.sub(r"v0\.1[456]", " ", doc_scan)    # version identifiers
    doc_scan = doc_scan.replace("\u2212", "-")          # unicode minus -> ascii
    doc_scan = re.sub(r"\b(9\d\d|10\d\d)/(9\d\d|10\d\d)\b", " ", doc_scan)
    # ... doc-number citation pairs (e.g. 1033/1034) are not fractions
    doc_scan = re.sub(r"[+\-]?\d+/[+\-]\d+/\d+", " ", doc_scan)
    # ... sign-triples (+39/-12/118) are not fractions
    doc_decimals = [float(x) for x in
                    re.findall(r"(?<![\d.])-?\d+\.\d+(?![\d.])", doc_scan)]
    for x in doc_decimals:
        if not any(abs(x - v) <= max(1e-9, abs(v) * 1e-9) for v in nums):
            bad.append(f"doc decimal {x} unmatched")
            ok = False
    doc_fractions = re.findall(r"(?<![\d./-])(\d+/\d+)(?![\d./-])", doc_scan)
    for fr in doc_fractions:
        if red(fr) not in fracs:
            bad.append(f"doc fraction {fr} unmatched")
            ok = False

    # ---- load-bearing integers ---------------------------------------------
    sl39 = s39["triggered_within_pair_stageB"]
    sl43 = j43["S1_slices"]
    sl45 = judge["S1_slices"]
    ints = {
        "lives": main_doc["lives"],
        "cells_n": summary["v015_S|sparse_8"]["n"],
        "c0_compared": c0["n_compared"],
        "c0_fields": c0["n_field_comparisons"],
        "fires_total": fires_total,
        "fires_s8": fires["sparse_8"],
        "fires_s6": fires["sparse_short6"],
        "fired_s8": fired["sparse_8"],
        "fired_s6": fired["sparse_short6"],
        "l6r_pairs": main_doc["leak_checks"]["L6r_trigger_carry"]["pairs_a"],
        "l6d_flagoff": c0["C0d_l6d_triple"]["flagoff_pairs"],
        "l6d_xdev": c0["C0d_l6d_triple"]["cross_device_pairs"],
        "pooled_n": pooled_n,
        "n1039_stageb": m39["lives"],
        "n1039_total": m39["lives"] + g2r2_39["lives"]
                       + smoke39["seeds_per_family"] * len(smoke39["cells"]) * 2,
        "n1039_blind": m43["lives"],
        "quiet_n": quiet_n,
        "early_fires": main_doc["leak_checks"]["L6r_trigger_carry"]["early_fire_exempt_count"],
        "nondiverging": main_doc["leak_checks"]["L6r_trigger_carry"]["post_fire_nondiverging_count"],
        "surv_counts_s8_carry": summary["v015_S|sparse_8"]["surv_count"],
        "surv_counts_s8_trig": summary["v015t_S|sparse_8"]["surv_count"],
        "surv_counts_s6_carry": summary["v015_S|sparse_short6"]["surv_count"],
        "surv_counts_s6_trig": summary["v015t_S|sparse_short6"]["surv_count"],
        "s39_s8_wins": sl39["sparse_8"]["surv_wins"],
        "s39_s8_loss": sl39["sparse_8"]["surv_losses"],
        "s39_s8_tie": sl39["sparse_8"]["surv_ties"],
        "s39_s6_wins": sl39["sparse_short6"]["surv_wins"],
        "s39_s6_loss": sl39["sparse_short6"]["surv_losses"],
        "s39_s6_tie": sl39["sparse_short6"]["surv_ties"],
        "s43_s8_pos": sl43["sparse_8"]["fired_lives_paired_alive"]["trigger_survives"],
        "s43_s8_neg": sl43["sparse_8"]["fired_lives_paired_alive"]["carry_survives"],
        "s43_s8_tie": sl43["sparse_8"]["fired_lives_paired_alive"]["tie"],
        "s43_s6_pos": sl43["sparse_short6"]["fired_lives_paired_alive"]["trigger_survives"],
        "s43_s6_neg": sl43["sparse_short6"]["fired_lives_paired_alive"]["carry_survives"],
        "s43_s6_tie": sl43["sparse_short6"]["fired_lives_paired_alive"]["tie"],
        "s45_s8_pos": sl45["sparse_8"]["fired_lives_paired_alive"]["trigger_survives"],
        "s45_s8_neg": sl45["sparse_8"]["fired_lives_paired_alive"]["carry_survives"],
        "s45_s8_tie": sl45["sparse_8"]["fired_lives_paired_alive"]["tie"],
        "s45_s6_pos": sl45["sparse_short6"]["fired_lives_paired_alive"]["trigger_survives"],
        "s45_s6_neg": sl45["sparse_short6"]["fired_lives_paired_alive"]["carry_survives"],
        "s45_s6_tie": sl45["sparse_short6"]["fired_lives_paired_alive"]["tie"],
    }
    expect = {
        "lives": 4224, "cells_n": 352, "c0_compared": 1120, "c0_fields": 12320,
        "fires_total": 593, "fires_s8": 223, "fires_s6": 370,
        "fired_s8": 169, "fired_s6": 263, "l6r_pairs": 702,
        "l6d_flagoff": 20, "l6d_xdev": 20, "pooled_n": 1104,
        "n1039_stageb": 4800, "n1039_total": 6080, "n1039_blind": 4224,
        "quiet_n": 1408, "early_fires": 2, "nondiverging": 3,
        "surv_counts_s8_carry": 105, "surv_counts_s8_trig": 132,
        "surv_counts_s6_carry": 237, "surv_counts_s6_trig": 264,
        "s39_s8_wins": 60, "s39_s8_loss": 9, "s39_s8_tie": 142,
        "s39_s6_wins": 35, "s39_s6_loss": 11, "s39_s6_tie": 266,
        "s43_s8_pos": 50, "s43_s8_neg": 11, "s43_s8_tie": 117,
        "s43_s6_pos": 27, "s43_s6_neg": 11, "s43_s6_tie": 214,
        "s45_s8_pos": 39, "s45_s8_neg": 12, "s45_s8_tie": 118,
        "s45_s6_pos": 35, "s45_s6_neg": 8, "s45_s6_tie": 220,
    }
    for k, v in expect.items():
        if ints[k] != v:
            bad.append(f"integer {k}: product {ints[k]} != expected {v}")
            ok = False

    if raw_seeds != 1056 or len(worlds) != 2112:
        bad.append(f"band accounting: raw {raw_seeds} worlds {len(worlds)} != 1056/2112")
        ok = False

    # verdict word must be the frozen headline
    if judge["round_verdict"] != "confirmed_three_bands":
        bad.append(f"round verdict {judge['round_verdict']} != confirmed_three_bands")
        ok = False

    print(f"doc decimals scanned: {len(doc_decimals)} | doc fractions: "
          f"{len(doc_fractions)} | product decimals: {len(nums)}")
    if not ok:
        print("DOCCHECK FAILED:")
        for b in bad:
            print("  -", b)
        return 1
    print("doccheck: ALL HIT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
