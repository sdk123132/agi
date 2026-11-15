"""One-shot: clone stage20 into stage22, freezing the device/criterion and ADDING
candidate-ledger instrumentation (journal kinds, reason counts, refutations).

Refuses overwrite.  Internal _-prefix helper.
"""
import ast
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage20_strong_contrast.py"
DST = ROOT / "scripts" / "stage22_candidate_ledger.py"

REPS = [
    ("docs/1137 Stage20", "docs/1141 Stage22"),
    ("1137_预注册_Stage20_强形式臂间差异检验_留出是否削弱双侧条件化_",
     "1141_预注册_Stage22_候选提出与回滚计数_区分被回滚与未提出_"),
    ("带2228100.md", "带2230100.md"),
    ("stage20_strong_contrast_2228100_20261113.json",
     "stage22_candidate_ledger_2230100_20261114.json"),
    ("BAND = 2_228_100", "BAND = 2_230_100"),
    ('name = "strong_contrast_stage20"', 'name = "candidate_ledger_stage22"'),
    ("docs/1137", "docs/1141"),
    ('"probe": "stage20_strong_contrast"', '"probe": "stage22_candidate_ledger"'),
    ('"probe": "stage20"', '"probe": "stage22"'),
    ("free mem 11.2GB -> workers<=4",
     "free mem 12.66GB -> workers<=4, affinity 0xFFFF"),
]

# add ledger fields to the per-life return dict
OLD_RET = '''    return {"family": fam, "seed": seed, "mode": mode,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,'''
NEW_RET = '''    jk = {}
    jr = {}
    for e in learner.journal:
        jk[e["kind"]] = jk.get(e["kind"], 0) + 1
        if e["kind"] == "rollback":
            key = str(e.get("reason", ""))[:40]
            jr[key] = jr.get(key, 0) + 1
    n_scored = jk.get("accept", 0) + jk.get("rollback", 0)
    return {"family": fam, "seed": seed, "mode": mode,
            "journal_kinds": jk, "rollback_reasons": jr,
            "n_candidates_scored": n_scored,
            "n_accept": jk.get("accept", 0), "n_rollback": jk.get("rollback", 0),
            "accept_rate": (jk.get("accept", 0) / n_scored) if n_scored else None,
            "n_refutations": len(learner.refutations),
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,'''

# aggregate ledger per arm/family and add verdict per docs/1141 s3
ANCHOR = "    # strong endpoint deltas (docs/1141: the tested endpoint is strong)\n"
LEDGER = '''    # candidate ledger aggregation (docs/1141)
    ledger = {}
    for arm, key in (("self_val", "self"), ("holdout_val", "holdout")):
        rs = [r[key] for r in rows]
        el = [r[key] for r in rows if r[key]["eligible"]]
        sc = sum(r["n_candidates_scored"] for r in rs)
        ac = sum(r["n_accept"] for r in rs)
        rb = sum(r["n_rollback"] for r in rs)
        rf = sum(r["n_refutations"] for r in rs)
        reasons = {}
        for r in rs:
            for k2, v2 in r["rollback_reasons"].items():
                reasons[k2] = reasons.get(k2, 0) + v2
        ledger[arm] = {"n_lives": len(rs), "n_eligible": len(el),
                       "scored_total": sc, "accept_total": ac,
                       "rollback_total": rb, "refutations_total": rf,
                       "accept_rate": (ac / sc) if sc else None,
                       "rollback_reasons": reasons,
                       "by_family": {}}
        for fam in FAMS:
            fr = [r[key] for r in rows if r["family"] == fam]
            fsc = sum(r["n_candidates_scored"] for r in fr)
            fac = sum(r["n_accept"] for r in fr)
            ledger[arm]["by_family"][fam] = {
                "scored": fsc, "accept": fac, "rollback": fsc - fac,
                "refutations": sum(r["n_refutations"] for r in fr),
                "accept_rate": (fac / fsc) if fsc else None}
    s_sc = ledger["self_val"]["scored_total"]
    h_sc = ledger["holdout_val"]["scored_total"]
    s_ar = ledger["self_val"]["accept_rate"]
    h_ar = ledger["holdout_val"]["accept_rate"]
    scored_ratio = (h_sc / s_sc) if s_sc else None
    accept_drop = (s_ar - h_ar) if (s_ar is not None and h_ar is not None) else None
    ledger["contrast"] = {"scored_ratio_holdout_over_self": scored_ratio,
                          "accept_rate_drop": accept_drop}

'''

OLD_V = '''    elif strong_pooled_delta["material"] and strong_pooled_delta["strong_delta"] > 0:
        verdict = "stage20_holdout_weakens_strong"
    elif strong_pooled_delta["material"] and strong_pooled_delta["strong_delta"] < 0:
        verdict = "stage20_holdout_strengthens_strong"
    elif any(strong_deltas[f]["material"] for f in FAMS):
        verdict = "stage20_family_specific_strong_effect"
    else:
        verdict = "stage20_strong_contrast_immaterial"
'''
NEW_V = '''    elif (scored_ratio is not None and scored_ratio >= 0.8
          and accept_drop is not None and accept_drop >= 0.15):
        verdict = "stage22_rollback_dominant"
    elif scored_ratio is not None and scored_ratio < 0.5:
        verdict = "stage22_proposal_starved"
    else:
        verdict = "stage22_mixed_or_intermediate"
'''

PAY_OLD = '''               "tested_endpoint": "strong (docs/1141); weak reported as side evidence",'''
PAY_NEW = '''               "candidate_ledger": ledger,
               "tested_endpoint": "candidate ledger (docs/1141); strong/weak side evidence",
               "ledger_limits": "rollback includes region-conflict rebases; "
                                "pending-but-unscored candidates not countable",'''

PR_OLD = '''    print("STRONG pooled delta:", strong_pooled_delta)'''
PR_NEW = '''    print("LEDGER contrast:", ledger["contrast"])
    for arm in ("self_val", "holdout_val"):
        L = ledger[arm]
        print(f"  {arm}: scored {L['scored_total']} accept {L['accept_total']} "
              f"rollback {L['rollback_total']} accept_rate {L['accept_rate']} "
              f"refutations {L['refutations_total']}")
        print(f"     reasons: {L['rollback_reasons']}")
    print("STRONG pooled delta (side evidence):", strong_pooled_delta)'''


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
    for label, old, new in (("return", OLD_RET, NEW_RET),
                            ("ledger", ANCHOR, LEDGER + ANCHOR),
                            ("verdict", OLD_V, NEW_V),
                            ("payload", PAY_OLD, PAY_NEW),
                            ("print", PR_OLD, PR_NEW)):
        if old not in t:
            print("ABORT missing block:", label)
            return 4
        t = t.replace(old, new, 1)
    DST.write_text(t, encoding="utf-8")
    print("written", DST.name, DST.stat().st_size, "bytes")
    A, B = bodies(SRC.read_text(encoding="utf-8")), bodies(t)
    print("func sets equal:", set(A) == set(B))
    print("differing funcs:", [k for k in sorted(A) if A[k] != B.get(k)])
    for fn in ("classify", "boot_rate", "boot_delta"):
        print(fn, "frozen:", A[fn] == B[fn])
    print("BAND:", re.search(r"BAND = [\d_]+", t).group(0))
    print("LEARN_N:", re.search(r"LEARN_N = \d+", t).group(0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())