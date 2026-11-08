"""docs/419: four-arm direction test on sparse_short6 (15 new blocks).

Arms: C control | T priced | M matched random heading | S matched heading BACK
toward the nearest observed cell. Same trigger points for T/M/S.

Primary contrasts: S-C (does walking back earn anything?) and M-S (is randomness
worth more than any move?).

output: results/fourarm_20261111.json (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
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
    sd = st.stdev(ds)
    half = T14 * sd / math.sqrt(n)
    kp = sum(1 for x in ds if x > 0)
    kn = sum(1 for x in ds if x < 0)
    neff = kp + kn
    p1 = tail_ge(kp, neff) if neff else 1.0
    p2 = min(1.0, 2.0 * min(tail_ge(kp, neff), tail_ge(neff - kp, neff))) if neff else 1.0
    return {"pair": f"{a}-{b}", "blocks": per, "mean": mean, "sd": sd,
            "ci95": [mean - half, mean + half], "mde": half,
            "k_pos": kp, "k_neg": kn, "k_tie": n - kp - kn, "n_eff": neff,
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
    src = R / (sys.argv[1] if len(sys.argv) > 1 else "fourarm_rows_20261111.json")
    out_path = R / (sys.argv[2] if len(sys.argv) > 2 else "fourarm_20261111.json")
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads(src.read_text(encoding="utf-8"))["rows"]

    dose = {}
    for arm in ("T", "M", "S"):
        g = [r for r in rows if r["arm"] == arm]
        dose[arm] = {"steps": sum(r["deep_sweep"] for r in g), "lives": len(g),
                     "hit": sum(1 for r in g if r["deep_sweep"] > 0)}
        dose[arm]["share"] = dose[arm]["hit"] / dose[arm]["lives"]

    by = {(r["block"], r["seed"], r["scale"], r["arm"]): r for r in rows}
    g2 = {}
    for arm in ("T", "M", "S"):
        ds = []
        for k, rc in by.items():
            if k[3] != "C":
                continue
            ra = by.get(k[:3] + (arm,))
            if ra is None or ra["deep_sweep"] <= 0:
                continue
            if "acts" in rc and "acts" in ra:
                ds.append(divergence(rc["acts"], ra["acts"]))
        g2[arm] = {"n_pairs": len(ds),
                   "mean": (sum(ds) / len(ds)) if ds else None,
                   "pass": bool(ds) and sum(ds) / len(ds) >= 0.050}

    pairs = {name: stats(rows, a, b) for name, (a, b) in
             (("S-C", ("S", "C")), ("M-S", ("M", "S")), ("T-C", ("T", "C")),
              ("T-S", ("T", "S")), ("M-C", ("M", "C")))}

    out = {"registry": "docs/419", "n_lives": len(rows), "dose": dose, "g2": g2,
           "pairs": pairs,
           "words": {k: word(v) for k, v in pairs.items()},
           "note": "block-level; words per configs/policy_axisA_v7.json (p<0.05 for 显著)"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for arm, v in dose.items():
        print("dose %s steps %d hit %d/%d = %.3f" % (arm, v["steps"], v["hit"], v["lives"], v["share"]))
    for arm, v in g2.items():
        print("G2 %s pairs %d divergence %.3f -> %s"
              % (arm, v["n_pairs"], v["mean"] or 0.0, "PASS" if v["pass"] else "FAIL"))
    for name, s in pairs.items():
        print("%-5s mean %+0.4f sd %.4f ci [%+0.4f,%+0.4f] mde %.4f k=%d+/%d-/%d0 p2=%.4f -> %s"
              % (name, s["mean"], s["sd"], s["ci95"][0], s["ci95"][1], s["mde"],
                 s["k_pos"], s["k_neg"], s["k_tie"], s["p_two"], word(s)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
