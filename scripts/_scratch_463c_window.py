"""docs/463 (v3): is "4 sources vs 1" a cause or just more exposure time?

Survivors live 300 steps, deaths ~132, so counting distinct sources over the whole
life confounds supply with time. This re-cuts the same rows at fixed windows
(first 50 / 100 steps) so both groups get the same exposure.

input:  results/meal_source_v2_20261113.json (read-only)
output: results/meal_source_window_20261113.json (refuses to overwrite)
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def q(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, int(round(p * (len(xs) - 1)))))]


def stat(rows, window):
    g = [r for r in rows if r["steps"] >= window]      # both groups get the full window
    src = [len({m["eid"] for m in r["meals"] if m["t"] <= window}) for r in g]
    meals = [sum(1 for m in r["meals"] if m["t"] <= window) for r in g]
    return {"lives": len(g),
            "sources_median": q(src, 0.5), "sources_mean": round(sum(src) / len(src), 2),
            "meals_median": q(meals, 0.5),
            "share_with_2plus_sources": round(sum(1 for x in src if x >= 2) / len(src), 4),
            "share_with_0_meals": round(sum(1 for x in meals if x == 0) / len(meals), 4)}


def main() -> int:
    out_path = R / "meal_source_window_20261113.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2
    rows = json.loads((R / "meal_source_v2_20261113.json").read_text(encoding="utf-8"))["rows"]
    alive = [r for r in rows if r["alive"]]
    dead = [r for r in rows if not r["alive"]]
    out = {"registry": "docs/463", "windows": {}}
    for w in (50, 100, 120):
        out["windows"][str(w)] = {"survivors": stat(alive, w), "deaths": stat(dead, w)}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for w, v in out["windows"].items():
        a, d = v["survivors"], v["deaths"]
        print("window %3s | survivors n=%3d src %s (>=2: %.2f) meals %s | deaths n=%3d src %s (>=2: %.2f) meals %s"
              % (w, a["lives"], a["sources_median"], a["share_with_2plus_sources"], a["meals_median"],
                 d["lives"], d["sources_median"], d["share_with_2plus_sources"], d["meals_median"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
