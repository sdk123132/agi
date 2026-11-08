"""docs/478 -> docs/479: block statistics for the middle bucket + the three-point table.

Reads results/p3_mid_spawn_rows_20261113.json, writes results/p3_mid_spawn_blocks_20261113.json,
and prints the three-point dose-response with docs/469 (n10=0) and docs/477 (n10>=2).

output: results/p3_mid_spawn_blocks_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T_CRIT = {30: 2.0423}
POINTS = {"n10=0": (0.13105, 0.06984 / math.sqrt(31)),
          "n10>=2": (0.06099, 0.08223 / math.sqrt(31))}


def binom_two(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n)


def main() -> int:
    out_path = R / "p3_mid_spawn_blocks_20261113.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads((R / "p3_mid_spawn_rows_20261113.json").read_text(encoding="utf-8"))["rows"]

    per = {}
    for r in rows:
        b = per.setdefault(r["block"], {"base": [], "p3": []})
        b["base"].append(r["base_alive"])
        b["p3"].append(r["p3_alive"])

    blocks = []
    for blk in sorted(per):
        v = per[blk]
        b = sum(v["base"]) / len(v["base"])
        p = sum(v["p3"]) / len(v["p3"])
        blocks.append({"block": blk, "n": len(v["base"]), "base": round(b, 4),
                       "p3": round(p, 4), "delta": round(p - b, 4)})

    d = [b["delta"] for b in blocks]
    n = len(d)
    mean = sum(d) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1))
    se = sd / math.sqrt(n)
    tc = T_CRIT[n - 1]
    pos, neg, tie = (sum(1 for x in d if x > 0), sum(1 for x in d if x < 0),
                     sum(1 for x in d if x == 0))
    z0 = (mean - POINTS["n10=0"][0]) / math.sqrt(POINTS["n10=0"][1] ** 2 + se ** 2)
    z2 = (mean - POINTS["n10>=2"][0]) / math.sqrt(POINTS["n10>=2"][1] ** 2 + se ** 2)
    out = {
        "registry": "docs/478 -> docs/479",
        "family": "sparse_short6", "subgroup": "n10=1",
        "blocks": n, "pairs": len(rows),
        "survival": {"base": round(sum(b["base"] for b in blocks) / n, 4),
                     "p3": round(sum(b["p3"] for b in blocks) / n, 4)},
        "block_delta": {"mean": round(mean, 5), "sd": round(sd, 5), "se": round(se, 5),
                        "t": round(mean / se, 2), "df": n - 1,
                        "ci95": [round(mean - tc * se, 5), round(mean + tc * se, 5)],
                        "mde": round(tc * sd / math.sqrt(n), 5)},
        "signs": {"positive": pos, "negative": neg, "tie": tie,
                  "p_two_sided": round(binom_two(min(pos, neg), pos + neg), 5)},
        "device": {"action_diff_rate": round(sum(r["diff"] for r in rows)
                                             / max(1, sum(r["compared"] for r in rows)), 4)},
        "vs_ends": {"z_vs_n10_0": round(z0, 2), "z_vs_n10_ge2": round(z2, 2)},
        "per_block": blocks,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("delta mean %+.5f sd %.5f t %.2f ci %s mde %.5f"
          % (mean, sd, out["block_delta"]["t"], out["block_delta"]["ci95"],
             out["block_delta"]["mde"]))
    print("signs +%d -%d =%d p_two %.5f | device %.4f"
          % (pos, neg, tie, out["signs"]["p_two_sided"], out["device"]["action_diff_rate"]))
    print("z vs n10=0: %.2f | z vs n10>=2: %.2f" % (z0, z2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
