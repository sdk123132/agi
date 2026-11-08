"""docs/440: recompute the interval identity with the correct formula.

AL142/F223: interval_probe2 recorded `identity: steps == comp + meals + first_forage
+ trailing`, and `comp` already contains the pre-first-meal and post-last-meal
steps - so the extra two terms were pure double counting. Deviations were all
negative, 384 of 384.

The correct identity has no free parameter:

    steps == comp + meals

(the non-forage steps plus the forage steps). results/ is append-only, so this
writes a corrected artefact beside the original.

output: results/interval_probe2_fixed_20261112.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def main() -> int:
    out_path = R / "interval_probe2_fixed_20261112.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    src = json.loads((R / "interval_probe2_20261112.json").read_text(encoding="utf-8"))
    rows = src["rows"]

    deviations, ok = [], 0
    for r in rows:
        rhs = r["comp"] + r["meals"]
        deviations.append(r["steps"] - rhs)
        if r["steps"] == rhs:
            ok += 1

    def med(xs):
        xs = sorted(xs)
        return xs[len(xs) // 2] if xs else None

    surv = [r for r in rows if r["alive"]]
    dead = [r for r in rows if not r["alive"]]

    def trailing(g):
        return {"n": len(g),
                "median_steps_after_last_meal": med([r["trailing"] for r in g]),
                "mean_steps_after_last_meal":
                    (sum(r["trailing"] for r in g) / len(g)) if g else None}

    out = {"registry": "docs/440", "supersedes_identity":
           "steps == comp + meals + first_forage + trailing (wrong: double counts)",
           "identity": "steps == comp + meals",
           "lives": len(rows), "identity_holds": ok,
           "identity_violations": len(rows) - ok,
           "max_abs_deviation": max(abs(d) for d in deviations),
           "sign_of_deviation": "all zero" if all(d == 0 for d in deviations) else "mixed",
           "survivors": trailing(surv), "deaths": trailing(dead),
           "note": "trailing = steps after the last meal; it is the third term docs/436 "
                   "lacked, and AL142 measured it as 31.6 (survivors) / 70.5 (deaths)"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"identity steps == comp + meals: {ok}/{len(rows)} hold, "
          f"max |dev| {out['max_abs_deviation']}")
    for name, v in (("survivors", out["survivors"]), ("deaths", out["deaths"])):
        print(f"  {name}: steps after last meal median {v['median_steps_after_last_meal']} "
              f"mean {v['mean_steps_after_last_meal']:.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
