"""docs/387: stratify the REST-survival association by initial energy scale.

Within each scale layer, split lives at that layer's median REST share, compare survival
(high minus low), then average the four layer differences. Direction is fixed in docs/387:
a negative gap means 'co-occurs with death', not 'resting is dangerous'.

output: results/rest_stratified_20261110.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
MDE = 0.10


def main() -> int:
    out_path = R / "rest_stratified_20261110.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    d = json.loads((R / "rest_stratified_rows_20261110.json").read_text(encoding="utf-8"))
    rows = d["rows"]

    layers = {}
    for r in rows:
        layers.setdefault(r["scale"], []).append(r)

    per_layer = {}
    diffs = []
    for scale, sub in sorted(layers.items()):
        med = st.median([r["rest_share"] for r in sub])
        hi = [r for r in sub if r["rest_share"] > med]
        lo = [r for r in sub if r["rest_share"] <= med]
        if not hi or not lo:
            per_layer[str(scale)] = {"note": "degenerate split", "n": len(sub)}
            continue
        a_hi = sum(r["alive"] for r in hi) / len(hi)
        a_lo = sum(r["alive"] for r in lo) / len(lo)
        diff = a_hi - a_lo
        diffs.append(diff)
        per_layer[str(scale)] = {"n": len(sub), "n_high": len(hi), "n_low": len(lo),
                                 "alive_high": a_hi, "alive_low": a_lo, "diff": diff,
                                 "median_rest_share": med,
                                 "saturated": bool(a_lo >= 0.95)}

    D = sum(diffs) / len(diffs) if diffs else None
    same_sign = all(x > 0 for x in diffs) or all(x < 0 for x in diffs) if diffs else False
    if D is None:
        verdict = "uncomputable"
    elif abs(D) < MDE:
        verdict = "S1_explained_by_scale"
    elif same_sign:
        verdict = "S2_persists_within_scale"
    else:
        verdict = "S3_heterogeneous"

    # raw (unstratified) gap for comparison
    med_all = st.median([r["rest_share"] for r in rows])
    hi_all = [r for r in rows if r["rest_share"] > med_all]
    lo_all = [r for r in rows if r["rest_share"] <= med_all]
    raw = (sum(r["alive"] for r in hi_all) / len(hi_all)
           - sum(r["alive"] for r in lo_all) / len(lo_all))

    out = {"registry": "docs/387", "raw_gap": raw, "D_stratified": D,
           "n_layers": len(diffs), "same_sign": same_sign, "MDE": MDE,
           "per_layer": per_layer, "verdict": verdict,
           "direction_note": "negative = high-REST lives survive less often (co-occurs with death)"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("raw gap %.4f | stratified D %.4f | same_sign %s | verdict %s" % (
        raw, D if D is not None else float("nan"), same_sign, verdict))
    for k, v in per_layer.items():
        if "diff" in v:
            print("  scale %s  n=%d  hi %.3f vs lo %.3f  diff %+.3f" % (
                k, v["n"], v["alive_high"], v["alive_low"], v["diff"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
