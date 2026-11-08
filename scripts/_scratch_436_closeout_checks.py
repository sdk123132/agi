"""docs/436: reproduction of AL139's two arithmetic findings on our own JSONs.

F217: docs/433 reported the interval composition (1.21 vs 1.30) as if it were the
      interval LENGTH. Length is steps/intervals; coverage is composition/length.
F219: docs/434's no_target share was not divided by exposure; inside the death
      group it should correlate negatively with lifespan if it is an exposure
      artefact.

output: results/closeout_checks_20261112.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs) ** 0.5
    dy = sum((y - my) ** 2 for y in ys) ** 0.5
    return num / (dx * dy) if dx and dy else None


def main() -> int:
    out_path = R / "closeout_checks_20261112.json"
    if out_path.exists():
        print("REFUSING to overwrite", out_path)
        return 2

    iv = json.loads((R / "interval_probe_20261112.json").read_text(encoding="utf-8"))
    tr = json.loads((R / "transition_probe_20261112.json").read_text(encoding="utf-8"))

    # F217: length vs composition, per group
    f217 = {}
    for name in ("survivors", "deaths"):
        rows = [r for r in iv["rows"] if bool(r["alive"]) == (name == "survivors")]
        steps = sum(r["steps"] for r in rows)
        n_int = sum(len(r["intervals"]) for r in rows)
        comp = sum(sum(iv_) for r in rows for iv_ in r["intervals"])
        f217[name] = {"steps": steps, "intervals": n_int,
                      "steps_per_interval": steps / n_int if n_int else None,
                      "composition_sum": comp / n_int if n_int else None,
                      "coverage": (comp / steps) if steps else None}

    # F219: within-group correlation between lifespan and no_target share
    def share(r):
        mv = r["aligned"] + r["misaligned"] + r["no_target"]
        return r["no_target"] / mv if mv else None

    f219 = {}
    for name in ("survivors", "deaths", "all"):
        rows = tr["rows"] if name == "all" else [
            r for r in tr["rows"] if bool(r["alive"]) == (name == "survivors")]
        pts = [(r["steps"], share(r)) for r in rows if share(r) is not None]
        f219[name] = {"n": len(pts),
                      "r_steps_vs_no_target_share": pearson([p[0] for p in pts],
                                                            [p[1] for p in pts])}

    out = {"registry": "docs/436", "F217_length_vs_composition": f217,
           "F219_exposure_correlation": f219,
           "note": "F217: composition is not length; F219: a share must be divided by exposure"}
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    for name, v in f217.items():
        print("%-9s steps %d intervals %d -> %.2f steps/interval | composition %.2f | coverage %.2f"
              % (name, v["steps"], v["intervals"], v["steps_per_interval"],
                 v["composition_sum"], v["coverage"]))
    for name, v in f219.items():
        r = v["r_steps_vs_no_target_share"]
        print("%-9s n=%d  r(lifespan, no_target share) = %s"
              % (name, v["n"], "undefined (lifespan constant)" if r is None else "%.3f" % r))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
