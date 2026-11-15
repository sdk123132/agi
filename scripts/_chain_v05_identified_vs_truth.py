"""docs/963 claims tau and r are "identified". Check every bracket against the truth.

The frozen world (src/viability_agi/episode.py make_world) is the ground truth. An
identified bracket that EXCLUDES the true value is not a narrow estimate -- it is a
false one, and no accuracy number computed downstream of it can rescue it.

Offline. Reads the certification artifact, runs no worlds.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.episode import make_world  # noqa: E402

def newest_art():
    cands = sorted((ROOT / "results").glob("chain_mech_2196000_v05*_20261112.json"),
                   key=lambda p: p.stat().st_mtime)
    if not cands:
        raise SystemExit("no chain_mech_2196000_v05* artifact found")
    return cands[-1]


OUT = ROOT / "results/chain_v05_identified_vs_truth_20261112.json"
TOL = 1e-9


def truth_table():
    cfg = make_world(2196060)
    return {
        "sensor_tolerance": ("sensor_noise_std", cfg.sensor_noise_std),
        "interaction_radius": ("interaction_radius", cfg.interaction_radius),
        "sensor_radius": ("sensor_radius", cfg.sensor_radius),
        "max_energy": ("max_energy", cfg.max_energy),
        "max_integrity": ("max_integrity", cfg.max_integrity),
        "max_move_distance": ("max_move_distance", cfg.max_move_distance),
        "move_cost": ("move_energy_cost", cfg.move_energy_cost),
        "passive": ("passive_energy_cost", cfg.passive_energy_cost),
        "rest_gain": ("rest_energy_gain", cfg.rest_energy_gain),
        "forage_cap": ("forage_energy_gain", cfg.forage_energy_gain),
        "hazard_damage": ("hazard_damage", cfg.hazard_damage),
        "world_width": ("width", cfg.width),
        "world_height": ("height", cfg.height),
        # derived: the device defines these as r -+ tau
        "gate_hit_edge": ("interaction_radius - sensor_noise_std",
                          cfg.interaction_radius - cfg.sensor_noise_std),
        "gate_miss_edge": ("interaction_radius + sensor_noise_std",
                           cfg.interaction_radius + cfg.sensor_noise_std),
    }


def main():
    art_path = newest_art()
    art = json.loads(art_path.read_text(encoding="utf-8"))
    print("artifact:", art_path.name)
    print("artifact top-level keys:", sorted(art))
    learner = art.get("learner") or {}
    params = learner.get("params") or art.get("params") or {}
    if isinstance(params, dict) and "params" in params:
        params = params["params"]
    print("params container type:", type(params).__name__, "n=", len(params))

    truth = truth_table()
    rows = []
    items = params.items() if isinstance(params, dict) else [
        (p.get("name"), p) for p in params]
    for name, p in items:
        if not isinstance(p, dict):
            continue
        lo, hi = p.get("lo"), p.get("hi")
        src, tv = truth.get(name, (None, None))
        if tv is None:
            rows.append({"param": name, "lo": lo, "hi": hi, "truth": None,
                         "status": "no_ground_truth_mapped"})
            continue
        lo_f = -float("inf") if lo is None else float(lo)
        hi_f = float("inf") if hi is None else float(hi)
        inside = lo_f - TOL <= tv <= hi_f + TOL
        identified = bool(p.get("identified")) or (
            lo is not None and hi is not None and abs(hi_f - lo_f) <= TOL)
        ratio = None
        if not inside:
            if tv > hi_f and hi_f > 0:
                ratio = tv / hi_f
            elif tv < lo_f and tv > 0:
                ratio = lo_f / tv
        rows.append({
            "param": name, "truth_source": src, "truth": tv,
            "lo": lo, "hi": hi, "contains_truth": inside,
            "claimed_identified": identified,
            "truth_over_claimed_hi": ratio,
            "status": ("FALSE_bracket_excludes_truth" if not inside else
                       ("ok_identified" if identified else "ok_unidentified")),
        })

    bad = [r for r in rows if r["status"] == "FALSE_bracket_excludes_truth"]
    bad_id = [r for r in bad if r["claimed_identified"]]
    report = {
        "check": "docs/963 identified brackets vs the frozen world's ground truth",
        "artifact": art_path.name,
        "ground_truth_source": "src/viability_agi/episode.py make_world(2196060)",
        "n_params": len(rows),
        "n_excludes_truth": len(bad),
        "n_excludes_truth_AND_claimed_identified": len(bad_id),
        "rows": rows,
        "verdict": (
            "UNSOUND: at least one bracket declared identified excludes the true "
            "value. Accuracy computed downstream cannot repair a false bracket."
            if bad_id else
            ("some brackets exclude truth but none is declared identified"
             if bad else "every mapped bracket contains the truth")),
    }
    print("\n=== identified brackets vs truth")
    for r in rows:
        print(f"  {r['param']:<22} lo={str(r['lo']):<12} hi={str(r['hi']):<12} "
              f"truth={str(r['truth']):<10} {r['status']}"
              + (f"  truth/hi={r['truth_over_claimed_hi']:.4f}"
                 if r.get("truth_over_claimed_hi") else ""))
    print(f"\n  excludes truth: {len(bad)}  of which declared identified: {len(bad_id)}")
    print("  verdict:", report["verdict"])
    tag = art_path.stem.replace("chain_mech_", "").replace("_20261112", "")
    out = ROOT / f"results/chain_v05_identified_vs_truth_{tag}_20261112.json"
    if out.exists():
        raise SystemExit(f"REFUSING to overwrite {out.name}")
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out.name)


if __name__ == "__main__":
    main()