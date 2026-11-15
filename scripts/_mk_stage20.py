"""One-shot: clone stage19 into stage20, changing ONLY (a) band/paths/prereg,
(b) LEARN_N 20 -> 30, (c) the verdict endpoint weak -> strong.

Device, criterion definitions (classify), bootstrap helpers and run_life stay
byte-frozen.  Refuses overwrite.  Internal _-prefix helper.
"""
import ast
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage19_polarity_neutral.py"
DST = ROOT / "scripts" / "stage20_strong_contrast.py"

REPS = [
    ("docs/1133 Stage19", "docs/1137 Stage20"),
    ("1133_预注册_Stage19_极性中立判据强弱两级_作用域固定perlife_",
     "1137_预注册_Stage20_强形式臂间差异检验_留出是否削弱双侧条件化_"),
    ("单变量验证来源_带2220100.md", "带2228100.md"),
    ("stage19_polarity_neutral_2220100_20261113.json",
     "stage20_strong_contrast_2228100_20261113.json"),
    ("BAND = 2_220_100", "BAND = 2_228_100"),
    ("LEARN_N = 20", "LEARN_N = 30"),
    ('name = "polarity_stage19"', 'name = "strong_contrast_stage20"'),
    ("docs/1133", "docs/1137"),
    ('"probe": "stage19_polarity_neutral"', '"probe": "stage20_strong_contrast"'),
    ('"probe": "stage19"', '"probe": "stage20"'),
    ("free mem 5.35GB -> workers<=2", "free mem 11.2GB -> workers<=4"),
]

# verdict block: switch endpoint from weak to strong, per docs/1137 s3
OLD_VERDICT = '''    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif leak_total:
        verdict = "holdout_leak_refuted"
    elif c0_bad:
        verdict = "probe_invasive_refuted"
    elif not c2:
        verdict = "no_eligible_lives_zero_information"
    elif pooled_delta["material"] or any(deltas[f]["material"] for f in FAMS):
        verdict = "stage19_validation_source_matters"
    elif all(pooled[a]["weak_rate"] is not None and pooled[a]["weak_rate"] >= 0.5
             and pooled[a]["weak_ci"][0] > 0 for a in pooled):
        verdict = "stage19_source_immaterial_weak_holds"
    else:
        verdict = "stage19_source_immaterial_weak_thin"
'''

NEW_VERDICT = '''    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif leak_total:
        verdict = "holdout_leak_refuted"
    elif c0_bad:
        verdict = "probe_invasive_refuted"
    elif not c2:
        verdict = "no_eligible_lives_zero_information"
    elif strong_pooled_delta["material"] and strong_pooled_delta["strong_delta"] > 0:
        verdict = "stage20_holdout_weakens_strong"
    elif strong_pooled_delta["material"] and strong_pooled_delta["strong_delta"] < 0:
        verdict = "stage20_holdout_strengthens_strong"
    elif any(strong_deltas[f]["material"] for f in FAMS):
        verdict = "stage20_family_specific_strong_effect"
    else:
        verdict = "stage20_strong_contrast_immaterial"
'''

# insert strong delta computation right before the C0 block
ANCHOR = "    # C0 probe non-invasive\n"
STRONG_CALC = '''    # strong endpoint deltas (docs/1137: the tested endpoint is strong)
    strong_deltas = {}
    for fam in FAMS:
        fr = [r for r in rows if r["family"] == fam and r["self"]["eligible"]
              and r["holdout"]["eligible"]]
        ss = [1 if classify(r["self"]["edges"])[1] else 0 for r in fr]
        sh = [1 if classify(r["holdout"]["edges"])[1] else 0 for r in fr]
        d, lo, hi = boot_delta(ss, sh)
        strong_deltas[fam] = {"n_paired": len(fr), "strong_delta": d,
                              "strong_ci": [lo, hi],
                              "material": bool(d is not None and abs(d) >= DELTA_PP
                                               and (lo > 0 or hi < 0))}
    sp = [r for r in rows if r["self"]["eligible"] and r["holdout"]["eligible"]]
    ss = [1 if classify(r["self"]["edges"])[1] else 0 for r in sp]
    sh = [1 if classify(r["holdout"]["edges"])[1] else 0 for r in sp]
    sd, slo, shi = boot_delta(ss, sh)
    strong_pooled_delta = {"n_paired": len(sp), "strong_delta": sd,
                           "strong_ci": [slo, shi],
                           "material": bool(sd is not None and abs(sd) >= DELTA_PP
                                            and (slo > 0 or shi < 0))}

'''

PAYLOAD_OLD = '''               "pooled": pooled, "deltas_by_family": deltas,
               "pooled_delta": pooled_delta, "rows": rows,'''
PAYLOAD_NEW = '''               "pooled": pooled, "deltas_by_family": deltas,
               "pooled_delta": pooled_delta,
               "strong_deltas_by_family": strong_deltas,
               "strong_pooled_delta": strong_pooled_delta,
               "tested_endpoint": "strong (docs/1137); weak reported as side evidence",
               "learn_n_note": "30 per family (vs 20 in stage19/19b) for resolution",
               "rows": rows,'''

PRINT_OLD = '''    print("pooled weak delta:", pooled_delta)'''
PRINT_NEW = '''    print("pooled weak delta (side evidence):", pooled_delta)
    print("STRONG pooled delta:", strong_pooled_delta)
    for fam, d in strong_deltas.items():
        print(f"  strong {fam}: {d}")'''


def bodies(t):
    tree = ast.parse(t)
    lines = t.splitlines()
    return {n.name: "\n".join(lines[n.lineno - 1:n.end_lineno])
            for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}


def main():
    if DST.exists():
        print("REFUSING to overwrite", DST)
        return 2
    t = SRC.read_text(encoding="utf-8")
    for a, b in REPS:
        if a not in t:
            print("ABORT missing anchor:", a[:60])
            return 3
        t = t.replace(a, b)
    for label, old, new in (("verdict", OLD_VERDICT, NEW_VERDICT),
                            ("strong_calc", ANCHOR, STRONG_CALC + ANCHOR),
                            ("payload", PAYLOAD_OLD, PAYLOAD_NEW),
                            ("print", PRINT_OLD, PRINT_NEW)):
        if old not in t:
            print("ABORT missing block:", label)
            return 4
        t = t.replace(old, new, 1)
    DST.write_text(t, encoding="utf-8")
    print("written", DST.name, DST.stat().st_size, "bytes")
    A, B = bodies(SRC.read_text(encoding="utf-8")), bodies(t)
    print("func sets equal:", set(A) == set(B))
    print("differing funcs:", [k for k in sorted(A) if A[k] != B.get(k)])
    for fn in ("classify", "boot_rate", "boot_delta", "run_life"):
        print(fn, "frozen:", A[fn] == B[fn])
    print("LEARN_N:", re.search(r"LEARN_N = \d+", t).group(0))
    print("BAND:", re.search(r"BAND = [\d_]+", t).group(0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())