"""docs/396: three-arm placebo analysis (C control | T priced | P random heading).

primary contrast T - P : does the PRICED heading buy anything over any move?
secondary      P - C, T - C (reproduction of docs/395)
device         G1 per arm, G2 conditional on firing pairs (F168 fix)

output: results/placebo_20261110.json (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T_CRIT = {8: 2.306}


def divergence(a, b) -> float:
    n = max(len(a), len(b))
    if n == 0:
        return 0.0
    return (abs(len(a) - len(b)) + sum(1 for x, y in zip(a, b) if x != y)) / n


def binom_two_sided(k: int, n: int) -> float:
    pmf = [math.comb(n, i) * 0.5 ** n for i in range(n + 1)]
    return min(1.0, sum(p for p in pmf if p <= pmf[k] + 1e-12))


def blocks_stats(rows, a: str, b: str):
    blocks = sorted({r["block"] for r in rows})
    out = []
    for blk in blocks:
        ga = [r for r in rows if r["block"] == blk and r["arm"] == a]
        gb = [r for r in rows if r["block"] == blk and r["arm"] == b]
        ma = sum(r["alive"] for r in ga) / len(ga)
        mb = sum(r["alive"] for r in gb) / len(gb)
        out.append({"block": blk, "n": len(ga), a: ma, b: mb, "delta": ma - mb})
    ds = [x["delta"] for x in out]
    n = len(ds)
    mean = sum(ds) / n
    sd = st.stdev(ds) if n > 1 else 0.0
    half = T_CRIT[n - 1] * sd / math.sqrt(n)
    return {"blocks": out, "delta_mean": mean, "delta_sd": sd,
            "ci95": [mean - half, mean + half], "mde": half,
            "k_positive": sum(1 for x in ds if x > 0), "n": n,
            "sign_p": binom_two_sided(sum(1 for x in ds if x > 0), n)}


def word(s: dict) -> str:
    if s["k_positive"] >= 6 and s["ci95"][0] > 0:
        return "significant_better"
    if 3 <= s["k_positive"] <= 5 and s["ci95"][0] > 0:
        return "better"
    if abs(s["delta_mean"]) < s["mde"]:
        return "below_gate"
    return "direction_only"


def main() -> int:
    src = R / (sys.argv[1] if len(sys.argv) > 1 else "placebo_rows_20261110.json")
    out_path = R / (sys.argv[2] if len(sys.argv) > 2 else "placebo_20261110.json")
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads(src.read_text(encoding="utf-8"))["rows"]

    g1 = {}
    for arm in ("T", "P"):
        g = [r for r in rows if r["arm"] == arm]
        steps = sum(r["deep_sweep"] for r in g)
        hit = sum(1 for r in g if r["deep_sweep"] > 0)
        g1[arm] = {"steps": steps, "lives": len(g), "hit": hit,
                   "share_hit": hit / len(g),
                   "pass": steps >= 200 and hit / len(g) >= 0.25}

    by = {(r["block"], r["seed"], r["scale"], r["arm"]): r for r in rows}
    g2 = {}
    for arm in ("T", "P"):
        ds = []
        for (blk, seed, sc, a), rc in by.items():
            if a != "C":
                continue
            rt = by.get((blk, seed, sc, arm))
            if rt is None or rt["deep_sweep"] <= 0:
                continue
            if "acts" in rc and "acts" in rt:
                ds.append(divergence(rc["acts"], rt["acts"]))
        g2[arm] = {"n_pairs": len(ds),
                   "mean_divergence": (sum(ds) / len(ds)) if ds else None,
                   "pass": bool(ds) and sum(ds) / len(ds) >= 0.10}

    tp = blocks_stats(rows, "T", "P")
    pc = blocks_stats(rows, "P", "C")
    tc = blocks_stats(rows, "T", "C")

    out = {"registry": "docs/396", "source": src.name, "n_lives": len(rows),
           "g1_device": g1, "g2_divergence": g2,
           "t_minus_p": tp, "p_minus_c": pc, "t_minus_c": tc,
           "verdict": {"T_minus_P": word(tp), "P_minus_C": word(pc), "T_minus_C": word(tc)},
           "note": "block-level deltas; word table is docs/396 section 3, F167 unresolved"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for arm, v in g1.items():
        print("G1 %s steps %d hit %d/%d = %.3f -> %s"
              % (arm, v["steps"], v["hit"], v["lives"], v["share_hit"],
                 "PASS" if v["pass"] else "FAIL"))
    for arm, v in g2.items():
        print("G2 %s pairs %d divergence %.3f -> %s"
              % (arm, v["n_pairs"], v["mean_divergence"] or 0.0,
                 "PASS" if v["pass"] else "FAIL"))
    for name, s in (("T-P", tp), ("P-C", pc), ("T-C", tc)):
        print("%s: mean %+0.4f sd %.4f ci [%+0.4f,%+0.4f] mde %.4f k=%d/%d p=%.4f -> %s"
              % (name, s["delta_mean"], s["delta_sd"], s["ci95"][0], s["ci95"][1],
                 s["mde"], s["k_positive"], s["n"], s["sign_p"], word(s)))
    print("blocks T-P:", " ".join("%+.3f" % b["delta"] for b in tp["blocks"]))
    print("blocks P-C:", " ".join("%+.3f" % b["delta"] for b in pc["blocks"]))
    print("blocks T-C:", " ".join("%+.3f" % b["delta"] for b in tc["blocks"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
