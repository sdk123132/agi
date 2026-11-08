"""docs/417: paired h=6 vs h=12 test on sparse_short6 (15 new blocks).

Primary: delta_b = (alive_T - alive_M | h=6) - (alive_T - alive_M | h=12), same block.
Secondary: each cell's own T-M, plus conditional action-stream divergence (G2).

output: results/h6_vs_h12_20261111.json (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T14 = 2.145


def tail_ge(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    return sum(math.comb(n, i) for i in range(max(0, k), n + 1)) / float(2 ** n)


def divergence(a, b) -> float:
    n = max(len(a), len(b))
    if n == 0:
        return 0.0
    return (abs(len(a) - len(b)) + sum(1 for x, y in zip(a, b) if x != y)) / n


def cell(rows):
    """block -> (alive_T, alive_M) and the pooled T-M series."""
    out = {}
    for blk in sorted({r["block"] for r in rows}):
        t = [r["alive"] for r in rows if r["block"] == blk and r["arm"] == "T"]
        m = [r["alive"] for r in rows if r["block"] == blk and r["arm"] == "M"]
        out[blk] = (sum(t) / len(t), sum(m) / len(m))
    return out


def describe(vals):
    n = len(vals)
    mean = sum(vals) / n
    sd = st.stdev(vals)
    half = T14 * sd / math.sqrt(n)
    kp = sum(1 for x in vals if x > 0)
    kn = sum(1 for x in vals if x < 0)
    kt = n - kp - kn
    neff = kp + kn
    p1 = tail_ge(kp, neff) if neff else 1.0
    p2 = min(1.0, 2.0 * min(tail_ge(kp, neff), tail_ge(neff - kp, neff))) if neff else 1.0
    return {"mean": mean, "sd": sd, "ci95": [mean - half, mean + half], "mde": half,
            "k_pos": kp, "k_neg": kn, "k_tie": kt, "n_eff": neff,
            "p_one": p1, "p_two": p2}


def main() -> int:
    out_path = R / "h6_vs_h12_20261111.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    r6 = json.loads((R / "h6v12_h6_rows_20261111.json").read_text(encoding="utf-8"))["rows"]
    r12 = json.loads((R / "h6v12_h12_rows_20261111.json").read_text(encoding="utf-8"))["rows"]
    c6, c12 = cell(r6), cell(r12)
    blocks = sorted(c6)
    deltas = [(c6[b][0] - c6[b][1]) - (c12[b][0] - c12[b][1]) for b in blocks]
    tm6 = [c6[b][0] - c6[b][1] for b in blocks]
    tm12 = [c12[b][0] - c12[b][1] for b in blocks]

    # G2: divergence conditional on the treatment firing
    g2 = {}
    for tag, rows in (("h6", r6), ("h12", r12)):
        by = {(r["block"], r["seed"], r["scale"], r["arm"]): r for r in rows}
        ds = []
        for k, rc in by.items():
            if k[3] != "C":
                continue
            rt = by.get(k[:3] + ("T",))
            if rt is None or rt["deep_sweep"] <= 0:
                continue
            if "acts" in rc and "acts" in rt:
                ds.append(divergence(rc["acts"], rt["acts"]))
        g2[tag] = {"n_pairs": len(ds),
                   "mean": (sum(ds) / len(ds)) if ds else None,
                   "pass": bool(ds) and sum(ds) / len(ds) >= 0.050}

    out = {"registry": "docs/417", "n_lives": len(r6) + len(r12),
           "paired_delta": describe(deltas),
           "h6_tm": describe(tm6), "h12_tm": describe(tm12),
           "g2": g2, "blocks": blocks,
           "note": "delta_b = (T-M at h=6) - (T-M at h=12) on the same block"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    d = out["paired_delta"]
    print("paired delta h6-h12: mean %+0.4f sd %.4f ci [%+0.4f,%+0.4f] mde %.4f k=%d+/%d-/%d0 p2=%.4f"
          % (d["mean"], d["sd"], d["ci95"][0], d["ci95"][1], d["mde"],
             d["k_pos"], d["k_neg"], d["k_tie"], d["p_two"]))
    for name, s in (("h6_TM", out["h6_tm"]), ("h12_TM", out["h12_tm"])):
        print("%-7s mean %+0.4f sd %.4f ci [%+0.4f,%+0.4f] mde %.4f k=%d+/%d-/%d0 p2=%.4f"
              % (name, s["mean"], s["sd"], s["ci95"][0], s["ci95"][1], s["mde"],
                 s["k_pos"], s["k_neg"], s["k_tie"], s["p_two"]))
    for tag, v in g2.items():
        print("G2 %s pairs %d divergence %.3f -> %s"
              % (tag, v["n_pairs"], v["mean"] or 0.0, "PASS" if v["pass"] else "FAIL"))
    print("blocks:", " ".join("%+.3f" % x for x in deltas))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
