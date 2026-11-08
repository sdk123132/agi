"""docs/455: 452's headroom, recomputed at the block level, plus its coverage.

AL148/F235: room_walk fired 846 steps in 384 lives and replaced 2,741 rest_hold
steps - about 15% of the post-break standing total. It is not the oracle.

AL148/F236: 452 used 3 blocks. Per this project's own rule that is direction only.

This script reports, from the stored rows:
  * coverage: move_full steps vs rest_hold steps replaced
  * block-level deltas of alive(room_walk) - alive(base), 3 blocks, t and CI
  * the life-level paired test for contrast (to show why it looked significant)

output: results/headroom_blocks_20261112.json
"""
from __future__ import annotations

import json
import math
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def t_p(t, df):
    # two-sided via incomplete beta (same helper as cell_compare)
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from cell_compare import t_two_sided_p
    return t_two_sided_p(t, df)


def main() -> int:
    out_path = R / "headroom_blocks_20261112.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    d = json.loads((R / "headroom_probe_20261112.json").read_text(encoding="utf-8"))
    rows = d["rows"]
    base = [r for r in rows if r["arm"] == "base"]
    rw = [r for r in rows if r["arm"] == "room_walk"]

    blocks = sorted({r["block"] for r in rows})
    per_block = []
    for b in blocks:
        gb = [r for r in base if r["block"] == b]
        gr = [r for r in rw if r["block"] == b]
        ab = sum(r["alive"] for r in gb) / len(gb)
        ar = sum(r["alive"] for r in gr) / len(gr)
        per_block.append({"block": b, "n_per_arm": len(gb), "alive_base": ab,
                          "alive_room_walk": ar, "delta_room_minus_base": ar - ab})

    deltas = [p["delta_room_minus_base"] for p in per_block]
    n = len(deltas)
    mean = sum(deltas) / n
    sd = st.stdev(deltas)
    se = sd / math.sqrt(n)
    t = mean / se if se else 0.0
    from cell_compare import t_crit  # noqa: E402
    crit = t_crit(n - 1)
    half = crit * se

    # life-level paired contrast, for the record
    key = lambda r: (r["block"], r["seed"], r["scale"])
    bi = {key(r): r for r in base}
    diffs = [rw[i]["alive"] - bi[key(rw[i])]["alive"] for i in range(len(rw))]
    lm = sum(diffs) / len(diffs)
    ls = st.stdev(diffs)
    lse = ls / math.sqrt(len(diffs))
    lt = lm / lse if lse else 0.0

    out = {"registry": "docs/455",
           "blocks": per_block,
           "block_level": {"n": n, "mean": mean, "sd": sd, "se": se, "t": t,
                           "t_crit": crit, "ci95": [mean - half, mean + half],
                           "p_two_sided": t_p(t, n - 1),
                           "k_pos": sum(1 for x in deltas if x > 0),
                           "k_neg": sum(1 for x in deltas if x < 0)},
           "life_level": {"n": len(diffs), "mean": lm, "se": lse, "t": lt,
                          "p_two_sided": t_p(lt, len(diffs) - 1)},
           "coverage": {"move_full_steps": sum(r["move_full"] for r in rw),
                        "rest_hold_base": sum(r["rest_hold"] for r in base),
                        "rest_hold_room_walk": sum(r["rest_hold"] for r in rw)},
           "note": "delta = alive(room_walk) - alive(base); 3 blocks => direction only"}
    out["coverage"]["replaced"] = (out["coverage"]["rest_hold_base"]
                                   - out["coverage"]["rest_hold_room_walk"])
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for p in per_block:
        print("%-3s base %.3f room_walk %.3f  delta %+0.4f"
              % (p["block"], p["alive_base"], p["alive_room_walk"],
                 p["delta_room_minus_base"]))
    b = out["block_level"]
    print("block level: mean %+0.4f sd %.4f se %.4f t %.2f crit %.3f ci [%+0.4f,%+0.4f] p %.4f"
          % (b["mean"], b["sd"], b["se"], b["t"], b["t_crit"], b["ci95"][0],
             b["ci95"][1], b["p_two_sided"]))
    print("life  level: mean %+0.4f se %.4f t %.2f p %.4f"
          % (lm, lse, lt, out["life_level"]["p_two_sided"]))
    print("coverage: move_full %d | rest_hold %d -> %d (replaced %d)"
          % (out["coverage"]["move_full_steps"], out["coverage"]["rest_hold_base"],
             out["coverage"]["rest_hold_room_walk"], out["coverage"]["replaced"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
