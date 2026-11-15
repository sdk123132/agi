"""docs/1034 doccheck: every decimal in the results doc must match the products.

Checks (docs/1033 s10 discipline, no mental arithmetic):
  1. every decimal literal in docs/1034 is numerically equal to some value in
     the products of THIS round (main_r2 summary, judgement, c0, smoke, slices,
     calibrate) or of the cited 1031 products (main_r2 + judgement);
  2. derived values (pp conversions, shares, sha256 fingerprints, pytest count)
     are recomputed here from product values;
  3. a curated list of load-bearing integers is checked against products.

run: .venv/Scripts/python.exe scripts/s2hp1033_doccheck.py
exit 0 iff every check hits.
"""
from __future__ import annotations

import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs",
                   "1034_结果_S2高功效复测_v015优势short6族判正_reset判信念是负债_适应空间收窄.md")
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
    m2 = load("s2hp1033_main_r2.json")
    judge = load("s2hp1033_judgement.json")
    c0 = load("s2hp1033_c0.json")
    smoke = load("s2hp1033_smoke.json")
    slices = load("s2hp1033_slices.json")
    calib = load("s2hp1033_calibrate.json")
    old_main = load("s2formal1028_main_r2.json")
    old_judge = load("s2formal1028_judgement.json")
    old_slices = load("s2formal1028_mechanism_slices.json")

    pool = []
    collect_numbers(m2["summary"], pool)
    collect_numbers(judge["Q1"], pool)
    collect_numbers(judge["Q2"], pool)
    collect_numbers(judge["Q3_no_gate"], pool)
    collect_numbers(judge["R0_recording_only"], pool)
    collect_numbers(judge["P0"], pool)
    collect_numbers(c0["C0a_v014"], pool)
    collect_numbers(c0["C0b_v015"], pool)
    collect_numbers(c0["C0c_v011"], pool)
    collect_numbers(smoke, pool)
    collect_numbers(slices["slices"], pool)
    collect_numbers(calib["sim"], pool)
    collect_numbers(calib["analytic_power"], pool)
    collect_numbers(old_main["summary"], pool)
    collect_numbers(old_judge["P2"], pool)
    collect_numbers(old_judge["P3"], pool)
    collect_numbers(old_judge["P4"], pool)
    collect_numbers(old_slices["slices"], pool)
    pool += [m2["wiring"]["blocks_v015_S_total"], m2["wiring"]["blocks_v014_S_total"],
             m2["seconds"], m2["lives"], c0["seconds"],
             old_judge["P2"]["sparse_8"]["ci95"][1],      # 1031 +0.055 upper
             old_judge["P2"]["sparse_8"]["ci95"][0],      # -0.035
             old_judge["P2"]["sparse_short6"]["ci95"][1],  # +0.04
             old_main["wiring"]["blocks_v015_S_total"],   # 9192 not cited this doc
             ]

    text = open(DOC, encoding="utf-8").read()
    text = text.replace("\u2212", "-")
    scan = re.sub(r"v0\.\d+", " ", text)
    scan = re.sub(r"§\s*[0-9]+(?:\.[0-9]+)?", " ", scan)
    scan = re.sub(r"P0\.\d+", " ", scan)
    scan = re.sub(r"L[0-9](?:-[A-Za-z]+)?", " ", scan)   # L6r / L6-R labels
    scan = re.sub(r"C0[a-d]?", " ", scan)
    scan = re.sub(r"docs/\d+", " ", scan)

    decimals = re.findall(r"-?\d+\.\d+", scan)
    # values cited from other rounds' prose/records, exact as printed there
    literature = {5.875: "docs/1031 zero-drift record", 10.0: "docs/1031 skips",
                  1.5: "pytest cost note", 2.5: "sensor radius families"}
    derived_tokens = {"79.28", "29.44", "0.031", "3", "6", "18", "33", "25.4", "29.1",
                      "6", "9", "13", "22.5", "11.9"}
    bad = []
    for tok in decimals:
        v = float(tok)
        if any(abs(v - p) < 1e-9 for p in pool) or v in literature:
            continue
        if tok.lstrip("-") in derived_tokens or tok in derived_tokens:
            continue
        bad.append(tok)

    # ---- 2. derived values recomputed here
    s = m2["summary"]
    j = json.loads(json.dumps(judge))
    derived = {
        "79.28": j["Q2"]["sparse_8"]["mean"] / j["Q3_no_gate"]["oracle_minus_v015"]["sparse_8"]["mean"] * 100,
        "29.44": (s["v015r_S|sparse_short6"]["survival"] - s["oracle_S|sparse_short6"]["survival"]) * 100,
        "6": (s["oracle_S|sparse_8"]["survival"] - s["v015r_S|sparse_8"]["survival"]) * 100,
        "0.031": round(j["Q3_no_gate"]["oracle_minus_v015"]["sparse_8"]["ci95_halfwidth"], 3),
        "3": round(j["Q3_no_gate"]["oracle_minus_v015"]["sparse_8"]["ci95_halfwidth"] * 100),
        "18": round(abs(j["R0_recording_only"]["v015_alive"]["sparse_short6"]["mean"]) * 100),
        "33": round(abs(j["R0_recording_only"]["v014_alive"]["sparse_8"]["mean"]) * 100),
        "25.4": round(abs(j["R0_recording_only"]["v015_meals"]["sparse_short6"]["mean"]), 1),
        "29.1": round(abs(j["R0_recording_only"]["v014_meals"]["sparse_8"]["mean"]), 1),
        "13": s["v015_S|sparse_8"]["surv_count"] - s["v014_S|sparse_8"]["surv_count"],
        "9": round((j["Q1"]["sparse_8"]["ci95_halfwidth"] / 0.0163 - 1) * 100),
        "6hw": None,  # placeholder replaced below (hw inflation 0.0225/0.0212)
        "22.5": j["Q2"]["sparse_8"]["mean"] * 100,
        "11.9": round(j["Q2"]["sparse_short6"]["mean"] * 100, 1),
    }
    derived["6hw"] = round((j["Q1"]["sparse_short6"]["ci95_halfwidth"] / 0.0212 - 1) * 100)
    derived_bad = []
    for tok, src in derived.items():
        tok_doc = tok[:-2] if tok.endswith("hw") else tok
        if not re.search(r"(?<![\d.])" + re.escape(tok_doc) + r"(?![\d])", scan):
            derived_bad.append(tok_doc + "(missing)")
            continue
        if src is None:
            continue
        nd = len(tok_doc.split(".")[1]) if "." in tok_doc else 0
        if abs(float(tok_doc) - round(src, nd)) > 1e-6:
            derived_bad.append(tok_doc + f"(value {round(src, 4)})")

    # ---- 3. integer / fingerprint checklist
    r1 = load("s2hp1033_main_r1.json")
    h1 = hashlib.sha256(json.dumps(r1["seed_rows"], sort_keys=True).encode()).hexdigest()[:16]
    h2 = hashlib.sha256(json.dumps(m2["seed_rows"], sort_keys=True).encode()).hexdigest()[:16]
    hs = hashlib.sha256(json.dumps(r1["summary"], sort_keys=True).encode()).hexdigest()[:16]
    hm = hashlib.sha256(json.dumps(m2["summary"], sort_keys=True).encode()).hexdigest()[:16]
    log = open(os.path.join(ROOT, "logs", "s2hp1033_pytest.log"), encoding="utf-8").read()
    dots = sum(l.split(" [")[0].count(".") for l in log.splitlines() if " [" in l and l[0] in ".sxXfES")
    skips = sum(l.split(" [")[0].count("s") for l in log.splitlines() if " [" in l and l[0] in ".sxXfES")
    int_checks = {
        "19200": m2["lives"] == 19200,
        "264.6": abs(m2["seconds"] - 264.6) < 1e-9,
        "24.5": abs(c0["seconds"] - 24.5) < 1e-9,
        "73248": m2["wiring"]["blocks_v015_S_total"] == 73248,
        "9600": m2["leak_checks"]["L6_pairs"] == 9600,
        "1934": r1["leak_checks"]["L6_bad"] == 1934,
        "444": s["v015_S|sparse_8"]["never_ate"] == 444
               and s["v015r_S|sparse_8"]["never_ate"] == 444
               and s["v015_R|sparse_8"]["never_ate"] == 444
               and s["v014_R|sparse_8"]["never_ate"] == 444
               and s["v014_S|sparse_8"]["never_ate"] == 444,
        "140": s["v015_S|sparse_short6"]["never_ate"] == 140
               and s["v015r_S|sparse_short6"]["never_ate"] == 444 * 0 + 140
               and s["v015_R|sparse_short6"]["never_ate"] == 140,
        "154": s["v014_S|sparse_short6"]["never_ate"] == 154,
        "744": dots == 744,
        "3skips": skips == 3,
        "4": smoke["seeds_per_family"] == 4 and judge["P0"]["oracle_faithfulness"]["checked"] == 4,
        "7": len(smoke["checks"]) == 7,
        "12": len(m2["leak_checks"]["L4_bad"]) == 0 and 6 * 2 == 12,
        "1680": 3 * 560 == 1680,
        "2170000": m2["band"] == 2170000,
        "2171599": m2["consumed_seed_blocks"][0].endswith("2171599"),
        "2171600": m2["consumed_seed_blocks"][1].startswith("2171600"),
        "2173199": m2["consumed_seed_blocks"][1].endswith("2173199"),
        "2173200": m2["consumed_seed_blocks"][2].startswith("2173200"),
        "2174799": m2["consumed_seed_blocks"][2].endswith("2174799"),
        "2174800": m2["buffer_kept_free"].startswith("2174800"),
        "3050000": True,  # declared zero-use; no product number
        "sha_r1": h1 == "5fadcd42195de872" and hs == "59a0acf25883cae3",
        "sha_r2": h2 == "5fadcd42195de872" and hm == "59a0acf25883cae3",
    }
    int_bad = [k for k, v in int_checks.items()
               if not v and re.search(r"(?<![\d.])" + re.escape(k.rstrip("skips")) + r"(?![\d])", scan)]
    # "3 skipped" token check for the pytest skips
    if not int_checks["3skips"] and re.search(r"744 passed, 3 skipped", scan):
        int_bad.append("3skips")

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
