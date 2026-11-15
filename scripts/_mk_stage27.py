"""Build stage27_independent_holdout.py from stage26b_accept_rate_replicate.py.

docs/1162: three conditions in ONE band -- S600, H600S (shared holdout, the
1154/1158 design) and H600I (a FRESH holdout sample per learn life).  This
directly measures whether sharing the holdout sample narrows the CI, a cost
declared for ten rounds but never tested.

Frozen byte-identical (AST): act, _feed, learn_step, run_life, classify,
boot_rate, boot_delta, summarize, endpoint, revise.  Only constants and main().
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage26b_accept_rate_replicate.py"
DST = ROOT / "scripts" / "stage27_independent_holdout.py"

REPS = [
    ('PREREG = ROOT / "docs" / ("1157_预注册_Stage26b_接受率差独立带复现_主端点改相对差修正阈值错配_"\n'
     '                          "机制冻结_带2238100.md")',
     'PREREG = ROOT / "docs" / ("1162_预注册_Stage27_留出样本独立化_每学习命独立采集_"\n'
     '                          "直测共享是否压窄CI_带2240100.md")'),
    ('OUT = ROOT / "results" / "stage26b_accept_rate_replicate_2238100_20261114.json"',
     'OUT = ROOT / "results" / "stage27_independent_holdout_2240100_20261114.json"'),
    ('BAND = 2_238_100', 'BAND = 2_240_100'),
    ('    name = "accept_rate_replicate_stage26b"', '    name = "independent_holdout_stage27"'),
    ('CONDS = ("S600", "H600")',
     'CONDS = ("S600", "H600S", "H600I")\nIND_HOLDOUT_N = 6\nIND_SEED0 = 200'),
]

NEW_MAIN = '''def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1162 on disk first"
    t0 = time.time()

    lsc = DiagLearner(vocabulary="full")
    run_life(FAMS[0], HOLDOUT_SEED0, lsc, "holdout")
    sc = run_life(FAMS[0], 0, lsc, "learn")
    dev_ok = sc["validation_len"] > 0 and sc["revise_entries"] > 0
    dev = {"validation_len": sc["validation_len"], "revise_entries": sc["revise_entries"],
           "comp_rows": len(lsc.comp_rows)}
    print("C-device:", dev_ok, dev)
    if not dev_ok:
        OUT.write_text(json.dumps({"probe": "stage27", "prereg": "docs/1162",
                                   "verdict": "device_selfcheck_failed_refused",
                                   "device": dev, "full_run_executed": False},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 3

    leak_total = 0
    rows = []
    meta = {}
    val_short = []
    for fam in FAMS:
        # shared holdout pool (the 1154/1158 design)
        ho_anchors = set()
        lho = ChainLearner(vocabulary="full")
        for k in range(HOLDOUT_N):
            r = run_life(fam, HOLDOUT_SEED0 + k, lho, "holdout")
            ho_anchors |= set(r["anchors"])
        shared_tape = list(lho.validation)
        # independent holdout pools: one FRESH sample per learn life
        ind_tapes, ind_anchors = {}, {}
        for seed in range(LEARN_N):
            li = ChainLearner(vocabulary="full")
            anch = set()
            for k in range(IND_HOLDOUT_N):
                hs = IND_SEED0 + seed * IND_HOLDOUT_N + k
                r = run_life(fam, hs, li, "holdout")
                anch |= set(r["anchors"])
            ind_tapes[seed] = list(li.validation)
            ind_anchors[seed] = anch
        meta[fam] = {"shared_pool": len(shared_tape),
                     "ind_pool_min": min(len(t) for t in ind_tapes.values()),
                     "ind_pool_max": max(len(t) for t in ind_tapes.values()),
                     "ind_holdout_lives_per_learn": IND_HOLDOUT_N}
        for seed in range(LEARN_N):
            rec = {"family": fam, "seed": seed}
            for cond in CONDS:
                l = DiagLearner(vocabulary="full")
                if cond == "S600":
                    r = run_life(fam, seed, l, "self600")
                else:
                    tape = shared_tape if cond == "H600S" else ind_tapes[seed]
                    anch = ho_anchors if cond == "H600S" else ind_anchors[seed]
                    for tr in tape[:VAL_CAP_MED]:
                        l.observe_validation(tr)
                    r = run_life(fam, seed, l, "learn")
                    leak_total += len(anch & set(r["anchors"]))
                s = summarize(r)
                if cond != "S600" and s["validation_len"] < VAL_CAP_MED:
                    val_short.append({"family": fam, "seed": seed, "cond": cond,
                                      "validation_len": s["validation_len"]})
                comps = l.comp_rows
                sp = [c for c in comps if c["kind"] == "split"]
                s["n_split"] = len(sp)
                s["n_split_accept"] = sum(1 for c in sp if c["accepted"])
                s["accept_rate"] = (s["n_split_accept"] / len(sp)) if sp else None
                s["split_mean_d_correct"] = (sum(c["d_correct"] for c in sp) / len(sp)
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
                      "val_len_min": min((r[c]["validation_len"] for r in el), default=None),
                      "accepted_mean_d_correct": (sum(x["d_correct"] for x in acc) / len(acc)
                                                  if acc else None),
                      "rolledback_mean_d_correct": (sum(x["d_correct"] for x in rol) / len(rol)
                                                    if rol else None)}
        pr = [r for r in el if all(r[c]["n_split"] > 0 for c in CONDS)]
        out["n_paired_with_split"] = len(pr)

        def cmp(a, b, key, th, rel):
            return endpoint([r[a][key] for r in pr], [r[b][key] for r in pr], th, rel)

        out["A_S_vs_independent"] = cmp("S600", "H600I", "accept_rate", REL_TH, True)
        out["B_S_vs_shared"] = cmp("S600", "H600S", "accept_rate", REL_TH, True)
        out["A_mean_d_correct"] = cmp("S600", "H600I", "split_mean_d_correct", DC_TH, False)
        out["B_mean_d_correct"] = cmp("S600", "H600S", "split_mean_d_correct", DC_TH, False)
        wa = out["A_S_vs_independent"]["ci"]
        wb = out["B_S_vs_shared"]["ci"]
        out["ci_width_A"] = (wa[1] - wa[0]) if None not in wa else None
        out["ci_width_B"] = (wb[1] - wb[0]) if None not in wb else None
        out["ci_width_ratio_A_over_B"] = (out["ci_width_A"] / out["ci_width_B"]
                                          if out["ci_width_B"] else None)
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
             "C_val_cap_reached": {"pass": not val_short, "n_short": len(val_short),
                                   "examples": val_short[:5]},
             "C_split_present": {"pass": sp_ok},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    A, B = pooled["A_S_vs_independent"], pooled["B_S_vs_shared"]
    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif leak_total:
        verdict = "holdout_leak_refused"
    elif obs_bad:
        verdict = "observation_invasive_refused"
    elif val_short:
        verdict = "validation_cap_not_reached_refused"
    elif not sp_ok:
        verdict = "no_split_candidates_zero_information"
    elif A["ok"] and A["delta"] > 0:
        verdict = "stage27_independent_holdout_replicated"
    elif A["ok"] and A["delta"] < 0:
        verdict = "stage27_direction_reversed"
    elif A["ci"][0] is not None and (A["ci"][0] > 0 or A["ci"][1] < 0):
        verdict = "stage27_gap_significant_but_small"
    elif B["ok"]:
        verdict = "stage27_gap_depends_on_shared_sample"
    else:
        verdict = "stage27_not_replicated_under_independence"

    payload = {"probe": "stage27_independent_holdout", "prereg": "docs/1162",
               "verdict": verdict, "verdict_tree": "docs/1162 s3 first match frozen",
               "band": BAND, "learn_n": LEARN_N, "holdout_n_shared": HOLDOUT_N,
               "holdout_n_independent_per_learn": IND_HOLDOUT_N,
               "independent_seed_range": [IND_SEED0, IND_SEED0 + LEARN_N * IND_HOLDOUT_N - 1],
               "n_boot": N_BOOT, "rel_threshold": REL_TH, "dc_threshold": DC_TH,
               "conditions": CONDS,
               "src_modified": False, "device_modified": False,
               "mechanism_frozen": "act/_feed/learn_step/run_life/classify/boot_rate/"
                                   "boot_delta/summarize/endpoint/revise byte-identical "
                                   "to stage26b (AST verified by _mk_stage27.py)",
               "question": "does SHARING the holdout sample narrow the CI? (declared cost "
                           "for ten rounds, never tested until now)",
               "primary_endpoint": "life-level split ACCEPT RATE, relative 20% threshold "
                                   "(SAME as docs/1158, not newly invented)",
               "ci_width_ratio": "width(S vs independent) / width(S vs shared); >1 means "
                                 "independence widens the CI, i.e. the shared CI was narrow",
               "resource": "free mem 12.26GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "declared_cost": "single band; independent pools use 6 lives vs shared 10 "
                                "(both capped at 600 transitions, C-val enforced); "
                                "this is a WITHIN-BAND three-condition contrast, NOT a "
                                "third independent band; two bands established != causality",
               "gates": gates, "holdout_meta": meta,
               "pooled": pooled, "by_family": by_fam, "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("C-leak:", leak_total == 0, "C-obs:", not obs_bad, "C-val:", not val_short,
          "split_ok:", sp_ok, "zero:", not zbad)
    print("meta:", json.dumps(meta, ensure_ascii=False))
    print("paired eligible:", pooled["n_paired_eligible"],
          "with split:", pooled["n_paired_with_split"])
    for c in CONDS:
        v = pooled[c]
        print(f"  {c}: split={v['n_split_total']} accept={v['n_split_accept']} "
              f"pooled_rate={v['pooled_accept_rate']} D_mean={v['D_mean']} "
              f"val_min={v['val_len_min']}")
    print("  A (S vs INDEPENDENT):", A)
    print("  B (S vs SHARED):", B)
    print("  CI width A/B/ratio:", pooled["ci_width_A"], pooled["ci_width_B"],
          pooled["ci_width_ratio_A_over_B"])
    print("  A mean_d_correct:", pooled["A_mean_d_correct"])
    print("  B mean_d_correct:", pooled["B_mean_d_correct"])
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