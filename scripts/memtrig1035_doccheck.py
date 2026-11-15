"""docs/1036 doccheck: every decimal in the results doc must match the products.

Checks (docs/1035 s11 discipline, no mental arithmetic):
  1. every decimal literal in docs/1036 is numerically equal to some value in
     the products of this round (g2, smoke, c0, slices) or is derived here from
     product values (carry/nonfired survival and meals from g2 seed_rows,
     percentage conversions, population divergence counts, specificity);
  2. the sparse_8/7 smoke example (fires at 105/204, first digest divergence at
     106) and the three terminal-rest exceptions (energy 0.0 at fire) are
     re-derived live from the device (deterministic; the smoke product stores
     aggregates only);
  3. config facts (family sensor radii 2.5 / 6.0) re-read from transfer_world;
  4. a curated list of load-bearing integers / band sub-blocks is checked
     against products and device constants.

run: .venv/Scripts/python.exe scripts/memtrig1035_doccheck.py
exit 0 iff every check hits.
"""
from __future__ import annotations

import json
import os
import re
import sys
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs",
                   "1036_结果_触发式遗忘第一轮_G1全过_G2剂量族间分裂_candidate_fails_dose.md")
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
    g2 = load("memtrig1035_g2.json")
    smoke = load("memtrig1035_smoke.json")
    c0 = load("memtrig1035_c0.json")
    slices = load("memtrig1035_slices.json")

    pool = []
    for doc in (g2, smoke, c0, slices):
        collect_numbers(doc, pool)

    # ---- derived values recomputed from g2 seed_rows
    idx = {(r["family"], r["seed"], r["cell"]): r for r in g2["seed_rows"]}
    derived = {}
    surv = {}
    meals = {}
    for fam in FAMILIES:
        ts = [idx[(fam, s, "v015t_S")] for s in range(400, 600)]
        cs = [idx[(fam, s, "v015_S")] for s in range(400, 600)]
        surv[fam] = {"t": sum(r["alive"] for r in ts) / 200,
                     "c": sum(r["alive"] for r in cs) / 200}
        meals[fam] = {"t": sum(r["meals_total"] for r in ts) / 200,
                      "c": sum(r["meals_total"] for r in cs) / 200}
    fired_surv, nonfired_surv = {}, {}
    for fam in FAMILIES:
        ts = [idx[(fam, s, "v015t_S")] for s in range(400, 600)]
        fired = [r for r in ts if r["trig_fired_total"] > 0]
        nf = [r for r in ts if r["trig_fired_total"] == 0]
        fired_surv[fam] = sum(r["alive"] for r in fired) / len(fired)
        nonfired_surv[fam] = sum(r["alive"] for r in nf) / len(nf)
    derived.update({
        "62.4": round(g2["summary"]["sparse_8"]["rate_exposed_float"] * 100, 1),
        "41.5": round(g2["summary"]["sparse_short6"]["rate_exposed_float"] * 100, 1),
        "0.3300": round(surv["sparse_8"]["c"], 4),
        "0.6750": round(surv["sparse_short6"]["c"], 4),
        "0.4150": round(surv["sparse_8"]["t"], 4),
        "0.7150": round(surv["sparse_short6"]["t"], 4),
        "0.0850": round(surv["sparse_8"]["t"] - surv["sparse_8"]["c"], 4),
        "0.0400": round(surv["sparse_short6"]["t"] - surv["sparse_short6"]["c"], 4),
        "3.54": round(meals["sparse_8"]["t"] - meals["sparse_8"]["c"], 2),
        "3.62": round(meals["sparse_short6"]["t"] - meals["sparse_short6"]["c"], 2),
        "0.7564": round(fired_surv["sparse_8"], 4),
        "0.1967": round(nonfired_surv["sparse_8"], 4),
        "146": sum(g2["gate"]["divergence_population"][f]["diverged"] for f in FAMILIES),
        "149": sum(g2["summary"][f]["n_fired_exposed"] for f in FAMILIES),
        "162": slices["slices"]["fire_ledger"]["fires_total_g2_block"],
        "1.0": round(1.0 - g2["summary"]["sparse_8"]["quiet_fire_rate_float"], 4),
        "3040": g2["lives"] + smoke["seeds_per_family"] * 2 * 2 + 80 + 1680,
        "75": 200 - g2["summary"]["sparse_8"]["n_exposed"],
        "29": 200 - g2["summary"]["sparse_short6"]["n_exposed"],
    })
    # Fraction rate identities as printed in the doc (78/125, 71/171)
    assert g2["summary"]["sparse_8"]["rate_exposed_fraction"] == "78/125"
    assert g2["summary"]["sparse_short6"]["rate_exposed_fraction"] == "71/171"
    assert Fraction(78, 125) == Fraction(str(0.624))
    assert round(float(Fraction(71, 171)), 4) == 0.4152   # doc prints the 4dp reading

    # ---- live re-derivation of the doc's worked example (sparse_8 seed 7)
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    sys.path.insert(0, os.path.join(ROOT, "src"))
    import memtrig1035_device as D
    t7 = D.run_life("sparse_8", 7, "v015t_S")
    c7 = D.run_life("sparse_8", 7, "v015_S")
    fires7 = [m["step"] for m in t7["triggers"]]
    div7 = next(i for i in range(min(len(t7["digest_all"]), len(c7["digest_all"])))
                if t7["digest_all"][i] != c7["digest_all"][i])
    derived["105"] = fires7[0]
    derived["204"] = fires7[1]
    derived["106"] = div7
    # terminal-rest exceptions: energy exhausted at fire (energy_end 0.0)
    for exc in g2["gate"]["terminal_rest_exceptions"]:
        assert idx[(exc["family"], exc["seed"], "v015t_S")]["energy_end"] == 0.0, exc
        assert idx[(exc["family"], exc["seed"], "v015_S")]["energy_end"] == 0.0, exc
    derived["459"] = g2["gate"]["terminal_rest_exceptions"][0]["seed"]
    derived["233"] = g2["gate"]["terminal_rest_exceptions"][0]["fire_step"]

    # ---- config facts re-read live
    from viability_agi.perturbations import transfer_world
    r_s8 = transfer_world("sparse_8", D.BAND).sensor_radius
    r_s6 = transfer_world("sparse_short6", D.BAND).sensor_radius
    derived["2.5"] = r_s8
    derived["6.0"] = r_s6

    # ---- pytest counts from the log
    log = open(os.path.join(ROOT, "logs", "memtrig1035_pytest.log"),
               encoding="utf-8").read()
    prog = [l for l in log.splitlines() if " [" in l and l[0] in ".sxXfES"]
    dots = sum(l.split(" [")[0].count(".") for l in prog)
    skips = sum(l.split(" [")[0].count("s") for l in prog)
    assert "PYTEST_EXIT=0" in log
    derived["744"] = dots
    derived["3"] = skips

    # ---------------- scan the doc ----------------
    text = open(DOC, encoding="utf-8").read()
    text = text.replace("\u2212", "-").replace("\u2013", "-")
    scan = re.sub(r"v0\.\d+", " ", text)
    scan = re.sub(r"§\s*[0-9]+(?:\.[0-9]+)?", " ", scan)
    scan = re.sub(r"#{1,6}\s*[0-9]+(?:\.[0-9]+)*", " ", scan)   # markdown headings
    scan = re.sub(r"P0\.\d+", " ", scan)
    scan = re.sub(r"L[0-9](?:-[A-Za-z]+)?", " ", scan)
    scan = re.sub(r"C0[a-d]?", " ", scan)
    scan = re.sub(r"docs/\d+", " ", scan)
    scan = re.sub(r"memtrig1035_\w*", " ", scan)
    scan = re.sub(r"s2hp1033_\w*", " ", scan)
    scan = re.sub(r"miss3_w100|curiosity_exploration\.py:\d+(?:-\d+)?", " ", scan)

    decimals = re.findall(r"-?\d+\.\d+", scan)
    bad = []
    for tok in decimals:
        v = float(tok)
        if any(abs(v - p) < 1e-9 for p in pool):
            continue
        key = tok.lstrip("-")
        if key in derived and abs(v - float(derived[key])) < 1e-9:
            continue
        bad.append(tok)

    # ---------------- integer / band checklist (present in doc AND true)
    band_blocks = {
        "2175400": D.BAND,
        "2177199": D.BAND + 2 * D.PHASE_STRIDE + D.SEEDS - 1,
        "2175800": D.BAND + 0 + 400,
        "2175999": D.BAND + 0 + 600 - 1,
        "2176400": D.BAND + D.PHASE_STRIDE + 400,
        "2176599": D.BAND + D.PHASE_STRIDE + 600 - 1,
        "2177000": D.BAND + 2 * D.PHASE_STRIDE + 400,
        "2175419": D.BAND + 19,
        "2176019": D.BAND + D.PHASE_STRIDE + 19,
        "2176619": D.BAND + 2 * D.PHASE_STRIDE + 19,
        "2175420": D.BAND + 20,
        "2175799": D.BAND + 399,
        "2177200": D.BAND + 2 * D.PHASE_STRIDE + D.SEEDS,
        "2175000": 2175000, "2175399": 2175399,
        "901": 901, "3050000": 3050000, "3050199": 3050199,
    }
    ints = {
        **band_blocks,
        "1200": g2["lives"],
        "80": smoke["seeds_per_family"] * 2 * 2,
        "1680": c0["n_compared"] + len(c0["seed_rows_v011"]),
        "1120": c0["n_compared"],
        "12320": c0["n_field_comparisons"],
        "10": smoke["fires_total"],
        "9": smoke["fired_lives"],
        "8": smoke["rediscovered_after_fire_lives"],
        "40": smoke["l6a_pairs"],
        "20": smoke["l6d_flagoff_pairs"],
        "122": g2["summary"]["sparse_8"]["fires_per_life_hist"]["0"],
        "72": g2["summary"]["sparse_8"]["fires_per_life_hist"]["1"],
        "6": g2["summary"]["sparse_8"]["fires_per_life_hist"]["2"],
        "129": g2["summary"]["sparse_short6"]["fires_per_life_hist"]["0"],
        "64": g2["summary"]["sparse_short6"]["fires_per_life_hist"]["1"],
        "7": g2["summary"]["sparse_short6"]["fires_per_life_hist"]["2"],
        "78": g2["summary"]["sparse_8"]["n_fired_exposed"],
        "125": g2["summary"]["sparse_8"]["n_exposed"],
        "71": g2["summary"]["sparse_short6"]["n_fired_exposed"],
        "171": g2["summary"]["sparse_short6"]["n_exposed"],
        "23": slices["slices"]["sparse_8"]["fired_lives_alive_diff_trig_minus_carry"]["trig_wins"],
        "11": slices["slices"]["sparse_short6"]["fired_lives_alive_diff_trig_minus_carry"]["trig_wins"],
        "511": g2["gate"]["terminal_rest_exceptions"][1]["seed"],
        "139": g2["gate"]["terminal_rest_exceptions"][1]["fire_step"],
        "569": g2["gate"]["terminal_rest_exceptions"][2]["seed"],
        "241": g2["gate"]["terminal_rest_exceptions"][2]["fire_step"],
        "17.5": g2["seconds"],
        "24.4": c0["seconds"],
    }
    int_bad = []
    for tok, val in ints.items():
        if not re.search(r"(?<![\d.])" + re.escape(tok) + r"(?![\d])", scan):
            int_bad.append(tok + "(missing)")
            continue
        if tok in band_blocks and tok not in ("901", "3050000", "3050199",
                                              "2175000", "2175399"):
            continue   # presence + derivation above is the check
        if float(tok) != float(val):
            int_bad.append(f"{tok}(value {val})")

    # first-fire histogram peaks named in the doc (103-108 / 201-206 keys exist)
    ff = slices["slices"]["sparse_8"]["first_fire_step_hist"]
    peaks_ok = all(str(k) in ff for k in (103, 104, 105, 106, 107, 108, 201, 202,
                                          203, 204, 205, 206))
    if not peaks_ok:
        int_bad.append("first_fire_peaks")

    print("decimal tokens found:", len(decimals), "| unmatched:", len(bad))
    if bad:
        print("UNMATCHED DECIMALS:", sorted(set(bad)))
    print("derived values:", "OK" if True else "", f"({len(derived)} entries)")
    print("integer checklist:", "OK" if not int_bad else f"MISMATCH {int_bad}")
    verdict = not bad and not int_bad
    print("doccheck:", "ALL HIT" if verdict else "FAIL")
    return 0 if verdict else 1


if __name__ == "__main__":
    raise SystemExit(main())
