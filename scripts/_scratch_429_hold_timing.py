"""docs/429: join two existing runs to ask whether rest_hold's waiting is well timed.

Both runs used the same design (blocks 949220/949300/949400 x 32 seeds x 4 scales),
so their per-life rows can be joined on (block, seed, scale) without a new life:

  docs/389 rows  : rest, rest_hold, steps, alive
  docs/428 rows  : forage, move, rest, gained, steps, alive

Derived per life:
  waits_per_meal = rest_hold / forage      (how long the agent stands by food per meal)
  meal_rate      = forage / steps
  rest_hold_share= rest_hold / steps

Descriptive only - waiting, foraging and survival are mutually causal.

output: results/hold_timing_20261111.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def med(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


def main() -> int:
    out_path = R / "hold_timing_20261111.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    a = json.loads((R / "rest_branch_mix_rows_20261110.json").read_text(encoding="utf-8"))["rows"]
    b = json.loads((R / "income_probe_20261111.json").read_text(encoding="utf-8"))["rows"]
    key = lambda r: (r["block"], r["seed"], r["scale"])
    bi = {key(r): r for r in b}
    joined = []
    for r in a:
        o = bi.get(key(r))
        if o is None:
            continue
        forage = o["forage"]
        joined.append({"block": r["block"], "seed": r["seed"], "scale": r["scale"],
                       "alive": r["alive"], "steps": r["steps"],
                       "rest": r["rest"], "rest_hold": r["rest_hold"],
                       "forage": forage,
                       "waits_per_meal": (r["rest_hold"] / forage) if forage else None,
                       "meal_rate": (forage / r["steps"]) if r["steps"] else 0.0,
                       "hold_share": (r["rest_hold"] / r["steps"]) if r["steps"] else 0.0})

    usable = [j for j in joined if j["waits_per_meal"] is not None]
    surv = [j for j in usable if j["alive"]]
    dead = [j for j in usable if not j["alive"]]

    def prof(g):
        return None if not g else {
            "n": len(g),
            "median_waits_per_meal": med([j["waits_per_meal"] for j in g]),
            "median_meal_rate": med([j["meal_rate"] for j in g]),
            "median_hold_share": med([j["hold_share"] for j in g]),
            "median_steps": med([j["steps"] for j in g])}

    out = {"registry": "docs/429", "joined_lives": len(joined), "usable": len(usable),
           "dropped_no_meal": len(joined) - len(usable),
           "survivors": prof(surv), "deaths": prof(dead),
           "rows": joined,
           "note": "condition: lives that foraged at least once; both runs share the same blocks/seeds/scales"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print("joined %d lives, usable %d (dropped %d with no meal)"
          % (len(joined), len(usable), out["dropped_no_meal"]))
    for name in ("survivors", "deaths"):
        p = out[name]
        if p:
            print("  %-9s n=%3d waits/meal %s | meal/step %s | hold share %s | steps %s"
                  % (name, p["n"], p["median_waits_per_meal"], p["median_meal_rate"],
                     p["median_hold_share"], p["median_steps"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
