"""Build stage24_edge_timeline.py by MECHANICAL copy of stage20_strong_contrast.py.

Frozen (byte-identical, verified by AST function-body comparison):
    LifeAgent.__init__ / act / _feed / learn_step, run_life, classify,
    boot_rate, boot_delta
Only constants (BAND/OUT/PREREG/name) and main() change.  The new statistics are
PURE OBSERVATION: they read append-only Anchor.step lists from the learner after
run_life returns -- no recording code is inserted into the mechanism.
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage20_strong_contrast.py"
DST = ROOT / "scripts" / "stage24_edge_timeline.py"

REPS = [
    ('PREREG = ROOT / "docs" / ("1137_预注册_Stage20_强形式臂间差异检验_留出是否削弱双侧条件化_"\n'
     '                          "带2228100.md")',
     'PREREG = ROOT / "docs" / ("1146_预注册_Stage24_边演化时序_纯观测反例与条件边步位_"\n'
     '                          "直接检验更早加宽_带2232100.md")'),
    ('OUT = ROOT / "results" / "stage20_strong_contrast_2228100_20261113.json"',
     'OUT = ROOT / "results" / "stage24_edge_timeline_2232100_20261113.json"'),
    ('BAND = 2_228_100', 'BAND = 2_232_100'),
    ('    name = "strong_contrast_stage20"', '    name = "edge_timeline_stage24"'),
    ('DELTA_PP = 0.15', 'DELTA_PP = 0.15\nLATE_STEP = 200\nSTEP_TH = 20.0\nB_REL_TH = 0.20\nMIN_PAIRED = 20'),
]

HELPERS = '''

def timeline(learner):
    """PURE OBSERVATION of append-only Anchor.step lists (docs/1146 s1.1).

    Reads nothing but what the frozen mechanism already recorded.  No writes.
    """
    refs = [r.anchor.step for r in learner.refutations if r.anchor is not None]
    edges = []
    for c in learner.chain.claims.values():
        if c.do != ActionType.FORAGE:
            continue
        sup = [a.step for a in c.support if a is not None]
        rr = [a.step for a in c.refutations if a is not None]
        edges.append({"id": c.id, "when": list(c.when),
                      "lo": round(c.then.energy_lo, 3),
                      "hi": round(c.then.energy_hi, 3),
                      "support_n": len(c.support), "ref_n": len(c.refutations),
                      "first_sup_step": min(sup) if sup else None,
                      "last_sup_step": max(sup) if sup else None,
                      "first_ref_step": min(rr) if rr else None,
                      "last_ref_step": max(rr) if rr else None})
    roots = [e for e in edges if not e["when"]]
    conds = [e for e in edges if e["when"]]
    rlast = [e["last_ref_step"] for e in roots if e["last_ref_step"] is not None]
    cfirst = [e["first_sup_step"] for e in conds if e["first_sup_step"] is not None]
    return {"A_root_last_ref_step": max(rlast) if rlast else None,
            "B_late_refs": sum(1 for s in refs if s >= LATE_STEP),
            "C_first_cond_step": min(cfirst) if cfirst else None,
            "D_cond_edges": len(conds),
            "n_refs": len(refs), "n_root_edges": len(roots),
            "root_spans_zero": any(e["lo"] <= TOL < e["hi"] for e in roots),
            "edges": edges}


def endpoint(vals_a, vals_b, th, direction, rel=False):
    """Paired bootstrap on a numeric endpoint; direction +1 means self>holdout."""
    pairs = [(a, b) for a, b in zip(vals_a, vals_b) if a is not None and b is not None]
    if not pairs:
        return {"n_paired": 0, "delta": None, "ci": [None, None], "ok": False}
    fa = [float(a) for a, _ in pairs]
    fb = [float(b) for _, b in pairs]
    d, lo, hi = boot_delta(fa, fb)
    ma = sum(fa) / len(fa)
    mb = sum(fb) / len(fb)
    if direction > 0:
        sig = (lo is not None and lo > 0)
        mag = (d >= th) if not rel else (ma > 0 and d / ma >= th)
    else:
        sig = (hi is not None and hi < 0)
        mag = (d <= -th)
    return {"n_paired": len(pairs), "mean_self": ma, "mean_holdout": mb,
            "delta": d, "ci": [lo, hi], "rel": (d / ma if rel and ma > 0 else None),
            "ok": bool(sig and mag)}
'''

NEW_MAIN = '''def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1146 on disk first"
    t0 = time.time()

    lsc = ChainLearner(vocabulary="full")
    run_life(FAMS[0], HOLDOUT_SEED0, lsc, "holdout")
    sc = run_life(FAMS[0], 0, lsc, "learn")
    dev_ok = sc["validation_len"] > 0 and sc["revise_entries"] > 0
    dev = {"validation_len": sc["validation_len"], "revise_entries": sc["revise_entries"]}
    print("C-device:", dev_ok, dev)
    if not dev_ok:
        OUT.write_text(json.dumps({"probe": "stage24", "prereg": "docs/1146",
                                   "verdict": "device_selfcheck_failed_refused",
                                   "device": dev, "full_run_executed": False},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    leak_total = 0
    rows = []
    per_fam = {}
    for fam in FAMS:
        s_tl = []
        for seed in range(LEARN_N):
            l = ChainLearner(vocabulary="full")
            r = run_life(fam, seed, l, "self")
            s_tl.append((r, timeline(l)))
        ho_anchors = set()
        lho = ChainLearner(vocabulary="full")
        for k in range(HOLDOUT_N):
            r = run_life(fam, HOLDOUT_SEED0 + k, lho, "holdout")
            ho_anchors |= set(r["anchors"])
        ho_tape = list(lho.validation)
        h_tl = []
        for seed in range(LEARN_N):
            l = ChainLearner(vocabulary="full")
            for tr in ho_tape:
                l.observe_validation(tr)
            r = run_life(fam, seed, l, "learn")
            leak_total += len(ho_anchors & set(r["anchors"]))
            h_tl.append((r, timeline(l)))
            rows.append({"family": fam, "seed": seed,
                         "self": {"eligible": s_tl[seed][0]["eligible"],
                                  "steps": s_tl[seed][0]["steps"], **s_tl[seed][1]},
                         "holdout": {"eligible": r["eligible"],
                                     "steps": r["steps"], **h_tl[seed][1]}})
        per_fam[fam] = {"n_learn": LEARN_N, "holdout_transitions": len(ho_tape),
                        "self_eligible": sum(1 for r, _ in s_tl if r["eligible"]),
                        "holdout_eligible": sum(1 for r, _ in h_tl if r["eligible"])}

    def endpoints(rs):
        el = [r for r in rs if r["self"]["eligible"] and r["holdout"]["eligible"]]
        A = endpoint([r["self"]["A_root_last_ref_step"] for r in el],
                     [r["holdout"]["A_root_last_ref_step"] for r in el],
                     STEP_TH, +1)
        B = endpoint([r["self"]["B_late_refs"] for r in el],
                     [r["holdout"]["B_late_refs"] for r in el],
                     B_REL_TH, +1, rel=True)
        C = endpoint([r["self"]["C_first_cond_step"] for r in el],
                     [r["holdout"]["C_first_cond_step"] for r in el],
                     STEP_TH, -1)
        return {"n_eligible_paired": len(el), "A": A, "B": B, "C": C,
                "D_self": sum(r["self"]["D_cond_edges"] for r in el),
                "D_holdout": sum(r["holdout"]["D_cond_edges"] for r in el),
                "refs_self": sum(r["self"]["n_refs"] for r in el),
                "refs_holdout": sum(r["holdout"]["n_refs"] for r in el),
                "root_span_self": sum(1 for r in el if r["self"]["root_spans_zero"]),
                "root_span_holdout": sum(1 for r in el if r["holdout"]["root_spans_zero"])}

    pooled = endpoints(rows)
    by_fam = {f: endpoints([r for r in rows if r["family"] == f]) for f in FAMS}

    c0_bad = []
    for seed in range(5):
        l1 = ChainLearner(vocabulary="full")
        a = run_life(FAMS[0], seed, l1, "self", probe=True)
        l2 = ChainLearner(vocabulary="full")
        b = run_life(FAMS[0], seed, l2, "self", probe=False)
        if (a["alive"], a["steps"]) != (b["alive"], b["steps"]):
            c0_bad.append(seed)
    zbad = []
    for seed in range(5):
        l1 = ChainLearner(vocabulary="full")
        r1 = run_life(FAMS[0], seed, l1, "self")
        l2 = ChainLearner(vocabulary="full")
        r2 = run_life(FAMS[0], seed, l2, "self")
        if (r1["alive"], r1["steps"], r1["edges"]) != (r2["alive"], r2["steps"], r2["edges"]):
            zbad.append(seed)

    c2 = pooled["n_eligible_paired"] > 0
    gates = {"C_device": {"pass": dev_ok, **dev},
             "C_leak": {"pass": leak_total == 0, "leak_total": leak_total},
             "C0_noninvasive": {"pass": not c0_bad, "bad": c0_bad},
             "C2_eligible": {"pass": c2},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    A, B, C = pooled["A"], pooled["B"], pooled["C"]
    enough = max(A["n_paired"], B["n_paired"]) >= MIN_PAIRED
    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif leak_total:
        verdict = "holdout_leak_refuted"
    elif c0_bad:
        verdict = "probe_invasive_refuted"
    elif not c2:
        verdict = "no_eligible_lives_zero_information"
    elif not enough:
        verdict = "insufficient_paired_lives"
    elif A["ok"] and B["ok"]:
        verdict = "stage24_early_widen_supported"
    elif A["ok"] or B["ok"]:
        verdict = "stage24_partial_widen_evidence"
    elif C["ok"]:
        verdict = "stage24_late_split_only"
    else:
        verdict = "stage24_widen_hypothesis_not_supported"

    payload = {"probe": "stage24_edge_timeline", "prereg": "docs/1146",
               "verdict": verdict, "verdict_tree": "docs/1146 s3 first match frozen",
               "band": BAND, "stride": STRIDE, "learn_n": LEARN_N,
               "holdout_n": HOLDOUT_N, "n_boot": N_BOOT,
               "late_step": LATE_STEP, "step_threshold": STEP_TH,
               "b_rel_threshold": B_REL_TH, "min_paired": MIN_PAIRED,
               "src_modified": False, "device_modified": False,
               "mechanism_frozen": "LifeAgent/run_life/classify/boot_* byte-identical "
                                   "to stage20 (AST verified by _mk_stage24.py)",
               "observation": "pure read of append-only Anchor.step lists; no "
                              "recording code inserted into the mechanism",
               "endpoint_A": "max last_ref_step over unconditional FORAGE edges "
                             "(PROXY for early widening, not the widening step itself)",
               "endpoint_B": "count of refutations at step >= 200",
               "endpoint_C": "min first_sup_step over conditional edges",
               "endpoint_D": "conditional edge count (consistency check only)",
               "resource": "free mem 12.1GB -> workers<=4, single sequential process, "
                           "BelowNormal, ProcessorAffinity=0xFFFF (first 16 LPs)",
               "declared_cost": "holdout sample shared across learn lives (arm-H CI "
                                "may be narrow; unresolved for 7 rounds); single band; "
                                "A is a proxy; predicate separability still untested",
               "gates": gates, "per_family_meta": per_fam,
               "pooled": pooled, "by_family": by_fam, "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("C-leak:", leak_total == 0, "C0:", not c0_bad, "C2:", c2, "zero:", not zbad)
    print("eligible paired:", pooled["n_eligible_paired"])
    for k in ("A", "B", "C"):
        print(f"  {k}:", pooled[k])
    print("  D self/holdout:", pooled["D_self"], pooled["D_holdout"],
          "refs:", pooled["refs_self"], pooled["refs_holdout"],
          "root_span:", pooled["root_span_self"], pooled["root_span_holdout"])
    for f, e in by_fam.items():
        print(f"  {f}: A_ok={e['A']['ok']} B_ok={e['B']['ok']} C_ok={e['C']['ok']} "
              f"A={e['A']['delta']} B={e['B']['delta']} C={e['C']['delta']}")
    print("\\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0
'''


def bodies(text):
    tree = ast.parse(text)
    lines = text.splitlines()
    out = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            out[node.name] = "\n".join(lines[node.lineno - 1:node.end_lineno])
    return out


def main():
    src = SRC.read_text(encoding="utf-8")
    new = src
    for old, rep in REPS:
        if new.count(old) != 1:
            print(f"ABORT: anchor count={new.count(old)} for {old[:60]!r}")
            return 2
        new = new.replace(old, rep)
    head = new[:new.index("def main():")]
    new = head.rstrip() + HELPERS + "\n\n" + NEW_MAIN + '''

if __name__ == "__main__":
    raise SystemExit(main())
'''
    FROZEN = ["__init__", "act", "_feed", "learn_step", "run_life", "classify",
              "boot_rate", "boot_delta"]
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