"""Build stage32b_disposal_replicate.py from stage32_selective_invalidation.py.

docs/1188: independent-band replication of the two single-band NEGATIVE results
(Stage31 full-reset harm, Stage32 selective-invalidation harm).  Closing a route
on a single-band negative is the same discipline error as claiming success on a
single-band positive, so replicate first.

PURE replication: only the seed band changes (plus the verdict block).
Frozen byte-identical (AST): act, _feed, learn_step, classify, boot_rate,
boot_delta, endpoint, note_contradictions, invalidate_stale,
maybe_endogenous_reset.  No parameter is tuned.
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage32_selective_invalidation.py"
DST = ROOT / "scripts" / "stage32b_disposal_replicate.py"

REPS = [
    ('PREREG = ROOT / "docs" / ("1186_预注册_Stage32_局部重估只作废支持全过期的边_对照全链清空_"\n'
     '                          "带2254100.md")',
     'PREREG = ROOT / "docs" / ("1188_预注册_Stage32b_处置有害独立带复现_关闭路线前的硬规则3要求_"\n'
     '                          "机制冻结_带2256100.md")'),
    ('OUT = ROOT / "results" / "stage32_selective_invalidation_2254100_20261114.json"',
     'OUT = ROOT / "results" / "stage32b_disposal_replicate_2256100_20261114.json"'),
    ('BAND = 2_254_100', 'BAND = 2_256_100'),
    ('    name = "selective_invalidation_stage32"', '    name = "disposal_replicate_stage32b"'),
]

OLD_VERDICT = '''    trig = pooled["C_selective"]["n_trigger_total"]
    inval = pooled["C_selective"]["n_invalidated_total"]
    def better(k):
        d, s = pooled[k + "_D"], pooled[k + "_strong"]
        return (d["ok"] and d["delta"] > 0) or (s["ok"] and s["delta"] > 0)
    def worse(k):
        d, s = pooled[k + "_D"], pooled[k + "_strong"]
        return (d["ok"] and d["delta"] < 0) or (s["ok"] and s["delta"] < 0)
'''

NEW_VERDICT = '''    trig = pooled["C_selective"]["n_trigger_total"]
    inval = pooled["C_selective"]["n_invalidated_total"]
    def better(k):
        d, s = pooled[k + "_D"], pooled[k + "_strong"]
        return (d["ok"] and d["delta"] > 0) or (s["ok"] and s["delta"] > 0)
    def worse(k):
        d, s = pooled[k + "_D"], pooled[k + "_strong"]
        return (d["ok"] and d["delta"] < 0) or (s["ok"] and s["delta"] < 0)

    # docs/1188 s2: E1 = B_fullreset - A ; E2 = C_selective - A
    def sig_any(k):
        d, s = pooled[k + "_D"], pooled[k + "_strong"]
        return bool(d["ok"] or s["ok"])
    e1_harm, e2_harm = worse("B_minus_A"), worse("C_minus_A")
    e1_pos, e2_pos = better("B_minus_A"), better("C_minus_A")
    e1_sig, e2_sig = sig_any("B_minus_A"), sig_any("C_minus_A")
'''

OLD_TREE = '''    elif trig == 0:
        verdict = "trigger_never_fired"
    elif inval == 0:
        verdict = "no_stale_edges_found"
    elif better("C_minus_B"):
        verdict = "stage32_selective_beats_fullreset"
    elif better("C_minus_A"):
        verdict = "stage32_selective_beats_noreset"
    elif worse("C_minus_A"):
        verdict = "stage32_selective_still_harms"
    else:
        verdict = "stage32_no_difference"
'''

NEW_TREE = '''    elif e1_harm and e2_harm:
        verdict = "stage32b_disposal_harm_replicated"
    elif e1_harm or e2_harm:
        verdict = "stage32b_partial_harm_replicated"
    elif e1_pos or e2_pos:
        verdict = "stage32b_direction_reversed"
    elif not e1_sig and not e2_sig:
        verdict = "stage32b_harm_not_replicated"
    else:
        verdict = "stage32b_mixed_or_small"
'''

OLD_PAY = '''    payload = {"probe": "stage32_selective_invalidation", "prereg": "docs/1186",
               "verdict": verdict, "verdict_tree": "docs/1186 s2 first match frozen",'''
NEW_PAY = '''    payload = {"probe": "stage32b_disposal_replicate", "prereg": "docs/1188",
               "verdict": verdict, "verdict_tree": "docs/1188 s2 first match frozen",
               "first_band": 2254100,
               "replication_note": "PURE replication: only the seed band changed; "
                                   "10 mechanism functions byte-identical to stage32 "
                                   "(AST verified); NO parameter tuned",
               "why": "closing a route on a SINGLE-BAND negative is the same discipline "
                      "error as claiming success on a single-band positive (hard rule 3)",
               "endpoints": {"E1": "B_fullreset - A_noreset (Stage31 claim)",
                             "E2": "C_selective - A_noreset (Stage32 claim)"},
               "first_band_readings": {"E1_D": -4.875, "E2_D": -4.34375,
                                       "E1_strong_pp": -59.375, "E2_strong_pp": -43.75},
               "replication_flags": {"E1_harm": e1_harm, "E2_harm": e2_harm,
                                     "E1_positive": e1_pos, "E2_positive": e2_pos,
                                     "E1_significant": e1_sig, "E2_significant": e2_sig},'''

OLD_EXTRA = '''        for name, a, b in (("C_minus_B", "C_selective", "B_fullreset"),
                           ("C_minus_A", "C_selective", "A_noreset"),
                           ("D_minus_C", "D_oracle_selective", "C_selective")):'''
NEW_EXTRA = '''        for name, a, b in (("C_minus_B", "C_selective", "B_fullreset"),
                           ("C_minus_A", "C_selective", "A_noreset"),
                           ("B_minus_A", "B_fullreset", "A_noreset"),
                           ("D_minus_C", "D_oracle_selective", "C_selective")):'''

REPS2 = [(OLD_EXTRA, NEW_EXTRA), (OLD_VERDICT, NEW_VERDICT),
         (OLD_TREE, NEW_TREE), (OLD_PAY, NEW_PAY)]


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
    FROZEN = ["act", "_feed", "learn_step", "classify", "boot_rate", "boot_delta",
              "endpoint", "note_contradictions", "invalidate_stale",
              "maybe_endogenous_reset"]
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