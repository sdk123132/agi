"""docs/820 contract: a results JSON that reports a block-level paired mean must also store
the per-block values, otherwise the median / quantiles / worst block can never be recomputed.

Files that predate the rule are frozen as `legacy` (they are not rewritten - append-only).

Exit 1 when a non-legacy file is missing the vector or its length disagrees with `blocks`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")

# Frozen at docs/820: produced before this rule existed. Never edited, only listed.
LEGACY = frozenset({
    "_aborted_brier_20261120.json",
    "causal_scm_brier_20261120.json",
    "causal_scm_brier_20261120_devicefail.json",
    "causal_scm_family_screen_20261120.json",
    "causal_scm_fitladder_20261120.json",
    "causal_scm_fold_20261120.json",
    "causal_scm_ladder2_20261120.json",
    "causal_scm_ladder3_20261120.json",
    "causal_scm_ladder_family_20261120.json",
    "causal_scm_ladder_p7_20261120.json",
    "causal_scm_logistic_20261120.json",
    "causal_scm_logistic_confirm_20261120.json",
    "causal_scm_policy_20261120.json",
    "causal_scm_threshold_20261120.json",
    "risk_profile_20261120.json",
})

VECTOR_KEYS = ("block_values", "block_diffs")
SUMMARY_KEYS = ("blocks_positive", "ci95", "sign_p")
# docs/824: a reported median or quantile is exactly the quantity that cannot be rebuilt
# without the vector, so those dictionaries count as block summaries too.
DISTRIBUTION_KEYS = ("median", "quantiles", "p10", "p90")


def is_block_summary(d: object) -> bool:
    return (isinstance(d, dict)
            and isinstance(d.get("blocks"), int)
            and ((isinstance(d.get("mean"), (int, float))
                  and any(k in d for k in SUMMARY_KEYS))
                 or any(k in d for k in DISTRIBUTION_KEYS)))


def find_summaries(obj, path="", depth=0) -> list[dict]:
    """Collect block-summary dicts at the top level or one level down."""
    out = []
    if not isinstance(obj, dict):
        return out
    for k, v in obj.items():
        here = f"{path}/{k}" if path else k
        if is_block_summary(v):
            out.append({"path": here, "blocks": v["blocks"]})
        elif isinstance(v, dict) and depth == 0:
            out += find_summaries(v, here, depth + 1)
    return out


def iter_scopes(doc: dict):
    """Pre-order walk yielding every dict in the file (root first, document order).

    docs/820's contract places the vector at *file* level ("同文件存在 block_values
    … 且 len == D['blocks']"); the original implementation only looked at the root,
    which flagged results that carry the vector nested next to the summary it
    belongs to (rsi_probe_*_20261121.json P1/P3/R2/R3). Depth of the vector is
    unconstrained by the contract; length is checked per summary by the caller.
    """
    stack = [doc]
    while stack:
        d = stack.pop(0)
        yield d
        stack.extend(v for v in d.values() if isinstance(v, dict))


def vector_of(doc: dict, blocks: int | None = None) -> list | None:
    for scope in iter_scopes(doc):
        for k in VECTOR_KEYS:
            v = scope.get(k)
            if (isinstance(v, list) and all(isinstance(x, (int, float)) for x in v)
                    and (blocks is None or len(v) == blocks)):
                return v
    return None


def check(results_dir: str, legacy: frozenset = LEGACY) -> dict:
    rows = []
    counts = {"ok": 0, "legacy": 0, "violation": 0}
    files = 0
    for name in sorted(os.listdir(results_dir)) if os.path.isdir(results_dir) else []:
        if not name.endswith(".json"):
            continue
        try:
            doc = json.load(open(os.path.join(results_dir, name), encoding="utf-8"))
        except Exception:
            continue
        summaries = find_summaries(doc)
        if not summaries:
            continue
        files += 1
        vec = vector_of(doc)
        for s in summaries:
            # docs/820: ok needs a vector *in the file* whose length matches THIS
            # summary's blocks; when the root-level vector (if any) disagrees we
            # still accept a file-level match at any depth, per the contract text.
            v = vec if (vec is not None and len(vec) == s["blocks"]) \
                else vector_of(doc, s["blocks"])
            if v is not None:
                status = "ok"
            elif name in legacy:
                status = "legacy"
            else:
                status = "violation"
            counts[status] += 1
            rows.append({"file": name, "path": s["path"], "blocks": s["blocks"],
                         "vector_len": None if v is None else len(v), "status": status})
    return {"files": files, "rows": rows, "counts": counts,
            "legacy_frozen": sorted(legacy), "results_dir": results_dir}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--write", default=None, help="optional JSON report path")
    ap.add_argument("--results-dir", default=RESULTS)
    a = ap.parse_args()

    res = check(a.results_dir)
    if a.write:
        json.dump(res, open(a.write, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for r in res["rows"]:
        if r["status"] != "ok":
            print("  %-46s %-22s blocks=%-5s vec=%-5s %s"
                  % (r["file"], r["path"], r["blocks"], r["vector_len"], r["status"]))
    c = res["counts"]
    print("files %d | ok %d | legacy %d | violations %d"
          % (res["files"], c["ok"], c["legacy"], c["violation"]))
    if a.write:
        print("json", a.write)
    else:
        print("json (not written)")
    if a.strict and c["violation"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
