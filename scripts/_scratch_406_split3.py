"""docs/406: three-arm split on the 951100-951900 band (C control | T priced | M matched).

primary   T - M   does the priced heading beat a heading with no geometry?
secondary M - C, T - C

Writes results/split3_20261111.json. Verdict words follow docs/406 section 5,
including v7's p < 0.05 requirement for 显著 (docs/405 / F178).
"""
from __future__ import annotations

import json
import math
import os
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T_CRIT = {2: 4.303, 3: 3.182, 5: 2.571, 8: 2.306, 14: 2.145, 17: 2.110}


def tail_ge(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    return sum(math.comb(n, i) for i in range(max(0, k), n + 1)) / float(2 ** n)


def divergence(a, b) -> float:
    n = max(len(a), len(b))
    if n == 0:
        return 0.0
    return (abs(len(a) - len(b)) + sum(1 for x, y in zip(a, b) if x != y)) / n


def stats(rows, a: str, b: str) -> dict:
    blocks = sorted({r["block"] for r in rows})
    per = []
    for blk in blocks:
        ga = [r for r in rows if r["block"] == blk and r["arm"] == a]
        gb = [r for r in rows if r["block"] == blk and r["arm"] == b]
        ma = sum(r["alive"] for r in ga) / len(ga)
        mb = sum(r["alive"] for r in gb) / len(gb)
        per.append({"block": blk, "n": len(ga), "a": ma, "b": mb, "delta": ma - mb})
    ds = [x["delta"] for x in per]
    n = len(ds)
    mean = sum(ds) / n
    sd = st.stdev(ds) if n > 1 else 0.0
    half = T_CRIT[n - 1] * sd / math.sqrt(n)
    kp = sum(1 for x in ds if x > 0)
    kn = sum(1 for x in ds if x < 0)
    kt = n - kp - kn
    neff = kp + kn
    p1 = tail_ge(kp, neff) if neff else 1.0
    p2 = min(1.0, 2.0 * min(tail_ge(kp, neff), tail_ge(neff - kp, neff))) if neff else 1.0
    return {"pair": f"{a}-{b}", "blocks": per, "mean": mean, "sd": sd,
            "ci95": [mean - half, mean + half], "mde": half,
            "k_pos": kp, "k_neg": kn, "k_tie": kt, "n_eff": neff,
            "p_one": p1, "p_two": p2}


def word(s: dict) -> str:
    lo, hi = s["ci95"]
    if s["k_pos"] >= 6 and lo > 0 and s["p_two"] < 0.05:
        return "显著优于"
    if s["k_pos"] >= 6 and lo > 0:
        return "优于（未达显著）"
    if 3 <= s["k_pos"] <= 5 and lo > 0:
        return "优于"
    if s["k_neg"] >= 6 and hi < 0 and s["p_two"] < 0.05:
        return "显著劣于"
    if 3 <= s["k_neg"] <= 5 and hi < 0:
        return "劣于"
    if abs(s["mean"]) < s["mde"]:
        return "低于可判门"
    return "只写方向"


def main() -> int:
    src = R / (sys.argv[1] if len(sys.argv) > 1 else "split3_rows_20261111.json")
    out_path = R / (sys.argv[2] if len(sys.argv) > 2 else "split3_20261111.json")
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads(src.read_text(encoding="utf-8"))["rows"]

    g1 = {}
    for arm in ("T", "M"):
        g = [r for r in rows if r["arm"] == arm]
        steps = sum(r["deep_sweep"] for r in g)
        hit = sum(1 for r in g if r["deep_sweep"] > 0)
        g1[arm] = {"steps": steps, "lives": len(g), "hit": hit,
                   "share_hit": hit / len(g)}
    ratio = g1["T"]["steps"] / max(1, g1["M"]["steps"])
    share_min = float(os.environ.get("G1_SHARE", "0.25"))
    g1["pass"] = (g1["T"]["steps"] >= 200 and g1["M"]["steps"] >= 200
                  and g1["T"]["share_hit"] >= share_min
                  and g1["M"]["share_hit"] >= share_min
                  and 0.67 <= ratio <= 1.5)
    g1["ratio"] = ratio

    by = {(r["block"], r["seed"], r["scale"], r["arm"]): r for r in rows}
    g2 = {}
    for arm in ("T", "M"):
        ds = []
        for k, rc in by.items():
            if k[3] != "C":
                continue
            ra = by.get(k[:3] + (arm,))
            if ra is None or ra["deep_sweep"] <= 0:
                continue
            if "acts" in rc and "acts" in ra:
                ds.append(divergence(rc["acts"], ra["acts"]))
        mean = (sum(ds) / len(ds)) if ds else None
        g2[arm] = {"n_pairs": len(ds), "mean_divergence": mean,
                   "pass": bool(ds) and mean >= 0.050}

    tm, mc, tc = stats(rows, "T", "M"), stats(rows, "M", "C"), stats(rows, "T", "C")
    out = {"registry": "docs/406", "source": src.name, "n_lives": len(rows),
           "g1": g1, "g2": g2,
           "T_minus_M": tm, "M_minus_C": mc, "T_minus_C": tc,
           "words": {tm["pair"]: word(tm), mc["pair"]: word(mc), tc["pair"]: word(tc)},
           "gates_pass": bool(g1["pass"] and g2["T"]["pass"] and g2["M"]["pass"]),
           "note": "block-level; words per docs/406 section 5 (v7 p<0.05 for 显著)"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for arm in ("T", "M"):
        v = g1[arm]
        print("G1 %s steps %d hit %d/%d = %.3f" % (arm, v["steps"], v["hit"], v["lives"], v["share_hit"]))
    print("G1 ratio %.2f -> %s" % (ratio, "PASS" if g1["pass"] else "FAIL"))
    for arm in ("T", "M"):
        v = g2[arm]
        print("G2 %s pairs %d divergence %.3f -> %s"
              % (arm, v["n_pairs"], v["mean_divergence"] or 0.0, "PASS" if v["pass"] else "FAIL"))
    for s in (tm, mc, tc):
        print("%-6s mean %+0.4f sd %.4f ci [%+0.4f,%+0.4f] mde %.4f k=%d+/%d-/%d0 p2=%.4f -> %s"
              % (s["pair"], s["mean"], s["sd"], s["ci95"][0], s["ci95"][1], s["mde"],
                 s["k_pos"], s["k_neg"], s["k_tie"], s["p_two"], word(s)))
        print("       blocks", " ".join("%+.3f" % b["delta"] for b in s["blocks"]))
    print("gates_pass", out["gates_pass"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
