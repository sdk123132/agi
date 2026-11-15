"""docs/1026 section 2.1: the 256-arm grid, generated programmatically.

Axes (Cartesian product 8x2x2x4x2 = 256):
  frontier_pick   in {value,nearest,farthest,cells,lanes,lanes_nearest,rate,rate_rt}
  marginal_pricing in {True, False}
  plan            in {True, False}
  sweep_cutoff    in {0.95, 0.85, 0.75, 0.65}   (frozen in docs/1026 section 2.1)
  deep_sweep      in {True, False}               (only added axis; mode fixed "priced")
Fixed: harvest_first=True (v0.15 adopted, docs/1023); every other constructor
parameter stays at its default.

Writes results/enum1026_grid.json (the machine-readable full table; the doc's
axis table + this product rule determine it uniquely).

Run: .venv/Scripts/python.exe scripts/enum1026_grid.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PICKS = ("value", "nearest", "farthest", "cells", "lanes", "lanes_nearest",
         "rate", "rate_rt")
MPS = (True, False)
PLANS = (True, False)
CUTS = (0.95, 0.85, 0.75, 0.65)
DS = (False, True)
REF = "fpcells_mp1_pl1_sc95_ds0"


def arm_name(pick, mp, pl, cut, ds):
    return f"fp{pick}_mp{int(mp)}_pl{int(pl)}_sc{round(cut * 100):02d}_ds{int(ds)}"


def build():
    arms = []
    for pick in PICKS:
        for mp in MPS:
            for pl in PLANS:
                for cut in CUTS:
                    for ds in DS:
                        arms.append({
                            "name": arm_name(pick, mp, pl, cut, ds),
                            "kwargs": dict(plan=pl, marginal_pricing=mp,
                                           frontier_pick=pick, sweep_cutoff=cut,
                                           deep_sweep=ds, harvest_first=True),
                        })
    return arms


def main():
    arms = build()
    names = [a["name"] for a in arms]
    assert len(arms) == 256, len(arms)
    assert len(set(names)) == 256, "duplicate arm names"
    assert REF in names, "reference arm missing"
    ref = next(a for a in arms if a["name"] == REF)
    assert ref["kwargs"] == dict(plan=True, marginal_pricing=True,
                                 frontier_pick="cells", sweep_cutoff=0.95,
                                 deep_sweep=False, harvest_first=True), \
        "reference arm kwargs != v0.15 explicit config"
    out = {
        "doc": "docs/1026",
        "axes": {"frontier_pick": list(PICKS), "marginal_pricing": list(MPS),
                 "plan": list(PLANS), "sweep_cutoff": list(CUTS),
                 "deep_sweep": list(DS)},
        "fixed": {"harvest_first": True, "deep_sweep_mode": "priced"},
        "n_arms": len(arms),
        "reference_arm": REF,
        "arms": arms,
    }
    dst = ROOT / "results/enum1026_grid.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"enum1026_grid: {len(arms)} arms -> {dst}")
    print("reference:", REF, ref["kwargs"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
