"""docs/371: six-block statistics for sparse_short6 P3, with the block as the unit.

Reads the three existing result files, extracts per-block deltas, and reports the
block-level mean/SD/t CI and the sign test. No new lives.

output: results/p3_sixblock_20261109.json  (refuses to overwrite)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T975 = {3: 2.776445, 5: 2.570582}


def main() -> int:
    out_path = R / "p3_sixblock_20261109.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2

    blocks = {}
    a = json.loads((R / "p3_replication_20261109.json").read_text(encoding="utf-8"))
    for tag, v in a["blocks"].items():
        blocks[tag] = v["delta"]
    b = json.loads((R / "p3_newband_20261109.json").read_text(encoding="utf-8"))
    for tag, v in b["blocks"].items():
        blocks[tag] = v["delta"]
    c = json.loads((R / "p3_thirdband_20261109.json").read_text(encoding="utf-8"))
    for tag, v in c["blocks"].items():
        blocks[tag] = v["delta"]

    vals = list(blocks.values())
    n = len(vals)
    mean = sum(vals) / n
    var = sum((x - mean) ** 2 for x in vals) / (n - 1)
    sd = math.sqrt(var)
    t = T975[n - 1]
    half = t * sd / math.sqrt(n)
    ci = [mean - half, mean + half]
    n_pos = sum(1 for x in vals if x > 0)
    sign_p = sum(math.comb(n, k) for k in range(n_pos, n + 1)) / (2 ** n)

    out = {"registry": "docs/371", "family": "sparse_short6",
           "blocks": blocks, "n_blocks": n,
           "mean": mean, "sd": sd, "t": t,
           "ci95": ci, "n_positive": n_pos, "sign_test_p_one_sided": sign_p,
           "verdict": {"S1_direction": bool(n_pos >= n - 1),
                       "S2_lower_above_zero": bool(ci[0] > 0),
                       "S3_sign_p": bool(sign_p < 0.05),
                       "S4_device": bool(c.get("device_ok", False))}}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in blocks.items():
        print(k, round(v, 4))
    print("mean %.4f sd %.4f ci [%.4f, %.4f] pos %d/%d sign_p %.4f" % (
        mean, sd, ci[0], ci[1], n_pos, n, sign_p))
    print("verdict", out["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
