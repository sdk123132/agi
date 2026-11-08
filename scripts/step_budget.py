"""docs/439: the step budget as a tool, so no document has to recount it by hand.

docs/438 established that the step ledger closes only when every step is assigned a
kind: steps == sum(kind counts), and the interval count in docs/433 covered only
the steps between two forages.

This tool takes a rows JSON that carries per-life `kinds` (from the v3 probe) and:
  * verifies steps == sum(kinds) for every life (exit 2 on any violation)
  * prints totals, shares, and the survivor/death split
  * prints the "outside intervals" part explicitly: forage steps plus the
    before-first-meal and after-last-meal segments, which is what the older
    composition tables silently omitted

usage: python scripts/step_budget.py interval_probe3_20261112.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("rows_json")
    ap.add_argument("--group", default="alive")
    args = ap.parse_args()

    blob = json.loads((R / args.rows_json).read_text(encoding="utf-8"))
    rows = blob["rows"]
    bad = [r for r in rows if sum(r["kinds"].values()) != r["steps"]]
    if bad:
        print(f"FAIL: {len(bad)} live(s) do not close: kinds sum != steps")
        for r in bad[:3]:
            print("  ", r["block"], r["seed"], r["scale"],
                  "steps", r["steps"], "kinds", sum(r["kinds"].values()))
        return 2

    total_steps = sum(r["steps"] for r in rows)
    kind_tot = {}
    for r in rows:
        for k, v in r["kinds"].items():
            kind_tot[k] = kind_tot.get(k, 0) + v

    print(f"lives {len(rows)} steps {total_steps} — ledger closes for every life")
    for k, v in sorted(kind_tot.items(), key=lambda kv: -kv[1]):
        print(f"  {k:<8} {v:>7}  {v / total_steps:.3f}")
    outside = kind_tot.get("forage", 0)
    print(f"  outside any inter-meal interval: >= {outside} steps "
          f"({outside / total_steps:.3f}) — plus the before-first and after-last segments")

    groups = {}
    for r in rows:
        groups.setdefault(str(r.get(args.group)), []).append(r)
    for name, g in sorted(groups.items()):
        st = sum(r["steps"] for r in g)
        fg = sum(r["kinds"].get("forage", 0) for r in g)
        print(f"  {args.group}={name}: lives {len(g)} steps {st} forage {fg} "
              f"({fg / st:.3f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
