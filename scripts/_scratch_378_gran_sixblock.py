"""docs/378: six-block statistics for the granularity test, block as unit, with MDE.

Combines the 3 original blocks (docs/376) and the 3 extension blocks (docs/377).

output: results/entity_granularity_sixblock_20261109.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
T = 2.570582  # t(0.975, 5)


def main() -> int:
    out_path = R / "entity_granularity_sixblock_20261109.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    a = json.loads((R / "entity_granularity_20261109.json").read_text(encoding="utf-8"))
    b = json.loads((R / "entity_granularity_ext_20261109.json").read_text(encoding="utf-8"))
    blocks = {k: v["delta_coarse_minus_exact"] for k, v in a["blocks"].items()}
    blocks.update({k: v["delta"] for k, v in b["blocks"].items()})
    vals = list(blocks.values())
    n = len(vals)
    mean = sum(vals) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in vals) / (n - 1))
    half = T * sd / math.sqrt(n)
    ci = [mean - half, mean + half]
    mde = half
    n_pos = sum(1 for x in vals if x > 0)
    sign_p = sum(math.comb(n, k) for k in range(n_pos, n + 1)) / 2 ** n
    out = {"registry": "docs/378", "blocks": blocks, "n": n, "mean": mean, "sd": sd,
           "ci95": ci, "mde": mde, "n_positive": n_pos, "sign_p": sign_p,
           "verdict": {"resolvable": bool(abs(mean) >= mde),
                       "ci_excludes_zero": bool(ci[0] > 0 or ci[1] < 0)},
           "rule": "docs/377 section 3: |mean| >= MDE required before any direction claim"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in blocks.items():
        print(k, round(v, 4))
    print("mean %.4f sd %.4f ci [%.4f,%.4f] mde %.4f pos %d/%d p %.3f" % (
        mean, sd, ci[0], ci[1], mde, n_pos, n, sign_p))
    print("verdict", out["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
