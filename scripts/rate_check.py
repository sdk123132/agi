"""docs/431: print totals AND per-step rates side by side, so "N times" has to choose.

AL137/F214: a quantity that grows with lifespan (forages, energy gained, steps)
inflates any "N times" claim made on totals - 6.79x of the forage gap was 2.24x
of lifespan times 3.03x of rate. The repair is not another lint rule (that family
of rules has been patched four times already); it is a tool that never shows the
total without the rate next to it.

usage:
    python scripts/rate_check.py income_probe_20261111.json --metric forage --group alive
    python scripts/rate_check.py income_probe_20261111.json --metric gained --group alive
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("rows_json")
    ap.add_argument("--metric", required=True)
    ap.add_argument("--group", default="alive")
    ap.add_argument("--steps-key", default="steps")
    args = ap.parse_args()

    blob = json.loads((R / args.rows_json).read_text(encoding="utf-8"))
    rows = blob["rows"]
    groups: dict[str, list] = {}
    for r in rows:
        groups.setdefault(str(r.get(args.group)), []).append(r)

    table = {}
    for name, g in sorted(groups.items()):
        total = sum(r[args.metric] for r in g)
        steps = sum(r[args.steps_key] for r in g)
        table[name] = {"n": len(g), "total": total, "steps": steps,
                       "per_step": total / steps if steps else 0.0,
                       "per_life": total / len(g) if g else 0.0}

    names = sorted(table)
    ratios = {}
    if len(names) >= 2:
        a, b = names[0], names[1]
        ratios = {"total_ratio": table[a]["total"] / table[b]["total"]
                  if table[b]["total"] else None,
                  "rate_ratio": table[a]["per_step"] / table[b]["per_step"]
                  if table[b]["per_step"] else None,
                  "steps_ratio": table[a]["steps"] / table[b]["steps"]
                  if table[b]["steps"] else None}

    print(f"metric {args.metric} grouped by {args.group}")
    for name in names:
        t = table[name]
        print(f"  {args.group}={name}: n={t['n']} total={t['total']:.0f} "
              f"steps={t['steps']} per_step={t['per_step']:.4f} per_life={t['per_life']:.1f}")
    if ratios:
        print(f"  ratio {names[0]}/{names[1]}: total {ratios['total_ratio']:.2f}x | "
              f"per-step {ratios['rate_ratio']:.2f}x | steps {ratios['steps_ratio']:.2f}x")
        print("  -> a conclusion may use the per-step ratio; the total ratio is inflated "
              "by the steps ratio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
