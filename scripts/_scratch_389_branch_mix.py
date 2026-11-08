"""docs/389: branch composition of REST in high- vs low-rest lives.

fallback share = rest / (rest + rest_hold). High share = stuck; low share = tank-full
waiting (docs/389 section 3).

output: results/rest_branch_mix_20261110.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def spearman(xs, ys) -> float | None:
    n = len(xs)
    if n < 3:
        return None
    rx = {v: i for i, v in enumerate(sorted(set(xs)))}
    ry = {v: i for i, v in enumerate(sorted(set(ys)))}
    ax = [rx[v] for v in xs]
    ay = [ry[v] for v in ys]
    mx, my = sum(ax) / n, sum(ay) / n
    num = sum((a - mx) * (b - my) for a, b in zip(ax, ay))
    dx = sum((a - mx) ** 2 for a in ax) ** 0.5
    dy = sum((b - my) ** 2 for b in ay) ** 0.5
    return num / (dx * dy) if dx and dy else None


def main() -> int:
    out_path = R / "rest_branch_mix_20261110.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    d = json.loads((R / "rest_branch_mix_rows_20261110.json").read_text(encoding="utf-8"))
    rows = []
    for r in d["rows"]:
        tot = r["rest"] + r["rest_hold"] + r.get("rest_floor", 0)
        rows.append({**r, "rest_total": tot,
                     "fallback_share": (r["rest"] / tot) if tot else None,
                     "rest_share_steps": (tot / r["steps"]) if r["steps"] else 0.0})

    usable = [r for r in rows if r["rest_total"] > 0 and r["fallback_share"] is not None]
    device_ok = len(usable) / len(rows) >= 0.5

    med = st.median([r["rest_share_steps"] for r in usable])
    hi = [r for r in usable if r["rest_share_steps"] > med]
    lo = [r for r in usable if r["rest_share_steps"] <= med]

    def agg(group):
        tot_rest = sum(r["rest"] for r in group)
        tot_hold = sum(r["rest_hold"] for r in group)
        denom = tot_rest + tot_hold
        return {"n": len(group), "rest": tot_rest, "rest_hold": tot_hold,
                "fallback_share": (tot_rest / denom) if denom else None,
                "alive": sum(r["alive"] for r in group) / len(group)}

    hi_a, lo_a = agg(hi), agg(lo)
    pooled_fallback = agg(usable)["fallback_share"]
    rho = spearman([r["fallback_share"] for r in usable],
                   [float(r["alive"]) for r in usable])

    if not device_ok:
        verdict = "device_undecidable"
    elif hi_a["fallback_share"] is not None and hi_a["fallback_share"] >= 0.80:
        verdict = "B1_stuck_dominated"
    elif hi_a["fallback_share"] is not None and hi_a["fallback_share"] <= 0.20:
        verdict = "B2_tankfull_dominated"
    else:
        verdict = "B3_mixed"

    out = {"registry": "docs/389", "n_lives": len(rows), "n_usable": len(usable),
           "device_ok": device_ok, "rest_share_median": med,
           "high_rest": hi_a, "low_rest": lo_a, "pooled_fallback_share": pooled_fallback,
           "spearman_fallback_vs_alive": rho, "verdict": verdict,
           "note": "fallback_share = rest/(rest+rest_hold); high = stuck, low = tank-full waiting"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("usable %d/%d | median rest share %.3f" % (len(usable), len(rows), med))
    print("high-rest: fallback %.3f (rest %d / hold %d) alive %.3f" % (
        hi_a["fallback_share"], hi_a["rest"], hi_a["rest_hold"], hi_a["alive"]))
    print("low-rest : fallback %.3f (rest %d / hold %d) alive %.3f" % (
        lo_a["fallback_share"], lo_a["rest"], lo_a["rest_hold"], lo_a["alive"]))
    print("pooled fallback %.3f | spearman %.3f | verdict %s" % (
        pooled_fallback, rho if rho is not None else float("nan"), verdict))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
