"""docs/1053 doccheck: every decimal in the result doc must be traceable to a
kb1052_* artifact (or the cited docs/1051 band3 reference artifacts), and the
frozen verdict word / gate states / integer claims must match too.

New script; no existing script or product is modified.
usage: .venv/Scripts/python.exe scripts/kb1052_doccheck.py
"""
from __future__ import annotations

import io
import json
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
DOC = os.path.join(ROOT, "docs",
                   "1053_结果_KB阈值穷举_两族ΔΔ正2.33与2.20pp_安静世界9000逐位零代价_判词single_band_硬地板族依赖.md")
PRODUCTS = ["kb1052_c0.json", "kb1052_static.json", "kb1052_quiet.json",
            "kb1052_drift.json", "kb1052_main.json", "kb1052_judgement.json",
            "kb1052_detail.json", "kb1052_firelabel.json", "kb1052_derived.json",
            "cap1051_bprobe.json", "cap1051_feasibility.json"]
VERSION_TOKENS = ["v0.16", "v0.15", "v0.14", "v0.11"]


def collect(obj, out):
    if isinstance(obj, dict):
        for v in obj.values():
            collect(v, out)
    elif isinstance(obj, list):
        for v in obj:
            collect(v, out)
    elif isinstance(obj, bool):
        pass
    elif isinstance(obj, (int, float)):
        f = float(obj)
        for nd in (1, 2, 4, 6):
            out.add(round(f, nd))
        for mult, nd in ((100, 1), (100, 2), (100, 4)):
            out.add(round(f * mult, nd))
    elif isinstance(obj, str):
        if re.fullmatch(r"-?\d+(\.\d+)?(e-?\d+)?", obj):
            collect(float(obj), out)


def main() -> int:
    allowed = set()
    loaded = {}
    for name in PRODUCTS:
        p = os.path.join(RES, name)
        if not os.path.exists(p):
            print("MISSING product", name)
            return 1
        loaded[name] = json.load(open(p, encoding="utf-8"))
        collect(loaded[name], allowed)

    text = open(DOC, encoding="utf-8").read()
    # strip version tokens and section refs so they are not read as measurements
    scan = text
    for v in VERSION_TOKENS:
        scan = scan.replace(v, "VTOK")
    scan = re.sub(r"§\d+(\.\d+)?", "SECREF", scan)
    scan = re.sub(r"docs/\d+", "DOCREF", scan)
    scan = re.sub(r"\b20\d\d-\d\d-\d\d\b", "DATE", scan)
    scan = re.sub(r"[0-9a-f]{8,}", "HASH", scan)
    scan = re.sub(r"\b1052\b|\b1053\b|\b1051\b|\b1050\b|\b1049\b|\b1048\b|\b1047\b|\b1045\b|\b1046\b|\b848\b|\b850\b", "DOCNUM", scan)

    decs = re.findall(r"\d+\.\d+", scan)
    misses = []
    for d in decs:
        if round(float(d), 6) not in allowed:
            misses.append(d)
    uniq_miss = sorted(set(misses), key=float)
    print(f"decimals scanned: {len(decs)} (unique {len(set(decs))})")
    print(f"unmatched: {len(misses)} occurrences, {len(uniq_miss)} unique")
    if uniq_miss:
        for d in uniq_miss:
            ctx = [ln.strip()[:150] for ln in text.splitlines() if d in ln][:2]
            print(f"  MISS {d}: {ctx}")

    # ---- frozen word / gate / integer assertions -----------------------------
    jud = loaded["kb1052_judgement.json"]
    main_ = loaded["kb1052_main.json"]
    c0 = loaded["kb1052_c0.json"]
    der = loaded["kb1052_derived.json"]
    fl = loaded["kb1052_firelabel.json"]
    checks = []

    def ck(name, cond, detail=""):
        checks.append({"name": name, "pass": bool(cond), "detail": detail})

    ck("verdict word in doc", jud["verdict"] in text, jud["verdict"])
    ck("verdict is the frozen tree word",
       jud["verdict"] == "kb1_positive_single_band_replication_required")
    ck("single_band cap stated", "single_band_replication_required" in text)
    ck("no establishment claim", "不产生任何「确立」级结论" in text)
    ck("Q1 green", jud["gates"]["Q1_b_driven_zero"] is True)
    ck("Q2 green", jud["gates"]["Q2_quiet_budget"] is True)
    ck("Q3 green", jud["gates"]["Q3_c0"] is True)
    ck("Q4 green", jud["gates"]["Q4_static_b_driven_zero"] is True)
    ck("zero drift green", main_["zero_drift"]["pass"] and main_["zero_drift"]["mismatch"] == 0)
    ck("leak green", main_["leak_check"]["pass"])
    ck("C0a 704/704", c0["gates"]["C0a_bitexact"]["n"] == 704
       and c0["gates"]["C0a_bitexact"]["mismatch"] == 0)
    ck("C0b 704/704", c0["gates"]["C0b_bitexact"]["n"] == 704
       and c0["gates"]["C0b_bitexact"]["mismatch"] == 0)
    ck("C0 no new band", c0["new_band_consumed"] == 0)
    ck("main n=27000", main_["n_lives"] == 27000)
    ck("quiet identity 9000/9000", der["quiet_bitwise_identity"]["identical"] == 9000
       and der["quiet_bitwise_identity"]["mismatch"] == 0)
    ck("phase0 fires absent", der["fire_phase"]["n_fires_phase0"] == 0)
    ck("firelabel self-proof", fl["self_proof_kb3"]["pass"]
       and fl["self_proof_kb3"]["mismatch"] == 0)
    ck("detail observer bit-exact",
       loaded["kb1052_detail.json"]["observer_bit_exact"]["pass"])
    ck("both CI lower > 0", all(v > 0 for v in jud["ci95_lower_pp"].values()),
       json.dumps(jud["ci95_lower_pp"]))
    ck("kb2 CI contains 0 both families",
       all(jud["endpoint_paired_mcnemar"][f]["kb2_vs_kb3"]["ci95_pp"][0] <= 0
           <= jud["endpoint_paired_mcnemar"][f]["kb2_vs_kb3"]["ci95_pp"][1]
           for f in jud["endpoint_paired_mcnemar"]))
    ck("defect disclosed in doc", "b_satisfied" in text and "TRIG_K" in text)
    ck("hard rule 4 respected (originals untouched)",
       "原产物" in text and "字节未动" in text)
    ck("prereg expectation error disclosed", "预期写错" in text)
    ck("band consumed matches", main_["consumed_seed_blocks"] ==
       ["5400000-5401499", "5401500-5402999", "5403000-5404499", "5404500-5404699"])
    ck("device sha cited", main_["device_sha"][:8] in text)
    ck("no adoption claim", "不采纳" in text and "D-2026-11-12-04" in text)
    ck("workers<=6 disclosed", "workers=6" in text and "AC922 未调用" in text)

    bad = [c for c in checks if not c["pass"]]
    print(f"\nassertions: {len(checks) - len(bad)}/{len(checks)} pass")
    for c in bad:
        print("  FAIL", c["name"], c["detail"])
    ok = not uniq_miss and not bad
    print("\nDOCCHECK:", "PASS" if ok else "RED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())