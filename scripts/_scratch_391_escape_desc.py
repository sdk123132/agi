"""docs/391 descriptive follow-up: how hard the escape fired, and who died with it.

Reads results/stuck_escape_rows_20261110.json (no new lives) and writes
results/stuck_escape_desc_20261110.json.

Units: an escape step REPLACES a fallback rest step, so the incremental energy
cost is move_energy_cost * stride = 1.5 per step, not step_cost = 2.5.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"

MOVE_COST = 1.5
STRIDE = 1.0


def main() -> int:
    out_path = R / "stuck_escape_desc_20261110.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads((R / "stuck_escape_rows_20261110.json").read_text(encoding="utf-8"))["rows"]
    T = [r for r in rows if r["arm"] == "T"]
    C = [r for r in rows if r["arm"] == "C"]
    esc = sorted(r["escape"] for r in T)
    n = len(esc)

    def q(p):
        return esc[min(n - 1, int(p * n))]

    buckets = [(0, 0), (1, 5), (6, 15), (16, 10 ** 9)]
    by_bucket = []
    for lo, hi in buckets:
        g = [r for r in T if lo <= r["escape"] <= hi]
        by_bucket.append({"lo": lo, "hi": None if hi > 10 ** 8 else hi, "n": len(g),
                          "alive": (sum(r["alive"] for r in g) / len(g)) if g else None,
                          "steps": (sum(r["steps"] for r in g) / len(g)) if g else None})

    esc_steps = sum(esc)
    out = {
        "n_T": n, "n_C": len(C),
        "escape_mean": esc_steps / n, "escape_median": q(0.5), "escape_p90": q(0.9),
        "escape_max": esc[-1],
        "lives_with_escape": sum(1 for x in esc if x > 0) / n,
        "escape_steps_total": esc_steps,
        "incremental_energy_total": esc_steps * MOVE_COST * STRIDE,
        "incremental_energy_per_life": esc_steps * MOVE_COST * STRIDE / n,
        "alive_all_T": sum(r["alive"] for r in T) / n,
        "alive_all_C": sum(r["alive"] for r in C) / len(C),
        "steps_mean_T": sum(r["steps"] for r in T) / n,
        "steps_mean_C": sum(r["steps"] for r in C) / len(C),
        "by_escape_bucket": by_bucket,
        "note": "condition for every bucket: treatment lives only, sparse_short6, 9 blocks",
    }
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("escapes/life mean %.2f median %d p90 %d max %d | any %.3f"
          % (out["escape_mean"], out["escape_median"], out["escape_p90"],
             out["escape_max"], out["lives_with_escape"]))
    print("incremental energy per life %.1f (total %.0f)" % (
        out["incremental_energy_per_life"], out["incremental_energy_total"]))
    print("alive T %.3f C %.3f | steps T %.1f C %.1f" % (
        out["alive_all_T"], out["alive_all_C"], out["steps_mean_T"], out["steps_mean_C"]))
    for b in by_bucket:
        print("  escapes %d..%s n=%d alive %.3f steps %.1f" % (
            b["lo"], b["hi"], b["n"], b["alive"], b["steps"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
