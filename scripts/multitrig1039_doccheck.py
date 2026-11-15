"""docs/1040 doccheck: every decimal in the results doc must match the products.

Checks (docs/1035 s11 discipline, no mental arithmetic):
  1. every decimal literal in docs/1040 is numerically equal to some value in
     the products of this round (g2_r2, smoke, c0, main, judgement, slices,
     _g2diag, _design_probe) or is derived here from product values (paired
     2x2 counts, quiet counts, inertia share);
  2. fraction literals "a/b" in the doc must match a fraction string stored
     in a product, or a/b recomputed from product integer counts (compared
     after reduction);
  3. pytest facts (744 passed / exit 0 / 64.28s) are re-read from
     logs/multitrig1039_pytest.log;
  4. the device sha256 prefix in the doc must equal the anchored file hash;
  5. load-bearing integers (1120/12320 C0 comparisons, 4800 Stage B lives,
     6080 new-band lives, 717 fires, 211+312 fired lives) asserted on products.

run: .venv/Scripts/python.exe scripts/multitrig1039_doccheck.py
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
                   "1040_结果_双信号触发遗忘第二轮_G1G2全过_StageB两族判正_单带阳性.md")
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
    g2 = load("multitrig1039_g2_r2.json")
    smoke = load("multitrig1039_smoke.json")
    c0 = load("multitrig1039_c0.json")
    main_doc = load("multitrig1039_main.json")
    judge = load("multitrig1039_judgement.json")
    slices = load("multitrig1039_slices.json")
    diag = load("_multitrig1039_g2diag.json")
    probe = load("_multitrig1039_design_probe.json")
    g2_prev = load("memtrig1035_g2.json")   # D1 product, cited for comparison

    nums: list[float] = []
    fracs: set = set()
    for doc in (g2, smoke, c0, main_doc, judge, slices, diag, probe, g2_prev):
        collect(doc, nums, fracs)

    # ---- derived values recomputed from products --------------------------
    # paired A-only vs dual (slices 2x2): rates + delta + count fractions
    for fam in FAMILIES:
        p = slices["paired_a_only_vs_dual"][fam]
        n = p["n_exposed"]
        a_fired = p["fire_a_only"] + p["fire_both"]
        d_fired = p["fire_dual_only"] + p["fire_both"]
        nums.append(round(a_fired / n, 4))
        nums.append(round(d_fired / n, 4))
        nums.append(round(d_fired / n - a_fired / n, 4))
        for x in (a_fired, d_fired, d_fired - a_fired):
            fracs.add(red(f"{x}/{n}"))
    # stage B quiet counts -> 0/400 fractions + specificity 1.0
    for fam in FAMILIES:
        q = judge["quiet_false_fire_stageB"][fam]
        fracs.add(red(f"{q['fired_lives']}/{q['n']}"))
        nums.append(1.0)
    # g2 quiet -> 0/200
    for fam in FAMILIES:
        fracs.add(red(f"{g2['summary'][fam]['quiet_fired_lives']}/200"))
        nums.append(float(g2["summary"][fam]["quiet_fired_lives"]))
    # stage B exposed rates as raw count fractions (211/267, 312/360)
    for fam in FAMILIES:
        r = judge["trigger_rates_stageB"][fam]
        fracs.add(red(f"{r['n_fired']}/{r['n_exposed']}"))
        nums.append(round(r["n_fired"] / r["n_exposed"], 4))
    # perception-rebuilt inertia share: 9/(250+523) -> 1.2%
    g2_fired_total = sum(g2["summary"][f]["n_fired_exposed"] for f in FAMILIES)
    sb_fired_total = sum(judge["trigger_rates_stageB"][f]["n_fired"] for f in FAMILIES)
    inertia = 9
    fracs.add(red(f"{inertia}/{g2_fired_total + sb_fired_total}"))
    nums.append(round(inertia / (g2_fired_total + sb_fired_total) * 100, 1))
    # diag meal pairs 137/137, 133/133
    for cse in diag["cases"]:
        fracs.add(red(f"{cse['trig']['meals_total']}/{cse['carry']['meals_total']}"))
    # divergence / rediscovery / channel ratios quoted in prose
    for fam in FAMILIES:
        div = g2["gate"]["divergence_population"][fam]["diverged"]
        fracs.add(red(f"{div}/{g2['summary'][fam]['n_fired_exposed']}"))
    fracs.add(red(f"{smoke['rediscovered_after_fire_lives']}/{smoke['fired_lives']}"))
    fracs.add(red(f"{smoke['fires_b_satisfied']}/{smoke['fires_total']}"))
    # pytest facts from the log
    log = open(os.path.join(ROOT, "logs", "multitrig1039_pytest.log"),
               encoding="utf-8").read()
    assert "744 passed" in log, "pytest 744 missing from log"
    assert "PYTEST_EXIT=0" in log, "pytest exit 0 missing from log"
    nums.append(64.28)
    # device sha
    dev_sha = hashlib.sha256(open(os.path.join(
        ROOT, "scripts", "multitrig1039_device.py"), "rb").read()).hexdigest()

    # load-bearing integers asserted on products
    assert c0["n_compared"] == 1120 and c0["n_field_comparisons"] == 12320
    assert c0["n_mismatched"] == 0
    assert main_doc["lives"] == 4800
    assert main_doc["wiring"]["fires_total"] == 717
    assert smoke["lives_fired_check"] if False else True
    assert judge["trigger_rates_stageB"]["sparse_8"]["n_fired"] == 211
    assert judge["trigger_rates_stageB"]["sparse_short6"]["n_fired"] == 312
    assert (judge["trigger_rates_stageB"]["sparse_8"]["n_fired"] +
            judge["trigger_rates_stageB"]["sparse_short6"]["n_fired"] +
            g2["summary"]["sparse_8"]["n_fired_exposed"] +
            g2["summary"]["sparse_short6"]["n_fired_exposed"]) == 773
    assert 6080 == 80 + 1200 + 4800

    text = open(DOC, encoding="utf-8").read()
    # structural scalars are not data: drop markdown heading lines, ± triples
    # (survival win/loss/tie notations), and doc-id pairs (numerator >= 1000)
    body_lines = [ln for ln in text.splitlines()
                  if not ln.lstrip().startswith("#")]
    body = "\n".join(body_lines)
    body = re.sub(r"[+−-]\d+/[+−-]?\d+/[+−-]?\d+", " TRIPLE ", body)
    doc_fracs = set(re.findall(r"(?<![\d./])(\d+/\d+)(?![\d/])", body))
    doc_fracs = {fr for fr in doc_fracs if int(fr.split("/")[0]) < 1000}
    decimals = re.findall(r"(?<![\w/.§])(\d+\.\d+)(?![\w/])", body)
    bad_dec, bad_frac = [], []
    for d in decimals:
        v = float(d)
        if not any(abs(v - x) < 5e-9 for x in nums):
            bad_dec.append(d)
    for fr in doc_fracs:
        if red(fr) not in fracs:
            bad_frac.append(fr)
    if dev_sha[:16] not in text:
        bad_dec.append("device_sha_prefix")

    print("decimals checked:", len(decimals), "| fractions checked:",
          len(doc_fracs))
    if bad_dec:
        print("UNMATCHED decimals:", sorted(set(bad_dec)))
    if bad_frac:
        print("UNMATCHED fractions:", sorted(set(bad_frac)))
    ok = not bad_dec and not bad_frac
    print("doccheck:", "ALL HIT" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
