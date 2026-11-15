"""Build stage28b_survival_replicate.py from stage28_veto_rewired.py.

docs/1166: independent-band replication of the Stage28 survival gain.
PURE replication -- the ONLY change is the seed band (plus verdict wording).

Frozen byte-identical (AST): __init__, reset, act, learn_step, boot_ci,
run_life, run_cert_ref.  Only main()'s verdict block and constants change.
The C-device gate keeps the 1165 multi-seed fix (single-life floor bug).
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage28_veto_rewired.py"
DST = ROOT / "scripts" / "stage28b_survival_replicate.py"

REPS = [
    ('PREREG = ROOT / "docs" / ("1164_预注册_Stage28_修复接线重检决策层死锁_1112惰性实为装置缺陷_"\n'
     '                          "三条件正交_带2242100.md")',
     'PREREG = ROOT / "docs" / ("1166_预注册_Stage28b_决策层存活增益独立带复现_机制严格冻结只换带_"\n'
     '                          "带2244100.md")'),
    ('OUT = ROOT / "results" / "stage28_veto_rewired_v2_2242100_20261114.json"',
     'OUT = ROOT / "results" / "stage28b_survival_replicate_2244100_20261114.json"'),
    ('BAND = 2_242_100', 'BAND = 2_244_100'),
    ('    name = "veto_rewired_stage28"', '    name = "survival_replicate_stage28b"'),
]

# Only the verdict block + payload identity differ from stage28's main().
OLD_VERDICT = '''    if c0_bad:
        verdict = "default_branch_drift_refused"
    elif not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif probe_bad:
        verdict = "probe_invasive_refused"
    elif a_veto != 0:
        verdict = "orig_reproduction_failed_refused"
    elif bc_veto > 0 and bc_empty > 0:
        verdict = "stage28_inertness_was_device_defect"
    elif bc_rev > 0:
        verdict = "stage28_deadlock_survives_repair"
    else:
        verdict = "stage28_inconclusive_mechanism"
'''

NEW_VERDICT = '''    # PRIMARY endpoint (docs/1166 s2): sparse_8 C_wired_probe survival diff,
    # threshold >=5pp AND CI lower bound >0 -- SAME criterion as docs/1165.
    HEAD_FAM = FAMS[0]
    prim = per_fam[HEAD_FAM]["C_wired_probe"]
    plo, phi = prim["diff_ci"]
    ppp = prim["diff_pp"]
    mech_rep = bc_veto > 0 and bc_empty > 0

    if c0_bad:
        verdict = "default_branch_drift_refused"
    elif not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif probe_bad:
        verdict = "probe_invasive_refused"
    elif a_veto != 0:
        verdict = "orig_reproduction_failed_refused"
    elif plo > 0 and ppp >= 5.0:
        verdict = "stage28b_replicated_survival_gain"
    elif phi < 0 and ppp <= -5.0:
        verdict = "stage28b_direction_reversed"
    elif plo > 0:
        verdict = "stage28b_gain_significant_but_small"
    elif mech_rep:
        verdict = "stage28b_mechanism_replicated_gain_unconfirmed"
    else:
        verdict = "stage28b_not_replicated"
'''

OLD_PAYLOAD_HEAD = '''    payload = {"probe": "stage28_veto_rewired", "prereg": "docs/1164",
               "verdict": verdict, "verdict_tree": "docs/1164 s2 first match frozen",'''
NEW_PAYLOAD_HEAD = '''    payload = {"probe": "stage28b_survival_replicate", "prereg": "docs/1166",
               "verdict": verdict, "verdict_tree": "docs/1166 s2 first match frozen",
               "first_band": 2242100,
               "primary_endpoint": {"family": HEAD_FAM, "arm": "C_wired_probe",
                                    "diff_pp": ppp, "ci_pp": [plo * 100, phi * 100],
                                    "threshold": ">=5pp AND CI lower bound >0 (same as docs/1165)"},
               "mechanism_replicated": mech_rep,
               "replication_note": "PURE replication: only the seed band changed; "
                                   "__init__/reset/act/learn_step/boot_ci/run_life/"
                                   "run_cert_ref byte-identical to stage28 (AST verified)",'''

REPS2 = [(OLD_VERDICT, NEW_VERDICT), (OLD_PAYLOAD_HEAD, NEW_PAYLOAD_HEAD)]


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
    FROZEN = ["__init__", "reset", "act", "learn_step", "boot_ci", "run_life", "run_cert_ref"]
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