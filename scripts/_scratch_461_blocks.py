"""docs/461 -> docs/462: block-level statistics for the marginal_pricing A/B.

Reads results/opp_cost_rows_20261113.json (paired, 48 blocks x 128 lives/arm),
writes results/opp_cost_blocks_20261113.json. Verdict words are NOT chosen here;
this only produces the numbers docs/462 judges with (docs/461 搂4).

output: results/opp_cost_blocks_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T_CRIT = {47: 2.0117}          # 95% two-sided, df=47


def binom_two_sided(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def main() -> int:
    out_path = R / "opp_cost_blocks_20261113.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads((R / "opp_cost_rows_20261113.json").read_text(encoding="utf-8"))["rows"]

    per = {}
    for r in rows:
        b = per.setdefault(r["block"], {"full": [], "marg": [], "diff": 0, "cmp": 0})
        b["full"].append(r["full_alive"])
        b["marg"].append(r["marg_alive"])
        b["diff"] += r["diff_steps"]
        b["cmp"] += r["compared_steps"]

    blocks = []
    for blk, v in sorted(per.items()):
        f = sum(v["full"]) / len(v["full"])
        m = sum(v["marg"]) / len(v["marg"])
        blocks.append({"block": blk, "n": len(v["full"]),
                       "full": round(f, 4), "marg": round(m, 4),
                       "delta": round(m - f, 4),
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

    cmp_steps = sum(r["compared_steps"] for r in rows)
    diff_steps = sum(r["diff_steps"] for r in rows)
    food = sum(r["dose_steps_with_food"] for r in rows)
    mis = sum(r["dose_mispriced"] for r in rows)

    out = {
        "registry": "docs/461 -> docs/462",
        "family": "sparse_short6",
        "blocks": n,
        "lives": len(rows),
        "survival": {"full": round(sum(b["full"] for b in blocks) / n, 4),
                     "marg": round(sum(b["marg"] for b in blocks) / n, 4)},
        "block_delta": {"mean": round(mean, 5), "sd": round(sd, 5), "se": round(se, 5),
                        "t": round(t, 2), "df": n - 1,
                        "ci95": [round(ci[0], 5), round(ci[1], 5)] if ci else None,
                        "mde": round(mde, 5) if mde else None},
        "signs": {"positive": pos, "negative": neg, "tie": tie, "n_eff": n_eff,
                  "p_two_sided": round(binom_two_sided(min(pos, neg), n_eff), 4)},
        "device": {"compared_steps": cmp_steps, "diff_steps": diff_steps,
                   "action_diff_rate": round(diff_steps / max(1, cmp_steps), 4)},
        "dose": {"steps_with_food": food, "mispriced": mis,
                 "share_of_food_steps": round(mis / max(1, food), 4)},
        "per_block": blocks,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("delta mean %+.5f sd %.5f t %.2f ci %s mde %.5f"
          % (mean, sd, t, out["block_delta"]["ci95"], mde))
    print("signs +%d -%d =%d (n_eff %d, p_two %.4f)" % (pos, neg, tie, n_eff, out["signs"]["p_two_sided"]))
    print("device %.4f | dose %.4f" % (out["device"]["action_diff_rate"], out["dose"]["share_of_food_steps"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
