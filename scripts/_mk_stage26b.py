"""Build stage26b_accept_rate_replicate.py from stage26_rank_components.py.

Independent-band replication (hard rule 3).  Frozen byte-identical (AST):
act, _feed, learn_step, run_life, classify, boot_rate, boot_delta, summarize,
endpoint, revise (DiagLearner).  Only constants and main()'s statistics change.

Primary endpoint changed BEFORE execution (docs/1157 s0/s2): life-level split
ACCEPT RATE with a RELATIVE 20% threshold, fixing the 1154 threshold mismatch.
The original 1154 endpoint is still reported for strict comparability.
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage26_rank_components.py"
DST = ROOT / "scripts" / "stage26b_accept_rate_replicate.py"

REPS = [
    ('PREREG = ROOT / "docs" / ("1153_预注册_Stage26_修订分量诊断_直测correct增益与errors代价_"\n'
     '                          "含被回滚候选消幸存者偏差_带2236100.md")',
     'PREREG = ROOT / "docs" / ("1157_预注册_Stage26b_接受率差独立带复现_主端点改相对差修正阈值错配_"\n'
     '                          "机制冻结_带2238100.md")'),
    ('OUT = ROOT / "results" / "stage26_rank_components_2236100_20261114.json"',
     'OUT = ROOT / "results" / "stage26b_accept_rate_replicate_2238100_20261114.json"'),
    ('BAND = 2_236_100', 'BAND = 2_238_100'),
    ('    name = "rank_components_stage26"', '    name = "accept_rate_replicate_stage26b"'),
    ('PP_TH = 0.15', 'PP_TH = 0.15\nREL_TH = 0.20\nDC_TH = 1.0'),
]

NEW_MAIN = '''def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1157 on disk first"
    t0 = time.time()

    lsc = DiagLearner(vocabulary="full")
    run_life(FAMS[0], HOLDOUT_SEED0, lsc, "holdout")
    sc = run_life(FAMS[0], 0, lsc, "learn")
    dev_ok = sc["validation_len"] > 0 and sc["revise_entries"] > 0
    dev = {"validation_len": sc["validation_len"], "revise_entries": sc["revise_entries"],
           "comp_rows": len(lsc.comp_rows)}
    print("C-device:", dev_ok, dev)
    if not dev_ok:
        OUT.write_text(json.dumps({"probe": "stage26b", "prereg": "docs/1157",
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
                s["accept_rate"] = (s["n_split_accept"] / len(sp)) if sp else None
                s["split_pos_correct"] = sum(1 for c in sp if c["d_correct"] > 0)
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
            acc = [x for r in el for x in r[c]["comps"]
                   if x["kind"] == "split" and x["accepted"]]
            rol = [x for r in el for x in r[c]["comps"]
                   if x["kind"] == "split" and not x["accepted"]]
            out[c] = {"n_split_total": sp_tot, "n_split_accept": acc_tot,
                      "pooled_accept_rate": (acc_tot / sp_tot if sp_tot else None),
                      "D_mean": (sum(r[c]["D_cond_edges"] for r in el) / len(el)
                                 if el else None),
                      "accepted_mean_d_correct": (sum(x["d_correct"] for x in acc) / len(acc)
                                                  if acc else None),
                      "rolledback_mean_d_correct": (sum(x["d_correct"] for x in rol) / len(rol)
                                                    if rol else None),
                      "accepted_mean_d_errors": (sum(x["d_errors"] for x in acc) / len(acc)
                                                 if acc else None),
                      "rolledback_mean_d_errors": (sum(x["d_errors"] for x in rol) / len(rol)
                                                   if rol else None)}
        pr = [r for r in el if r["S600"]["n_split"] > 0 and r["H600"]["n_split"] > 0]
        out["n_paired_with_split"] = len(pr)
        # PRIMARY (docs/1157 s2): life-level accept rate, RELATIVE threshold
        out["accept_rate_rel"] = endpoint(
            [r["S600"]["accept_rate"] for r in pr],
            [r["H600"]["accept_rate"] for r in pr], REL_TH, True)
        # secondary
        out["mean_d_correct"] = endpoint(
            [r["S600"]["split_mean_d_correct"] for r in pr],
            [r["H600"]["split_mean_d_correct"] for r in pr], DC_TH, False)
        # ORIGINAL 1154 endpoint, both thresholds, for strict comparability
        out["pos_correct_abs15pp"] = endpoint(
            [r["S600"]["split_pos_correct_rate"] for r in pr],
            [r["H600"]["split_pos_correct_rate"] for r in pr], PP_TH, False)
        out["pos_correct_rel20"] = endpoint(
            [r["S600"]["split_pos_correct_rate"] for r in pr],
            [r["H600"]["split_pos_correct_rate"] for r in pr], REL_TH, True)
        return out

    pooled = block(rows)
    by_fam = {f: block([r for r in rows if r["family"] == f]) for f in FAMS}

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

    ar = pooled["accept_rate_rel"]
    dc = pooled["mean_d_correct"]
    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif leak_total:
        verdict = "holdout_leak_refuted"
    elif obs_bad:
        verdict = "observation_invasive_refused"
    elif not sp_ok:
        verdict = "no_split_candidates_zero_information"
    elif ar["ok"] and ar["delta"] > 0:
        verdict = "stage26b_replicated_accept_rate_gap"
    elif ar["ok"] and ar["delta"] < 0:
        verdict = "stage26b_direction_reversed"
    elif (ar["ci"][0] is not None and (ar["ci"][0] > 0 or ar["ci"][1] < 0)):
        verdict = "stage26b_gap_significant_but_small"
    elif dc["ok"]:
        verdict = "stage26b_component_gap_only"
    else:
        verdict = "stage26b_not_replicated"

    payload = {"probe": "stage26b_accept_rate_replicate", "prereg": "docs/1157",
               "verdict": verdict, "verdict_tree": "docs/1157 s3 first match frozen",
               "band": BAND, "first_band": 2236100, "learn_n": LEARN_N,
               "holdout_n": HOLDOUT_N, "n_boot": N_BOOT,
               "rel_threshold": REL_TH, "pp_threshold_original": PP_TH,
               "dc_threshold": DC_TH, "conditions": CONDS,
               "src_modified": False, "device_modified": False,
               "mechanism_frozen": "act/_feed/learn_step/run_life/classify/boot_rate/"
                                   "boot_delta/summarize/endpoint/revise byte-identical "
                                   "to stage26 (AST verified by _mk_stage26b.py)",
               "primary_endpoint": "life-level split ACCEPT RATE, relative 20% threshold "
                                   "(frozen BEFORE execution, docs/1157 s0)",
               "endpoint_change_rationale": "1154 used a 15pp ABSOLUTE threshold on an "
                                            "endpoint whose baseline is ~14%; the original "
                                            "endpoint is STILL reported here both ways",
               "resource": "free mem 12.17GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "declared_cost": "holdout sample shared (CI may be narrow, 10 rounds "
                                "unresolved); candidate-level correlation handled by "
                                "life-level pairing; two bands established != causality "
                                "proven (rank counterfactual needs src/, owner boundary)",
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
              f"pooled_rate={v['pooled_accept_rate']} D_mean={v['D_mean']}")
        print(f"      acc_dc={v['accepted_mean_d_correct']} "
              f"roll_dc={v['rolledback_mean_d_correct']}")
    print("  PRIMARY accept_rate_rel:", ar)
    print("  mean_d_correct:", dc)
    print("  orig pos_correct abs15pp:", pooled["pos_correct_abs15pp"])
    print("  orig pos_correct rel20:", pooled["pos_correct_rel20"])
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
    new = head.rstrip() + "\n\n\n" + NEW_MAIN + '''

if __name__ == "__main__":
    raise SystemExit(main())
'''
    FROZEN = ["act", "_feed", "learn_step", "run_life", "classify",
              "boot_rate", "boot_delta", "summarize", "endpoint", "revise"]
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