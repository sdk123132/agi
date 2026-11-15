"""docs/1139 Stage21: offline attribution of the sparse_short6 strong collapse
observed in Stage20 (docs/1138: holdout strong 92.9% -> 50.0%).

ZERO new band, ZERO new lives: reads ONLY the Stage20 product JSON.

The product records per-life forage edges (id/when/lo/hi/support/refutations)
but NOT the learner journal, so accept/rollback cannot be measured here.  This
run therefore does STRUCTURAL attribution only: among eligible lives that fail
`strong` (= needs BOTH a positive and a negative edge carrying non-empty `when`),
is the missing piece the negative conditional, the positive conditional, or both?

Failure decomposition (only for strong=False lives):
  only_pos : has positive conditional, lacks negative conditional
  only_neg : has negative conditional, lacks positive conditional
  neither  : lacks both

Verdict tree frozen docs/1139 s3 (70% dominance thresholds on short6 holdout).
Refuses overwrite.  src/ and the device untouched.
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
SRC = ROOT / "results" / "stage20_strong_contrast_2228100_20261113.json"
OUT = ROOT / "results" / "stage21_strong_collapse_20261114.json"
PREREG = ROOT / "docs" / ("1139_预注册_Stage21_离线剖析short6强形式腰斩_负条件边缺失归因_"
                          "零新带.md")
TOL = 1e-9
DOM = 0.70


def edge_flags(edges):
    pos_cond = any(e["when"] and e["lo"] > TOL for e in edges)
    neg_cond = any(e["when"] and e["hi"] <= TOL for e in edges)
    return pos_cond, neg_cond


def summarize(rows, arm):
    el = [r[arm] for r in rows if r[arm]["eligible"]]
    strong_n = 0
    fails = Counter()
    fail_detail = []
    tot_edges = tot_cond = tot_span = 0
    when_lens = Counter()
    sup = ref = 0
    for r in el:
        E = r["edges"]
        pc, nc = edge_flags(E)
        tot_edges += len(E)
        tot_cond += sum(1 for e in E if e["when"])
        tot_span += sum(1 for e in E if e["lo"] <= TOL < e["hi"])
        for e in E:
            when_lens[len(e["when"])] += 1
            sup += e["support"]
            ref += e["refutations"]
        if pc and nc:
            strong_n += 1
            continue
        mode = ("only_pos" if pc else
                "only_neg" if nc else "neither")
        fails[mode] += 1
        fail_detail.append({"seed": r["seed"], "mode": mode,
                            "n_edges": len(E),
                            "n_cond": sum(1 for e in E if e["when"]),
                            "pos_cond": pc, "neg_cond": nc})
    n_fail = sum(fails.values())
    return {"n_eligible": len(el), "strong_n": strong_n,
            "strong_rate": (strong_n / len(el)) if el else None,
            "n_fail": n_fail, "fail_modes": dict(fails),
            "fail_share": {k: (v / n_fail if n_fail else None)
                           for k, v in fails.items()},
            "edges_total": tot_edges, "cond_edges_total": tot_cond,
            "span_edges_total": tot_span,
            "when_len_dist": dict(when_lens),
            "support_total": sup, "refutations_total": ref,
            "fail_detail": fail_detail}


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1139 on disk first"
    assert SRC.exists(), "missing Stage20 product"
    t0 = time.time()
    data = json.loads(SRC.read_text(encoding="utf-8"))
    rows = data["rows"]
    fams = sorted({r["family"] for r in rows})

    per = {}
    for fam in fams:
        fr = [r for r in rows if r["family"] == fam]
        per[fam] = {arm: summarize(fr, arm) for arm in ("self", "holdout")}

    target = per.get("sparse_short6", {}).get("holdout")
    if not target or target["n_eligible"] == 0 or target["n_fail"] == 0:
        verdict = "data_insufficient_refused"
    else:
        sh = target["fail_share"]
        if (sh.get("only_pos") or 0) >= DOM:
            verdict = "stage21_negative_conditional_missing"
        elif (sh.get("only_neg") or 0) >= DOM:
            verdict = "stage21_positive_conditional_missing"
        elif (sh.get("neither") or 0) >= DOM:
            verdict = "stage21_both_conditionals_missing"
        else:
            verdict = "stage21_mixed_failure_modes"

    payload = {"probe": "stage21_strong_collapse", "prereg": "docs/1139",
               "offline": True, "new_band_consumed": False, "new_lives_run": 0,
               "src_modified": False,
               "source": str(SRC.relative_to(ROOT)),
               "verdict": verdict, "verdict_tree": "docs/1139 s3 first match frozen",
               "dominance_threshold": DOM,
               "limits": ["source product has NO journal: accept/rollback cannot "
                          "be measured; structural attribution only",
                          "single-band offline, no extrapolation",
                          "sparse_8 holdout failures are few; descriptive only"],
               "per_family_arm": per,
               "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    for fam in fams:
        for arm in ("self", "holdout"):
            s = per[fam][arm]
            print(f"{fam}/{arm}: eligible {s['n_eligible']}, strong {s['strong_n']} "
                  f"({s['strong_rate']}), fails {s['n_fail']} {s['fail_modes']}, "
                  f"edges {s['edges_total']} cond {s['cond_edges_total']} "
                  f"span {s['span_edges_total']}, when_len {s['when_len_dist']}")
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())