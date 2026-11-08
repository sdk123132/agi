"""docs/473 -> docs/474: block statistics + triggered-subset readout for the rule A/B.

The pre-registered trigger gate (0.15-0.25) is checked in docs/474, not here; this
script only produces numbers, including the descriptive ones (which must NOT be quoted
as a verdict if the gate fails).

output: results/rule_ab_blocks_20261113.json  (refuses to overwrite)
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


def stats(deltas):
    n = len(deltas)
    mean = sum(deltas) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in deltas) / (n - 1))
    se = sd / math.sqrt(n)
    t = mean / se if se else None
    tc = T_CRIT.get(n - 1, 2.0423)
    return {"n": n, "mean": round(mean, 5), "sd": round(sd, 5), "t": round(t, 2),
            "ci95": [round(mean - tc * se, 5), round(mean + tc * se, 5)],
            "mde": round(tc * sd / math.sqrt(n), 5),
            "positive": sum(1 for x in deltas if x > 0),
            "negative": sum(1 for x in deltas if x < 0),
            "tie": sum(1 for x in deltas if x == 0)}


def main() -> int:
    out_path = R / "rule_ab_blocks_20261113.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads((R / "rule_ab_rows_20261113.json").read_text(encoding="utf-8"))["rows"]

    per = {}
    for r in rows:
        b = per.setdefault(r["block"], {"base": [], "rule": [], "trig": []})
        b["base"].append(r["base_alive"])
        b["rule"].append(r["rule_alive"])
        if r["triggered"] == 1:
            b["trig"].append((r["base_alive"], r["rule_alive"]))

    blocks, trig_deltas = [], []
    for blk in sorted(per):
        v = per[blk]
        b = sum(v["base"]) / len(v["base"])
        p = sum(v["rule"]) / len(v["rule"])
        blocks.append({"block": blk, "n": len(v["base"]),
                       "base": round(b, 4), "rule": round(p, 4), "delta": round(p - b, 4),
                       "triggered": len(v["trig"])})
        if v["trig"]:
            tb = sum(x[0] for x in v["trig"]) / len(v["trig"])
            tr = sum(x[1] for x in v["trig"]) / len(v["trig"])
            trig_deltas.append(tr - tb)

    d = [b["delta"] for b in blocks]
    trig_rows = [r for r in rows if r["triggered"] == 1]
    non_trig = [r for r in rows if r["triggered"] != 1]
    out = {
        "registry": "docs/473 -> docs/474",
        "blocks": len(blocks),
        "pairs": len(rows),
        "trigger_rate": round(len(trig_rows) / len(rows), 4),
        "survival": {"base": round(sum(r["base_alive"] for r in rows) / len(rows), 4),
                     "rule": round(sum(r["rule_alive"] for r in rows) / len(rows), 4)},
        "block_delta": stats(d),
        "triggered_subset": {
            "pairs": len(trig_rows),
            "base": round(sum(r["base_alive"] for r in trig_rows) / len(trig_rows), 4),
            "rule": round(sum(r["rule_alive"] for r in trig_rows) / len(trig_rows), 4),
            "action_diff_rate": round(sum(r["diff"] for r in trig_rows)
                                      / max(1, sum(r["compared"] for r in trig_rows)), 4),
            "blocks_with_any_trigger": len(trig_deltas),
            "block_delta": stats(trig_deltas) if len(trig_deltas) > 1 else None,
        },
        "untriggered_subset": {
            "pairs": len(non_trig),
            "base": round(sum(r["base_alive"] for r in non_trig) / len(non_trig), 4),
            "rule": round(sum(r["rule_alive"] for r in non_trig) / len(non_trig), 4),
        },
        "per_block": blocks,
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("trigger rate %.4f | survival base %.4f rule %.4f"
          % (out["trigger_rate"], out["survival"]["base"], out["survival"]["rule"]))
    print("block delta %s" % out["block_delta"])
    ts = out["triggered_subset"]
    print("triggered: n=%d base %.4f rule %.4f diff %.4f | blocks %d %s"
          % (ts["pairs"], ts["base"], ts["rule"], ts["action_diff_rate"],
             ts["blocks_with_any_trigger"], ts["block_delta"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
