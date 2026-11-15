"""Build stage25_validation_dose.py from stage20_strong_contrast.py.

Frozen byte-identical (AST verified): __init__, act, learn_step, run_life,
classify, boot_rate, boot_delta.
The ONLY rewritten method is LifeAgent._feed, which adds a validation-set cap
for the S150 condition.  fit feeding is untouched in every condition, so the
fit evidence stream must be identical across all four (gate C-fit).
"""
from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "stage20_strong_contrast.py"
DST = ROOT / "scripts" / "stage25_validation_dose.py"

OLD_FEED = '''    def _feed(self, pre, action, post, info, tag, step):
        key = f"{self.mode}:{self.seed}:{tag}:{step}"
        self.anchors.add(key)
        tr = Transition(pre, action, post, dict(info), Anchor(key, step, key))
        if self.mode == "holdout":
            self.learner.observe_validation(tr)
        elif self.mode == "self":
            self.learner.observe_fit(tr)
            self.learner.observe_validation(tr)
            self._count += 1
            if self._count % REVISE_EVERY == 0:
                self.revise_entries += len(self.learner.revise())
        else:  # learn (holdout arm)
            self.learner.observe_fit(tr)
            self._count += 1
            if self._count % REVISE_EVERY == 0:
                self.revise_entries += len(self.learner.revise())
'''

NEW_FEED = '''    def _feed(self, pre, action, post, info, tag, step):
        """REWRITTEN (docs/1151 s1): only the validation-set size is manipulated.

        Diff vs stage20, line by line:
          - `elif self.mode == "self":`  ->  `elif self.mode in ("self", "self150", "self600"):`
          - the unconditional `observe_validation(tr)` in that branch becomes
            conditional on the S150 cap; self/self600 keep it unconditional.
          - NOTHING else changes: observe_fit, _count, REVISE_EVERY, the holdout
            branch and the learn branch are verbatim.
        """
        key = f"{self.mode}:{self.seed}:{tag}:{step}"
        self.anchors.add(key)
        tr = Transition(pre, action, post, dict(info), Anchor(key, step, key))
        if self.mode == "holdout":
            self.learner.observe_validation(tr)
        elif self.mode in ("self", "self150", "self600"):
            self.learner.observe_fit(tr)
            if self.mode != "self150" or len(self.learner.validation) < VAL_CAP_SMALL:
                self.learner.observe_validation(tr)
            self._count += 1
            if self._count % REVISE_EVERY == 0:
                self.revise_entries += len(self.learner.revise())
        else:  # learn (holdout arm)
            self.learner.observe_fit(tr)
            self._count += 1
            if self._count % REVISE_EVERY == 0:
                self.revise_entries += len(self.learner.revise())
'''

REPS = [
    ('PREREG = ROOT / "docs" / ("1137_预注册_Stage20_强形式臂间差异检验_留出是否削弱双侧条件化_"\n'
     '                          "带2228100.md")',
     'PREREG = ROOT / "docs" / ("1151_预注册_Stage25_评分集规模剂量实验_四条件正交拆来源与规模_"\n'
     '                          "检验绝对计数口径_带2234100.md")'),
    ('OUT = ROOT / "results" / "stage20_strong_contrast_2228100_20261113.json"',
     'OUT = ROOT / "results" / "stage25_validation_dose_2234100_20261114.json"'),
    ('BAND = 2_228_100', 'BAND = 2_234_100'),
    ('    name = "strong_contrast_stage20"', '    name = "validation_dose_stage25"'),
    ('LEARN_N = 30', 'LEARN_N = 20'),
    ('DELTA_PP = 0.15',
     'DELTA_PP = 0.15\nVAL_CAP_SMALL = 150\nVAL_CAP_MED = 600\nD_REL_TH = 0.20\nCONDS = ("S150", "S600", "H150", "H600")'),
    (OLD_FEED, NEW_FEED),
]

HELPERS = '''

def summarize(r):
    """Pure read of a run_life result: endpoints for docs/1151 s2."""
    edges = r["edges"]
    cond = [e for e in edges if e["when"]]
    weak, strong = classify(edges)
    return {"eligible": r["eligible"], "steps": r["steps"],
            "n_fit_fed": r["steps"] + r["n_probe"],
            "D_cond_edges": len(cond),
            "n_edges": len(edges),
            "weak": int(weak), "strong": int(strong),
            "validation_len": r["validation_len"],
            "revise_entries": r["revise_entries"]}


def endpoint(fa, fb, th, rel):
    """Paired bootstrap; rel=True uses a relative-magnitude threshold."""
    pairs = [(a, b) for a, b in zip(fa, fb) if a is not None and b is not None]
    if not pairs:
        return {"n_paired": 0, "delta": None, "ci": [None, None], "ok": False}
    xa = [float(a) for a, _ in pairs]
    xb = [float(b) for _, b in pairs]
    d, lo, hi = boot_delta(xa, xb)
    ma, mb = sum(xa) / len(xa), sum(xb) / len(xb)
    sig = (lo is not None and (lo > 0 or hi < 0))
    mag = (ma > 0 and abs(d) / ma >= th) if rel else (abs(d) >= th)
    return {"n_paired": len(pairs), "mean_a": ma, "mean_b": mb, "delta": d,
            "rel": (d / ma if ma > 0 else None), "ci": [lo, hi],
            "ok": bool(sig and mag)}
'''

NEW_MAIN = '''def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1151 on disk first"
    t0 = time.time()

    lsc = ChainLearner(vocabulary="full")
    run_life(FAMS[0], HOLDOUT_SEED0, lsc, "holdout")
    sc = run_life(FAMS[0], 0, lsc, "learn")
    dev_ok = sc["validation_len"] > 0 and sc["revise_entries"] > 0
    dev = {"validation_len": sc["validation_len"], "revise_entries": sc["revise_entries"]}
    print("C-device:", dev_ok, dev)
    if not dev_ok:
        OUT.write_text(json.dumps({"probe": "stage25", "prereg": "docs/1151",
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
        meta[fam] = {"holdout_pool": len(ho_tape), "n_holdout": HOLDOUT_N}
        for seed in range(LEARN_N):
            rec = {"family": fam, "seed": seed}
            for cond in CONDS:
                l = ChainLearner(vocabulary="full")
                if cond == "S150":
                    r = run_life(fam, seed, l, "self150")
                elif cond == "S600":
                    r = run_life(fam, seed, l, "self600")
                else:
                    cap = VAL_CAP_SMALL if cond == "H150" else VAL_CAP_MED
                    for tr in ho_tape[:cap]:
                        l.observe_validation(tr)
                    r = run_life(fam, seed, l, "learn")
                    leak_total += len(ho_anchors & set(r["anchors"]))
                rec[cond] = summarize(r)
            rows.append(rec)

    def block(rs):
        el = [r for r in rs if all(r[c]["eligible"] for c in CONDS)]
        out = {"n_paired_eligible": len(el)}
        for c in CONDS:
            ds = [r[c]["D_cond_edges"] for r in el]
            st = [r[c]["strong"] for r in el]
            wk = [r[c]["weak"] for r in el]
            rate, rlo, rhi = boot_rate(st)
            out[c] = {"D_mean": (sum(ds) / len(ds) if ds else None),
                      "D_total": sum(ds),
                      "zero_cond_lives": sum(1 for d in ds if d == 0),
                      "strong_n": sum(st), "strong_rate": rate,
                      "strong_ci": [rlo, rhi], "weak_n": sum(wk),
                      "fit_fed_total": sum(r[c]["n_fit_fed"] for r in el),
                      "val_len_mean": (sum(r[c]["validation_len"] for r in el) / len(el)
                                       if el else None)}
        pairs = [("size_within_S", "S150", "S600"), ("size_within_H", "H150", "H600"),
                 ("source_at_150", "S150", "H150"), ("source_at_600", "S600", "H600")]
        for name, a, b in pairs:
            out[name] = {
                "D": endpoint([r[a]["D_cond_edges"] for r in el],
                              [r[b]["D_cond_edges"] for r in el], D_REL_TH, True),
                "strong": endpoint([r[a]["strong"] for r in el],
                                   [r[b]["strong"] for r in el], DELTA_PP, False)}
        return out

    pooled = block(rows)
    by_fam = {f: block([r for r in rows if r["family"] == f]) for f in FAMS}

    # C-fit: the fit evidence stream must be identical across all four conditions
    fit_bad = []
    for r in rows:
        vals = {r[c]["n_fit_fed"] for c in CONDS}
        if len(vals) != 1:
            fit_bad.append({"family": r["family"], "seed": r["seed"],
                            **{c: r[c]["n_fit_fed"] for c in CONDS}})

    c0_bad = []
    for seed in range(5):
        l1 = ChainLearner(vocabulary="full")
        a = run_life(FAMS[0], seed, l1, "self600", probe=True)
        l2 = ChainLearner(vocabulary="full")
        b = run_life(FAMS[0], seed, l2, "self600", probe=False)
        if (a["alive"], a["steps"]) != (b["alive"], b["steps"]):
            c0_bad.append(seed)
    zbad = []
    for seed in range(5):
        l1 = ChainLearner(vocabulary="full")
        r1 = run_life(FAMS[0], seed, l1, "self600")
        l2 = ChainLearner(vocabulary="full")
        r2 = run_life(FAMS[0], seed, l2, "self600")
        if (r1["alive"], r1["steps"], r1["edges"]) != (r2["alive"], r2["steps"], r2["edges"]):
            zbad.append(seed)

    c2 = pooled["n_paired_eligible"] > 0
    gates = {"C_device": {"pass": dev_ok, **dev},
             "C_leak": {"pass": leak_total == 0, "leak_total": leak_total},
             "C0_noninvasive": {"pass": not c0_bad, "bad": c0_bad},
             "C_fit_identical": {"pass": not fit_bad, "n_bad": len(fit_bad),
                                 "examples": fit_bad[:5]},
             "C2_eligible": {"pass": c2},
             "G_zero_drift": {"pass": not zbad, "mismatch": zbad}}

    def size_ok(blk):
        return blk["D"]["ok"] and blk["D"]["delta"] is not None and blk["D"]["delta"] > 0

    s_ok = size_ok(pooled["size_within_S"])
    h_ok = size_ok(pooled["size_within_H"])
    src_ok = any(pooled[k]["D"]["ok"] or pooled[k]["strong"]["ok"]
                 for k in ("source_at_150", "source_at_600"))

    if not dev_ok:
        verdict = "device_selfcheck_failed_refused"
    elif leak_total:
        verdict = "holdout_leak_refuted"
    elif c0_bad:
        verdict = "probe_invasive_refuted"
    elif fit_bad:
        verdict = "fit_stream_diverged_refused"
    elif not c2:
        verdict = "no_eligible_lives_zero_information"
    elif s_ok and h_ok:
        verdict = "stage25_size_effect_confirmed_both_sources"
    elif s_ok or h_ok:
        verdict = "stage25_size_effect_source_dependent"
    elif src_ok:
        verdict = "stage25_source_effect_only"
    else:
        verdict = "stage25_neither_size_nor_source"

    payload = {"probe": "stage25_validation_dose", "prereg": "docs/1151",
               "verdict": verdict, "verdict_tree": "docs/1151 s2 first match frozen",
               "band": BAND, "stride": STRIDE, "learn_n": LEARN_N,
               "holdout_n": HOLDOUT_N, "n_boot": N_BOOT,
               "val_cap_small": VAL_CAP_SMALL, "val_cap_med": VAL_CAP_MED,
               "d_rel_threshold": D_REL_TH, "strong_pp_threshold": DELTA_PP,
               "conditions": CONDS,
               "src_modified": False, "device_modified": False,
               "mechanism_frozen": "__init__/act/learn_step/run_life/classify/boot_* "
                                   "byte-identical to stage20 (AST verified); "
                                   "_feed is the ONLY rewritten method (validation cap)",
               "hypothesis": "H-size (docs/1150): rank uses ABSOLUTE counts, so a larger "
                             "validation set accumulates more errors for a split child "
                             "fitted to one counterexample -> more rollbacks -> fewer "
                             "conditional edges",
               "design": "orthogonal: source fixed -> vary size; size fixed -> vary source",
               "resource": "free mem 12.38GB -> workers<=4; single sequential process; "
                           "BelowNormal; ProcessorAffinity=0xFFFF",
               "declared_cost": "holdout sample shared across learn lives (CI may be "
                                "narrow; unresolved 8 rounds); S150 freezing alters "
                                "same-life scoring timing by design; single band",
               "gates": gates, "holdout_meta": meta,
               "pooled": pooled, "by_family": by_fam, "rows": rows,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("C-leak:", leak_total == 0, "C0:", not c0_bad, "C-fit:", not fit_bad,
          "C2:", c2, "zero:", not zbad)
    print("paired eligible:", pooled["n_paired_eligible"])
    for c in CONDS:
        v = pooled[c]
        print(f"  {c}: D_mean={v['D_mean']} D_total={v['D_total']} "
              f"zero={v['zero_cond_lives']} strong={v['strong_n']} "
              f"rate={v['strong_rate']} val_len={v['val_len_mean']}")
    for k in ("size_within_S", "size_within_H", "source_at_150", "source_at_600"):
        print(f"  {k}: D={pooled[k]['D']}")
        print(f"      strong={pooled[k]['strong']}")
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
    new = head.rstrip() + HELPERS + "\n\n" + NEW_MAIN + '''

if __name__ == "__main__":
    raise SystemExit(main())
'''
    FROZEN = ["__init__", "act", "learn_step", "run_life", "classify",
              "boot_rate", "boot_delta"]
    b_old, b_new = bodies(src), bodies(new)
    bad = [f for f in FROZEN if b_old.get(f) != b_new.get(f)]
    if bad:
        print("ABORT: frozen function bodies differ:", bad)
        return 3
    if b_old["_feed"] == b_new["_feed"]:
        print("ABORT: _feed was supposed to be rewritten")
        return 4
    DST.write_text(new, encoding="utf-8")
    print("OK frozen byte-identical:", ", ".join(FROZEN))
    print("OK _feed rewritten (validation cap only)")
    print("wrote", DST.name, "lines", len(new.splitlines()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())