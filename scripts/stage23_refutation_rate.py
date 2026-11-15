"""docs/1143 Stage23: offline decomposition of the refutation halving found in
Stage22 (docs/1142: refutations 10084 -> 5165).

ZERO new band, ZERO new lives: reads ONLY the Stage22 product JSON.

Question: is the halving due to FEWER transitions fed to fit, or to a LOWER
refutation rate per fed transition?  Both arms feed real+probe transitions to
fit (only the validation source differs), and C0 showed identical trajectories,
so n_fed should be nearly equal -- if so, the rate itself dropped, supporting the
docs/1142 hypothesis that the chain widens across zero earlier and later
observations stop being counterexamples.

Also: descriptive predicate distribution over surviving edges (partial adoption
of the external GLM W4 suggestion).  LIMIT: the product records only SURVIVING
edges' `when`, not rolled-back candidates' predicates nor raw evidence predicate
values, so this is NOT a separability test.

Verdict tree frozen docs/1143 s3.  Refuses overwrite.  src/ untouched.
"""
from __future__ import annotations

import io
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "results" / "stage22_candidate_ledger_2230100_20261114.json"
OUT = ROOT / "results" / "stage23_refutation_rate_20261114.json"
PREREG = ROOT / "docs" / ("1143_预注册_Stage23_反例产生率与谓词分离度_离线零新带_"
                          "兼核外部清算.md")
TOL = 1e-9


def arm_stats(rows, key):
    rs = [r[key] for r in rows]
    fed = sum(r["steps"] + r["n_probe"] for r in rs)
    ref = sum(r["n_refutations"] for r in rs)
    steps = sum(r["steps"] for r in rs)
    probe = sum(r["n_probe"] for r in rs)
    pos_pred = Counter()
    neg_pred = Counter()
    when_len_pos = Counter()
    when_len_neg = Counter()
    n_neg_edges = 0
    for r in rs:
        for e in r["edges"]:
            if not e["when"]:
                continue
            if e["lo"] > TOL:
                for w in e["when"]:
                    pos_pred[w] += 1
                when_len_pos[len(e["when"])] += 1
            elif e["hi"] <= TOL:
                n_neg_edges += 1
                for w in e["when"]:
                    neg_pred[w] += 1
                when_len_neg[len(e["when"])] += 1
    return {"n_lives": len(rs), "steps_total": steps, "probe_total": probe,
            "n_fed": fed, "refutations": ref,
            "refutation_rate": (ref / fed) if fed else None,
            "neg_cond_edges": n_neg_edges,
            "pos_predicates": dict(pos_pred.most_common(12)),
            "neg_predicates": dict(neg_pred.most_common(12)),
            "when_len_pos": dict(when_len_pos),
            "when_len_neg": dict(when_len_neg)}


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1143 on disk first"
    assert SRC.exists(), "missing Stage22 product"
    t0 = time.time()
    data = json.loads(SRC.read_text(encoding="utf-8"))
    rows = data["rows"]
    fams = sorted({r["family"] for r in rows})

    pooled = {arm: arm_stats(rows, key)
              for arm, key in (("self_val", "self"), ("holdout_val", "holdout"))}
    per_fam = {}
    for fam in fams:
        fr = [r for r in rows if r["family"] == fam]
        per_fam[fam] = {arm: arm_stats(fr, key)
                        for arm, key in (("self_val", "self"), ("holdout_val", "holdout"))}

    s, h = pooled["self_val"], pooled["holdout_val"]
    c_data = s["n_fed"] > 0 and h["n_fed"] > 0
    fed_ratio = (h["n_fed"] / s["n_fed"]) if s["n_fed"] else None
    ref_ratio = (h["refutations"] / s["refutations"]) if s["refutations"] else None
    rate_ratio = (h["refutation_rate"] / s["refutation_rate"]) \
        if (s["refutation_rate"] and h["refutation_rate"]) else None

    if not c_data:
        verdict = "data_insufficient_refused"
    elif fed_ratio >= 0.9 and rate_ratio is not None and rate_ratio <= 0.65:
        verdict = "stage23_rate_drop_confirmed"
    elif fed_ratio <= 0.65:
        verdict = "stage23_fewer_evidence_fed"
    else:
        verdict = "stage23_mixed_decomposition"

    payload = {"probe": "stage23_refutation_rate", "prereg": "docs/1143",
               "offline": True, "new_band_consumed": False, "new_lives_run": 0,
               "src_modified": False,
               "source": str(SRC.relative_to(ROOT)),
               "verdict": verdict, "verdict_tree": "docs/1143 s3 first match frozen",
               "gates": {"C_data": {"pass": c_data}},
               "contrast": {"fed_ratio_holdout_over_self": fed_ratio,
                            "refutation_total_ratio": ref_ratio,
                            "refutation_rate_ratio": rate_ratio},
               "pooled": pooled, "per_family": per_fam,
               "limits": ["n_fed approximated as steps + n_probe (fit feed)",
                          "predicate stats cover SURVIVING edges only; not a "
                          "separability test (rolled-back candidate predicates "
                          "and raw evidence values are not recorded)",
                          "widening time-order not recorded; docs/1142 hypothesis "
                          "still unverified"],
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("contrast:", payload["contrast"])
    for arm in ("self_val", "holdout_val"):
        p = pooled[arm]
        print(f"{arm}: fed {p['n_fed']} (steps {p['steps_total']} + probe "
              f"{p['probe_total']}), refutations {p['refutations']}, "
              f"rate {p['refutation_rate']}, neg_cond_edges {p['neg_cond_edges']}")
        print(f"   neg_predicates: {p['neg_predicates']}")
        print(f"   when_len_neg: {p['when_len_neg']}")
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())