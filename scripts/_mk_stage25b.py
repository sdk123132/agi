"""Build stage25b_dose_replicate.py from stage25_validation_dose.py.

docs/1174: independent-band replication of the two single-band readings from
Stage25 -- the validation-set SIZE effect and the short6 saturation at 150.
PURE replication: only the seed band changes (plus the verdict block).

Frozen byte-identical (AST): __init__, act, _feed, learn_step, run_life,
classify, boot_rate, boot_delta, summarize, endpoint.

Verdict tree now includes BOTH directions, a no-difference branch and a floor
warning -- the lesson from four earlier criterion-design defects.
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage25_validation_dose.py"
DST = ROOT / "scripts" / "stage25b_dose_replicate.py"

REPS = [
    ('PREREG = ROOT / "docs" / ("1151_预注册_Stage25_评分集规模剂量实验_四条件正交拆来源与规模_"\n'
     '                          "检验绝对计数口径_带2234100.md")',
     'PREREG = ROOT / "docs" / ("1174_预注册_Stage25b_规模效应与饱和独立带复现_判词含双向与无差异_"\n'
     '                          "机制冻结_带2250100.md")'),
    ('OUT = ROOT / "results" / "stage25_validation_dose_2234100_20261114.json"',
     'OUT = ROOT / "results" / "stage25b_dose_replicate_2250100_20261114.json"'),
    ('BAND = 2_234_100', 'BAND = 2_250_100'),
    ('    name = "validation_dose_stage25"', '    name = "dose_replicate_stage25b"'),
]

OLD_VERDICT = '''    def size_ok(blk):
        return blk["D"]["ok"] and blk["D"]["delta"] is not None and blk["D"]["delta"] > 0

    s_ok = size_ok(pooled["size_within_S"])
    h_ok = size_ok(pooled["size_within_H"])
    src_ok = any(pooled[k]["D"]["ok"] or pooled[k]["strong"]["ok"]
                 for k in ("source_at_150", "source_at_600"))
'''

NEW_VERDICT = '''    # docs/1174 s2: BOTH directions + no-difference + floor.
    # First-band direction was delta<0 (small validation set -> FEWER cond edges).
    def sig(blk):
        e = blk["D"]
        return bool(e["ok"])

    def same_dir(blk):
        e = blk["D"]
        return e["delta"] is not None and e["delta"] < 0

    def opp_dir(blk):
        e = blk["D"]
        return e["delta"] is not None and e["delta"] > 0

    S_blk, H_blk = pooled["size_within_S"], pooled["size_within_H"]
    s_sig, h_sig = sig(S_blk), sig(H_blk)
    s_same, h_same = same_dir(S_blk), same_dir(H_blk)
    s_opp, h_opp = opp_dir(S_blk), opp_dir(H_blk)

    # saturation: identical final chains between H150 and H600, per family
    sat = {}
    for fam in FAMS:
        fr = [r for r in rows if r["family"] == fam
              and all(r[c]["eligible"] for c in CONDS)]
        same = sum(1 for r in fr
                   if (r["H150"]["D_cond_edges"], r["H150"]["n_edges"], r["H150"]["strong"])
                   == (r["H600"]["D_cond_edges"], r["H600"]["n_edges"], r["H600"]["strong"]))
        floor = any(sum(1 for r in fr if r[c]["D_cond_edges"] == 0) > 0.8 * len(fr)
                    for c in ("H150", "H600")) if fr else False
        frac = (same / len(fr)) if fr else None
        tag = ("floor_warning" if floor else
               "saturation_replicated" if frac is not None and frac >= 0.8 else
               "saturation_not_replicated" if frac is not None and frac <= 0.2 else
               "saturation_partial")
        sat[fam] = {"n_paired": len(fr), "n_identical": same, "frac": frac,
                    "floor": floor, "tag": tag}
'''

OLD_TREE = '''    elif s_ok and h_ok:
        verdict = "stage25_size_effect_confirmed_both_sources"
    elif s_ok or h_ok:
        verdict = "stage25_size_effect_source_dependent"
    elif src_ok:
        verdict = "stage25_source_effect_only"
    else:
        verdict = "stage25_neither_size_nor_source"
'''

NEW_TREE = '''    elif (s_sig and s_same) and (h_sig and h_same):
        verdict = "stage25b_size_effect_replicated"
    elif (s_sig and s_same) or (h_sig and h_same):
        verdict = "stage25b_size_effect_partial"
    elif (s_sig and s_opp) or (h_sig and h_opp):
        verdict = "stage25b_size_effect_reversed"
    elif not s_sig and not h_sig:
        verdict = "stage25b_size_effect_not_replicated"
    else:
        verdict = "stage25b_size_effect_small_or_mixed"
'''

OLD_PAY = '''    payload = {"probe": "stage25_validation_dose", "prereg": "docs/1151",
               "verdict": verdict, "verdict_tree": "docs/1151 s2 first match frozen",'''
NEW_PAY = '''    payload = {"probe": "stage25b_dose_replicate", "prereg": "docs/1174",
               "verdict": verdict, "verdict_tree": "docs/1174 s2 first match frozen",
               "first_band": 2234100,
               "replication_note": "PURE replication: only the seed band changed; "
                                   "10 mechanism functions byte-identical to stage25 "
                                   "(AST verified by _mk_stage25b.py)",
               "first_band_readings": {"size_within_S_rel": -0.430,
                                       "size_within_H_rel": -0.194,
                                       "short6_saturation": "19/19 identical",
                                       "sparse8_saturation": "1/14 identical"},
               "verdict_design": "BOTH directions + no-difference + floor warning "
                                 "(lesson from four earlier criterion defects)",
               "saturation": sat,'''

REPS2 = [(OLD_VERDICT, NEW_VERDICT), (OLD_TREE, NEW_TREE), (OLD_PAY, NEW_PAY)]


def bodies(text):
    tree = ast.parse(text)
    lines = text.splitlines()
    return {n.name: "\n".join(lines[n.lineno - 1:n.end_lineno])
            for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}


def main():
    src = SRC.read_text(encoding="utf-8")
    new = src
    for old, rep in REPS + REPS2:
        if new.count(old) != 1:
            print(f"ABORT: anchor count={new.count(old)} for {old[:60]!r}")
            return 2
        new = new.replace(old, rep)
    FROZEN = ["__init__", "act", "_feed", "learn_step", "run_life", "classify",
              "boot_rate", "boot_delta", "summarize", "endpoint"]
    b_old, b_new = bodies(src), bodies(new)
    bad = [f for f in FROZEN if b_old.get(f) != b_new.get(f)]
    if bad:
        print("ABORT: frozen function bodies differ:", bad)
        return 3
    DST.write_text(new, encoding="utf-8")
    print("OK frozen byte-identical:", ", ".join(FROZEN))
    print("wrote", DST.name, "lines", len(new.splitlines()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())