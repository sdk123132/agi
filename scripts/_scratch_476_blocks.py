"""docs/476 -> docs/477: block statistics for the good-spawn A/B and the interaction z.

Reads results/p3_good_spawn_rows_20261113.json, writes results/p3_good_spawn_blocks_20261113.json.
The interaction (M2 in docs/476) compares this delta with docs/469's +0.13105 (SE 0.01254).

output: results/p3_good_spawn_blocks_20261113.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T_CRIT = {30: 2.0423}
BAD_MEAN, BAD_SE = 0.13105, 0.06984 / math.sqrt(31)


def binom_two(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    total = sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1))
    return min(1.0, 2 * total / 2 ** n)


def main() -> int:
    out_path = R / "p3_good_spawn_blocks_20261113.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads((R / "p3_good_spawn_rows_20261113.json").read_text(encoding="utf-8"))["rows"]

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
    z = (BAD_MEAN - mean) / math.sqrt(BAD_SE ** 2 + se ** 2)
    out = {
        "registry": "docs/476 -> docs/477",
        "family": "sparse_short6", "subgroup": "n10>=2",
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
        "interaction": {"bad_mean": BAD_MEAN, "bad_se": round(BAD_SE, 5),
                        "good_mean": round(mean, 5), "good_se": round(se, 5),
                        "z": round(z, 2)},
        "per_block": blocks,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("delta mean %+.5f sd %.5f t %.2f ci %s mde %.5f"
          % (mean, sd, out["block_delta"]["t"], out["block_delta"]["ci95"],
             out["block_delta"]["mde"]))
    print("signs +%d -%d =%d p_two %.5f | device %.4f"
          % (pos, neg, tie, out["signs"]["p_two_sided"], out["device"]["action_diff_rate"]))
    print("interaction z %.2f (bad %+.4f se %.4f | good %+.4f se %.4f)"
          % (z, BAD_MEAN, BAD_SE, mean, se))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
