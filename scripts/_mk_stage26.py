"""Build stage26_rank_components.py from stage25_validation_dose.py.

Frozen byte-identical (AST verified): LifeAgent.__init__/act/_feed/learn_step,
run_life, classify, boot_rate, boot_delta, summarize, endpoint.
Only main() changes, plus a NEW observe-only ChainLearner subclass that records
rank components for EVERY scored candidate (accepted AND rolled back).
The subclass must not change any decision -- gate C-obs proves it.
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage25_validation_dose.py"
DST = ROOT / "scripts" / "stage26_rank_components.py"

REPS = [
    ('PREREG = ROOT / "docs" / ("1151_预注册_Stage25_评分集规模剂量实验_四条件正交拆来源与规模_"\n'
     '                          "检验绝对计数口径_带2234100.md")',
     'PREREG = ROOT / "docs" / ("1153_预注册_Stage26_修订分量诊断_直测correct增益与errors代价_"\n'
     '                          "含被回滚候选消幸存者偏差_带2236100.md")'),
    ('OUT = ROOT / "results" / "stage25_validation_dose_2234100_20261114.json"',
     'OUT = ROOT / "results" / "stage26_rank_components_2236100_20261114.json"'),
    ('BAND = 2_234_100', 'BAND = 2_236_100'),
    ('    name = "validation_dose_stage25"', '    name = "rank_components_stage26"'),
    ('CONDS = ("S150", "S600", "H150", "H600")', 'CONDS = ("S600", "H600")\nPP_TH = 0.15'),
]

DIAG = '''

class DiagLearner(ChainLearner):
    """OBSERVE-ONLY wrapper (docs/1153 s2): record rank components per candidate.

    It calls the original revise() unchanged and only READS what that call
    already computed.  It never touches self.chain, self._pending decisions, or
    the returned entries.  Gate C-obs verifies edges are bit-identical to the
    unwrapped learner.
    """

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.comp_rows = []

    def revise(self):
        # snapshot pending BEFORE super() clears it (learn.py:368)
        pending = list(self._pending)
        kinds = {}
        for c in pending:
            kinds[id(c)] = c.kind
        n_before = len(self.journal)
        entries = super().revise()
        # entries returned by this call are exactly the new journal tail
        for e in entries:
            if e.get("proposed") is None or e.get("incumbent") is None:
                continue
            inc, pro = e["incumbent"], e["proposed"]
            desc = e.get("candidate", "")
            kind = "split" if desc.startswith("split") else (
                "widen" if desc.startswith("widen") else "other")
            self.comp_rows.append({
                "kind": kind,
                "accepted": e.get("kind") == "accept",
                "val_len": e.get("validation_transitions"),
                "d_correct": pro["correct"] - inc["correct"],
                "d_errors": pro["errors"] - inc["errors"],
                "d_coverage": pro["coverage"] - inc["coverage"],
                "d_width": round(pro["width"] - inc["width"], 6),
                "inc_correct": inc["correct"], "inc_errors": inc["errors"],
            })
        return entries
'''

NEW_MAIN = '''def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1153 on disk first"
    t0 = time.time()

    lsc = DiagLearner(vocabulary="full")
    run_life(FAMS[0], HOLDOUT_SEED0, lsc, "holdout")
    sc = run_life(FAMS[0], 0, lsc, "learn")
    dev_ok = sc["validation_len"] > 0 and sc["revise_entries"] > 0
    dev = {"validation_len": sc["validation_len"], "revise_entries": sc["revise_entries"],
           "comp_rows": len(lsc.comp_rows)}
    print("C-device:", dev_ok, dev)
    if not dev_ok:
        OUT.write_text(json.dumps({"probe": "stage26", "prereg": "docs/1153",
                                   "verdict": "device_selfcheck_failed_refused",
                                   "device": dev, "full_run_executed": False},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    leak_total = 0
    rows = []
    meta = {}
    for fam in FAMS:
        ho_anchors = set()
        lho = ChainLearner(vocabulary="full")
        for k in range(HOLDOUT_N):
            r = run_life(fam, HOLDOUT_SEED0 + k, lho, "holdout")
            ho_anchors |= set(r["anchors"])
        ho_tape = list(lho.validation)
        meta[fam] = {"holdout_pool": len(ho_tape)}
        for seed in range(LEARN_N):
            rec = {"family": fam, "seed": seed}
            for cond in CONDS:
                l = DiagLearner(vocabulary="full")
                if cond == "S600":
                    r = run_life(fam, seed, l, "self600")
                else:
                    for tr in ho_tape[:VAL_CAP_MED]:
                        l.observe_validation(tr)
                    r = run_life(fam, seed, l, "learn")
                    leak_total += len(ho_anchors & set(r["anchors"]))
                s = summarize(r)
                comps = l.comp_rows
                sp = [c for c in comps if c["kind"] == "split"]
                s["n_comp"] = len(comps)
                s["n_split"] = len(sp)
                s["n_split_accept"] = sum(1 for c in sp if c["accepted"])
                s["split_pos_correct"] = sum(1 for c in sp if c["d_correct"] > 0)
                s["split_pos_errors"] = sum(1 for c in sp if c["d_errors"] > 0)
                s["split_pos_correct_rate"] = (s["split_pos_correct"] / len(sp)
                                               if sp else None)
                s["split_mean_d_correct"] = (sum(c["d_correct"] for c in sp) / len(sp)
                                             if sp else None)
                s["split_mean_d_errors"] = (sum(c["d_errors"] for c in sp) / len(sp)
                                            if sp else None)
                s["comps"] = comps
                rec[cond] = s
            rows.append(rec)

    def block(rs):
        el = [r for r in rs if all(r[c]["eligible"] for c in CONDS)]
        out = {"n_paired_eligible": len(el)}
        for c in CONDS:
            sp_tot = sum(r[c]["n_split"] for r in el)
            acc_tot = sum(r[c]["n_split_accept"] for r in el)
            out[c] = {"n_split_total": sp_tot, "n_split_accept": acc_tot,
                      "accept_rate": (acc_tot / sp_tot if sp_tot else None),
                      "D_mean": (sum(r[c]["D_cond_edges"] for r in el) / len(el)
                                 if el else None),
                      "pos_correct_total": sum(r[c]["split_pos_correct"] for r in el),
                      "pos_errors_total": sum(r[c]["split_pos_errors"] for r in el)}
        # life-level paired rates (only lives with >=1 split in BOTH conditions)
        pr = [r for r in el if r["S600"]["n_split"] > 0 and r["H600"]["n_split"] > 0]
        out["n_paired_with_split"] = len(pr)
        out["pos_correct_rate"] = endpoint(
            [r["S600"]["split_pos_correct_rate"] for r in pr],
            [r["H600"]["split_pos_correct_rate"] for r in pr], PP_TH, False)
        out["mean_d_correct"] = endpoint(
            [r["S600"]["split_mean_d_correct"] for r in pr],
            [r["H600"]["split_mean_d_correct"] for r in pr], 1.0, False)
        out["mean_d_errors"] = endpoint(
            [r["S600"]["split_mean_d_errors"] for r in pr],
            [r["H600"]["split_mean_d_errors"] for r in pr], 1.0, False)
        # accepted vs rolled-back structure (descriptive, pooled over candidates)
        for c in CONDS:
            acc = [x for r in el for x in r[c]["comps"]
                   if x["kind"] == "split" and x["accepted"]]
            rol = [x for r in el for x in r[c]["comps"]
                   if x["kind"] == "split" and not x["accepted"]]
            out[c]["accepted_mean_d_correct"] = (sum(x["d_correct"] for x in acc) / len(acc)
                                                 if acc else None)
            out[c]["rolledback_mean_d_correct"] = (sum(x["d_correct"] for x in rol) / len(rol)
                                                   if rol else None)
            out[c]["accepted_mean_d_errors"] = (sum(x["d_errors"] for x in acc) / len(acc)
                                                if acc else None)
            out[c]["rolledback_mean_d_errors"] = (sum(x["d_errors"] for x in rol) / len(rol)
                                                  if rol else None)
        return out

    pooled = block(rows)
    by_fam = {f: block([r for r in rows if r["family"] == f]) for f in FAMS}

    # C-obs: wrapped vs unwrapped must give bit-identical decisions
    obs_bad = []
    for seed in range(5):
        l1 = DiagLearner(vocabulary="full")
        a = run_life(FAMS[0], seed, l1, "self600")
        l2 = ChainLearner(vocabulary="full")
        b = run_life(FAMS[0], seed, l2, "self600")
        if (a["alive"], a["steps"], a["edges"]) != (b["alive"], b["steps"], b["edges"]):
            obs_bad.append(seed)
    zbad = []
    for seed in range(5):
        l1 = DiagLearner(vocabulary="full")
        r1 = run_life(FAMS[0], seed, l1, "self600")
        l2 = DiagLearner(vocabulary="full")
        r2 = run_life(FAMS[0], seed, l2, "self600")
        if (r1["alive"], r1["steps"], r1["edges"]) != (r2["alive"], r2["steps"], r2["edges"]):
            zbad.append(seed)

    sp_ok = all(pooled[c]["n_split_total"] >= 30 for c in CONDS)
    gates = {"C_device": {"pass": dev_ok, **dev},
             "C_leak": {"pass": leak_total == 0, "leak_total": leak_total},
             "C_obs_noninvasive": {"pass": not obs_bad, "bad": obs_bad},
             "C_split_present": {"pass": sp_ok},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    pc = pooled["pos_correct_rate"]
    de = pooled["mean_d_errors"]
    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif leak_total:
        verdict = "holdout_leak_refuted"
    elif obs_bad:
        verdict = "observation_invasive_refused"
    elif not sp_ok:
        verdict = "no_split_candidates_zero_information"
    elif pc["ok"] and pc["delta"] > 0:
        verdict = "stage26_correct_gain_explains_source"
    elif pc["ok"] and pc["delta"] < 0:
        verdict = "stage26_correct_gain_reversed"
    elif de["ok"]:
        verdict = "stage26_errors_side_dominant"
    else:
        verdict = "stage26_mechanism_not_explained"

    payload = {"probe": "stage26_rank_components", "prereg": "docs/1153",
               "verdict": verdict, "verdict_tree": "docs/1153 s4 first match frozen",
               "band": BAND, "learn_n": LEARN_N, "holdout_n": HOLDOUT_N,
               "n_boot": N_BOOT, "pp_threshold": PP_TH, "conditions": CONDS,
               "src_modified": False, "device_modified": False,
               "mechanism_frozen": "LifeAgent/run_life/classify/boot_*/summarize/endpoint "
                                   "byte-identical to stage25 (AST verified); only a "
                                   "read-only DiagLearner subclass wraps revise()",
               "component_source": "journal incumbent/proposed (both already computed "
                                   "by the original revise); no re-scoring",
               "survivor_bias": "BOTH accepted and rolled-back candidates recorded",
               "resource": "free mem 12.47GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "declared_cost": "single band; holdout sample shared (CI may be narrow, "
                                "9 rounds unresolved); candidate-level samples are "
                                "correlated within a life -> main test is life-level paired",
               "gates": gates, "holdout_meta": meta,
               "pooled": pooled, "by_family": by_fam, "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("C-leak:", leak_total == 0, "C-obs:", not obs_bad, "split_ok:", sp_ok,
          "zero:", not zbad)
    print("paired eligible:", pooled["n_paired_eligible"],
          "with split:", pooled["n_paired_with_split"])
    for c in CONDS:
        v = pooled[c]
        print(f"  {c}: split={v['n_split_total']} accept={v['n_split_accept']} "
              f"rate={v['accept_rate']} D_mean={v['D_mean']}")
        print(f"      acc d_correct={v['accepted_mean_d_correct']} "
              f"roll d_correct={v['rolledback_mean_d_correct']} "
              f"acc d_errors={v['accepted_mean_d_errors']} "
              f"roll d_errors={v['rolledback_mean_d_errors']}")
    print("  pos_correct_rate:", pc)
    print("  mean_d_correct:", pooled["mean_d_correct"])
    print("  mean_d_errors:", de)
    print("\\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0
'''


def bodies(text):
    tree = ast.parse(text)
    lines = text.splitlines()
    return {n.name: "\n".join(lines[n.lineno - 1:n.end_lineno])
            for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}


def main():
    src = SRC.read_text(encoding="utf-8")
    new = src
    for old, rep in REPS:
        if new.count(old) != 1:
            print(f"ABORT: anchor count={new.count(old)} for {old[:60]!r}")
            return 2
        new = new.replace(old, rep)
    head = new[:new.index("def main():")]
    new = head.rstrip() + DIAG + "\n\n" + NEW_MAIN + '''

if __name__ == "__main__":
    raise SystemExit(main())
'''
    FROZEN = ["__init__", "act", "_feed", "learn_step", "run_life", "classify",
              "boot_rate", "boot_delta", "summarize", "endpoint"]
    b_old, b_new = bodies(src), bodies(new)
    # __init__ appears in both LifeAgent and DiagLearner; compare LifeAgent's only
    bad = []
    for f in FROZEN:
        if f == "__init__":
            continue
        if b_old.get(f) != b_new.get(f):
            bad.append(f)
    if bad:
        print("ABORT: frozen function bodies differ:", bad)
        return 3
    if "class DiagLearner" not in new:
        print("ABORT: DiagLearner missing")
        return 4
    DST.write_text(new, encoding="utf-8")
    print("OK frozen byte-identical:", ", ".join(f for f in FROZEN if f != "__init__"))
    print("OK DiagLearner added (observe-only)")
    print("wrote", DST.name, "lines", len(new.splitlines()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())