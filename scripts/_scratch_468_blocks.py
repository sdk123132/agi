"""docs/468 -> docs/469: block-level statistics for the P3-in-worst-spawn A/B.

Reads results/p3_worst_spawn_rows_20261113.json (31 blocks x 16 seeds x 4 scales,
paired arms in one process), writes results/p3_worst_spawn_blocks_20261113.json.
Judgement stays in docs/469; this only produces the numbers.

output: results/p3_worst_spawn_blocks_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T_CRIT = {30: 2.0423}


def binom_two(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def main() -> int:
    out_path = R / "p3_worst_spawn_blocks_20261113.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads((R / "p3_worst_spawn_rows_20261113.json").read_text(encoding="utf-8"))["rows"]

    per = {}
    for r in rows:
        b = per.setdefault(r["block"], {"base": [], "p3": [], "diff": 0, "cmp": 0})
        b["base"].append(r["base_alive"])
        b["p3"].append(r["p3_alive"])
        b["diff"] += r["diff"]
        b["cmp"] += r["compared"]

    blocks = []
    for blk in sorted(per):
        v = per[blk]
        b = sum(v["base"]) / len(v["base"])
        p = sum(v["p3"]) / len(v["p3"])
        blocks.append({"block": blk, "n": len(v["base"]),
                       "base": round(b, 4), "p3": round(p, 4), "delta": round(p - b, 4),
                       "action_diff_rate": round(v["diff"] / max(1, v["cmp"]), 4)})

    d = [b["delta"] for b in blocks]
    n = len(d)
    mean = sum(d) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1))
    se = sd / math.sqrt(n)
    t = mean / se if se else None
    tc = T_CRIT.get(n - 1)
    ci = [mean - tc * se, mean + tc * se] if tc else None
    pos = sum(1 for x in d if x > 0)
    neg = sum(1 for x in d if x < 0)
    tie = sum(1 for x in d if x == 0)
    n_eff = pos + neg
    mde = tc * sd / math.sqrt(n) if tc else None
    base = sum(b["base"] for b in blocks) / n
    p3 = sum(b["p3"] for b in blocks) / n
    cmp_steps = sum(r["compared"] for r in rows)
    diff_steps = sum(r["diff"] for r in rows)

    out = {
        "registry": "docs/468 -> docs/469",
        "family": "sparse_short6", "subgroup": "n10=0",
        "blocks": n, "lives": len(rows),
        "survival": {"base": round(base, 4), "p3": round(p3, 4)},
        "block_delta": {"mean": round(mean, 5), "sd": round(sd, 5), "se": round(se, 5),
                        "t": round(t, 2), "df": n - 1,
                        "ci95": [round(ci[0], 5), round(ci[1], 5)] if ci else None,
                        "mde": round(mde, 5) if mde else None},
        "signs": {"positive": pos, "negative": neg, "tie": tie, "n_eff": n_eff,
                  "p_two_sided": round(binom_two(min(pos, neg), n_eff), 5)},
        "device": {"compared_steps": cmp_steps, "diff_steps": diff_steps,
                   "action_diff_rate": round(diff_steps / max(1, cmp_steps), 4)},
        "per_block": blocks,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("delta mean %+.5f sd %.5f t %.2f ci %s mde %.5f"
          % (mean, sd, t, out["block_delta"]["ci95"], mde))
    print("signs +%d -%d =%d (n_eff %d, p_two %.5f)"
          % (pos, neg, tie, n_eff, out["signs"]["p_two_sided"]))
    print("base %.4f p3 %.4f | device %.4f" % (base, p3, out["device"]["action_diff_rate"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
