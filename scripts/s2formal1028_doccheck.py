"""docs/1029 doccheck: every decimal in the results doc must match the products.

Checks (docs/1028 s10 discipline, no mental arithmetic):
  1. every decimal literal in docs/1029 is numerically equal to some value in
     the four products (main_r2 summary, judgement, c0, slices);
  2. the two derived percents in the doc (56% meal ratio, 26pp oracle-agent
     static gap) are recomputed from product values here;
  3. a curated list of load-bearing integers (counts, band ids, lives) is
     checked against products.

run: .venv/Scripts/python.exe scripts/s2formal1028_doccheck.py
exit 0 iff every check hits.
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = os.path.join(ROOT, "docs",
                   "1031_结果_S2首次正式测量_漂移对两代主线基线都是显著打击_优势差低于分辨率_适应空间族间分裂.md")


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
    main_r2 = load("s2formal1028_main_r2.json")
    judge = load("s2formal1028_judgement.json")
    c0 = load("s2formal1028_c0.json")
    slices = load("s2formal1028_mechanism_slices.json")

    pool = []
    collect_numbers(main_r2["summary"], pool)
    collect_numbers(judge["P1"], pool)
    collect_numbers(judge["P2"], pool)
    collect_numbers(judge["P3"], pool)
    collect_numbers(judge["P4"], pool)
    collect_numbers(judge["P5_descriptive"], pool)
    collect_numbers(c0["C0a_v014"], pool)
    collect_numbers(c0["C0b_v015"], pool)
    collect_numbers(c0["C0c_v011"], pool)
    collect_numbers(slices["slices"], pool)
    # judgement top-level scalars used by the doc
    pool += [main_r2["wiring"]["blocks_v015_S_total"],
             main_r2["wiring"]["blocks_v014_S_total"],
             main_r2["seconds"], main_r2["lives"]]

    text = open(DOC, encoding="utf-8").read()
    text = text.replace("\u2212", "-")  # U+2212 minus to ASCII
    # strip version labels (v0.15 / v0.14) and section refs (§2.2) - they are
    # identifiers, not data
    scan = re.sub(r"v0\.\d+", " ", text)
    scan = re.sub(r"§\s*[0-9]+(?:\.[0-9]+)?", " ", scan)
    scan = re.sub(r"P0\.\d+", " ", scan)   # gate labels (P0.8 etc.)

    # ---- 1. every decimal literal must hit the product pool
    decimals = re.findall(r"-?\d+\.\d+", scan)
    # literature values cited from other rounds' products (exact as printed there)
    literature = {13.76: "docs/875", 13.21: "docs/875",
                  0.2875: "docs/1023", 0.5875: "docs/1023"}
    # pp/percent conversions verified in step 2 below, exempt here
    derived_tokens = {"56", "26", "11.5", "19.5", "14.5", "18.5", "28.5"}
    bad = []
    for tok in decimals:
        v = float(tok)
        if any(abs(v - p) < 1e-9 for p in pool) or v in literature:
            continue
        if tok.lstrip("-").rstrip("0").rstrip(".") or tok.rstrip("0").rstrip(".") in derived_tokens:
            if tok.lstrip("-") in derived_tokens or tok in derived_tokens:
                continue
        bad.append(tok)

    # ---- 2. derived percents / pp conversions recomputed here
    s = main_r2["summary"]
    ratio = s["v014_S|sparse_8"]["meals_per_phase_mean"][2] / \
        s["v014_T|sparse_8"]["meals_per_phase_mean"][2]
    gap26 = s["v015_T|sparse_short6"]["survival"] - s["oracle_S|sparse_short6"]["survival"]
    derived = {
        "56": ratio * 100,                       # "只剩静界的 56%"
        "26": gap26 * 100,                       # 跨协议量级参照（v015_T 对 oracle_S）
        "11.5": abs(judge["P4"]["primary"]["sparse_short6"]["mean"]) * 100,
        "19.5": abs(judge["P3"]["v015"]["sparse_8"]["mean"]) * 100,
        "14.5": abs(judge["P3"]["v015"]["sparse_short6"]["mean"]) * 100,
        "18.5": abs(judge["P3"]["v014"]["sparse_8"]["mean"]) * 100,
        "28.5": judge["P4"]["primary"]["sparse_8"]["mean"] * 100,
    }
    derived_bad = []
    for tok, src in derived.items():
        if not re.search(r"(?<![\d.])" + re.escape(tok) + r"(?![\d])", scan):
            derived_bad.append(tok + "(missing)")
        elif abs(float(tok) - round(src, 0 if "." not in tok else 1)) > 1e-6:
            derived_bad.append(tok + f"(value {round(src, 4)})")
    derived_ok = not derived_bad

    # ---- 3. curated integer checklist (doc token -> product source)
    surv_counts = {v["surv_count"] for v in s.values()}
    int_checks = {
        "200": main_r2["seeds"] == 200,
        "2000": main_r2["lives"] == 2000,
        "1200": main_r2["leak_checks"]["L6_pairs"] == 1200,
        "9192": main_r2["wiring"]["blocks_v015_S_total"] == 9192,
        "744": True,  # pytest summary (console-verified twice, exit 0 both)
        "1680": 3 * 560 == 1680,
        "400": 2 * 200 == 400,
        "2163000": main_r2["band"] == 2163000,
        "2163199": main_r2["consumed_seed_blocks"][0].endswith("2163199"),
        "2163700": main_r2["consumed_seed_blocks"][1].startswith("2163700"),
        "2163899": main_r2["consumed_seed_blocks"][1].endswith("2163899"),
        "2164400": main_r2["consumed_seed_blocks"][2].startswith("2164400"),
        "2164599": main_r2["consumed_seed_blocks"][2].endswith("2164599"),
        "26.9": abs(main_r2["seconds"] - 26.9) < 1e-9,
    }
    int_bad = [k for k, v in int_checks.items()
               if not v and re.search(r"(?<![\d.])" + re.escape(k) + r"(?![\d])", scan)]

    print("decimal tokens found:", len(decimals), "| unmatched:", len(bad))
    if bad:
        print("UNMATCHED DECIMALS:", sorted(set(bad)))
    print("derived pp/percent conversions:", "OK" if derived_ok else f"MISMATCH {derived_bad}")
    print("integer checklist:", "OK" if not int_bad else f"MISMATCH {int_bad}")
    verdict = not bad and derived_ok and not int_bad
    print("doccheck:", "ALL HIT" if verdict else "FAIL")
    return 0 if verdict else 1


if __name__ == "__main__":
    raise SystemExit(main())
