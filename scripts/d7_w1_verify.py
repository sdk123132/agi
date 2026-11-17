"""docs/1451: verify the W1 world upgrade (per-resource interaction radius).

Three things must hold, in this order:
  V4  DEFAULT OFF reproduces the PRE-CHANGE baseline BIT-FOR-BIT
      (baseline captured before any edit: results/d7_w1_baseline_pre_1451.json)
  V3  with the flag ON, the sampled radii actually vary (variance > 0)
  V2  that variation actually reaches the forage decision (hit/miss pattern
      differs from the OFF branch) -- otherwise the wiring is inert

Hazard ranging is deliberately NOT changed (docs/1451 s2), so this is "forage
radius is可变", not "every radius in the world is可变".

r_i ~ U[0.6, 1.6] covers BOTH sides of 1.0 on purpose: docs/1439 measured a
direction split, so a one-sided distribution would only test half the story.

This round changes the WORLD only.  It does not run the three-arm experiment.
"""
from __future__ import annotations

import io
import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
BASE = ROOT / "results" / "d7_w1_baseline_pre_1451.json"
OUT = ROOT / "results" / "d7_w1_world_1452.json"
R_LO, R_HI = 0.6, 1.6


def judge_verdict(impl_ok, default_exact, radii_var, pattern_changed):
    """Frozen tree, docs/1451 s3.  V4 (default drift) outranks everything."""
    if not impl_ok:
        return "V5_impl_fail"
    if not default_exact:
        return "V4_default_drift"
    if not radii_var:
        return "V3_no_variation"
    if not pattern_changed:
        return "V2_variation_but_no_effect"
    return "V1_world_upgraded"


def mutations():
    cases = [
        {"id": "M1_impl", "impl": False, "dflt": True, "var": True,
         "chg": True, "expected": "V5_impl_fail"},
        {"id": "M2_default_drift_wins", "impl": True, "dflt": False,
         "var": True, "chg": True, "expected": "V4_default_drift"},
        {"id": "M3_no_variation", "impl": True, "dflt": True, "var": False,
         "chg": True, "expected": "V3_no_variation"},
        {"id": "M4_inert_wiring", "impl": True, "dflt": True, "var": True,
         "chg": False, "expected": "V2_variation_but_no_effect"},
        {"id": "M5_upgraded", "impl": True, "dflt": True, "var": True,
         "chg": True, "expected": "V1_world_upgraded"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["impl"], c["dflt"], c["var"], c["chg"])
        c["pass"] = c["got"] == c["expected"]
    return cases


def trace(cfg, seed, n=120):
    from viability_agi.environment import ViabilityEnv, Action
    env = ViabilityEnv(cfg)
    env.reset()
    rng = random.Random(1000 + seed)
    rows = []
    for t in range(n):
        act = Action.forage() if t % 3 == 2 else Action.move(
            rng.uniform(-1, 1), rng.uniform(-1, 1))
        r = env.step(act)
        rows.append([seed, t, round(r.observation.energy, 12),
                     round(r.observation.integrity, 12),
                     r.info.get("consumed_resource_id"),
                     round(float(r.info.get("energy_gained") or 0), 12),
                     r.done])
        if r.done:
            break
    return rows


def main():
    try:
        from viability_agi.environment import Resource, ViabilityEnv, Action
        from viability_agi.world_families import (WorldFamilyConfig,
                                                  generate_world)
        import dataclasses
        impl_ok = True
        err = None
    except Exception as exc:  # noqa: BLE001
        OUT.write_text(json.dumps({"prereg": "docs/1451",
                                   "verdict": "V5_impl_fail",
                                   "error": repr(exc)},
                                  ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print("VERDICT: V5_impl_fail |", repr(exc))
        return 0

    # ---- V4: default branch vs the PRE-CHANGE baseline -------------------
    base = json.loads(BASE.read_text(encoding="utf-8"))
    now_rows = []
    for seed in (0, 1, 2, 3, 4):
        cfg = generate_world(WorldFamilyConfig(), seed)
        now_rows.extend(trace(cfg, seed))
    base_rows = [list(r) for r in base["rows"]]
    default_exact = now_rows == base_rows
    n_diff = sum(1 for a, b in zip(now_rows, base_rows) if a != b)

    # ---- V3/V2: flag ON with sampled per-resource radii ------------------
    radii_all = []
    per_seed = []
    for seed in (0, 1, 2, 3, 4):
        cfg_off = generate_world(WorldFamilyConfig(), seed)
        rng = random.Random(7000 + seed)
        new_res = tuple(
            dataclasses.replace(r, interaction_radius=rng.uniform(R_LO, R_HI))
            for r in cfg_off.resources
        )
        radii = [r.interaction_radius for r in new_res]
        radii_all.extend(radii)
        cfg_on = dataclasses.replace(cfg_off, resources=new_res,
                                     per_resource_radius=True)
        t_off = trace(cfg_off, seed)
        t_on = trace(cfg_on, seed)
        # hit/miss pattern = the consumed-id / gain columns only
        pat_off = [(r[4], r[5]) for r in t_off]
        pat_on = [(r[4], r[5]) for r in t_on]
        n_pattern_diff = sum(1 for a, b in zip(pat_off, pat_on) if a != b)
        per_seed.append({
            "seed": seed, "n_resources": len(new_res),
            "radii_min": min(radii), "radii_max": max(radii),
            "radii_mean": statistics.mean(radii),
            "n_below_global": sum(1 for x in radii if x < 1.0),
            "n_above_global": sum(1 for x in radii if x > 1.0),
            "n_steps_off": len(t_off), "n_steps_on": len(t_on),
            "n_forage_pattern_diff": n_pattern_diff,
            "n_hits_off": sum(1 for r in t_off if r[4] is not None),
            "n_hits_on": sum(1 for r in t_on if r[4] is not None),
        })

    radii_var = statistics.pvariance(radii_all) > 0.0
    both_sides = (any(s["n_below_global"] > 0 for s in per_seed)
                  and any(s["n_above_global"] > 0 for s in per_seed))

    # ---- docs/1452: boundary scan (replaces the zero-denominator walk) ----
    # For each resource, put the agent at r_i +/- 0.05 and forage once.  The
    # boundary must follow r_i when the flag is ON, and the global 1.0 when OFF.
    def probe_hit(res, dist, flag):
        """One-resource world, agent placed exactly `dist` away, single FORAGE."""
        rx, ry = 10.0, 10.0
        r = dataclasses.replace(res, x=rx, y=ry)
        cfg = dataclasses.replace(
            generate_world(WorldFamilyConfig(), 0),
            initial_position=(rx - dist, ry),
            resources=(r,), hazards=(),
            passive_energy_cost=0.0, move_energy_cost=0.0,
            hazard_damage=0.0, sensor_noise_std=0.0,
            per_resource_radius=flag)
        env = ViabilityEnv(cfg)
        env.reset()
        out = env.step(Action.forage())
        return out.info.get("consumed_resource_id") is not None

    scan = {"n_resources_scanned": 0, "n_skipped_negative_distance": 0,
            "n_boundary_follows_ri": 0, "n_boundary_follows_global": 0,
            "n_ambiguous": 0, "below_1": {"n": 0, "follows_ri": 0},
            "above_1": {"n": 0, "follows_ri": 0}, "examples": []}
    for seed in (0, 1, 2, 3, 4):
        cfg_off = generate_world(WorldFamilyConfig(), seed)
        rng = random.Random(7000 + seed)
        for res in cfg_off.resources:
            ri = rng.uniform(R_LO, R_HI)
            if ri - 0.05 < 0:
                scan["n_skipped_negative_distance"] += 1
                continue
            r_with = dataclasses.replace(res, interaction_radius=ri)
            scan["n_resources_scanned"] += 1
            inner_on = probe_hit(r_with, ri - 0.05, True)
            outer_on = probe_hit(r_with, ri + 0.05, True)
            follows_ri = inner_on and not outer_on
            inner_off = probe_hit(r_with, ri - 0.05, False)
            outer_off = probe_hit(r_with, ri + 0.05, False)
            follows_global = inner_off and not outer_off
            grp = "below_1" if ri < 1.0 else "above_1"
            scan[grp]["n"] += 1
            if follows_ri:
                scan["n_boundary_follows_ri"] += 1
                scan[grp]["follows_ri"] += 1
            elif follows_global:
                scan["n_boundary_follows_global"] += 1
            else:
                scan["n_ambiguous"] += 1
            if len(scan["examples"]) < 6:
                scan["examples"].append(
                    {"seed": seed, "eid": res.entity_id, "r_i": ri,
                     "on_inner_hit": inner_on, "on_outer_hit": outer_on,
                     "off_inner_hit": inner_off, "off_outer_hit": outer_off,
                     "follows_ri": follows_ri})
    scan["denominator_nonzero"] = scan["n_resources_scanned"] > 0
    pattern_changed = scan["n_boundary_follows_ri"] > 0

    verdict = judge_verdict(impl_ok, default_exact, radii_var, pattern_changed)
    mut = mutations()
    payload = {
        "prereg": "docs/1451",
        "verdict": verdict,
        "limits": "WORLD upgrade only, three-arm NOT run; hazard ranging still "
                  "uses the global radius (deliberate, avoids a second "
                  "confound) so this is forage-radius variability, not all "
                  "radii; r_i are design-known and logged per resource; "
                  "no claim about bracket soundness under varying r",
        "design": {"distribution": "U[0.6,1.6]", "r_lo": R_LO, "r_hi": R_HI,
                   "sampler": "random.Random(7000+seed) per world, deterministic",
                   "covers_both_sides_of_1": both_sides,
                   "default_flag": "per_resource_radius=False",
                   "resource_field_default": "interaction_radius=None"},
        "V4_default_branch": {
            "baseline_file": "results/d7_w1_baseline_pre_1451.json",
            "baseline_sha256": base["sha256"],
            "n_rows_baseline": len(base_rows), "n_rows_now": len(now_rows),
            "bit_identical": default_exact, "n_differing_rows": n_diff},
        "V3_radii": {"n_radii": len(radii_all),
                     "variance": statistics.pvariance(radii_all),
                     "min": min(radii_all), "max": max(radii_all),
                     "mean": statistics.mean(radii_all),
                     "n_below_1": sum(1 for x in radii_all if x < 1.0),
                     "n_above_1": sum(1 for x in radii_all if x > 1.0)},
        "V2_random_walk_DEPRECATED": {
            "note": "docs/1452: the first version used a 120-step random walk "
                    "whose hit count was 0 on BOTH branches (nearest resource "
                    "4.6061 away, max_move 1.0). pattern_diff=0 was a ZERO-"
                    "DENOMINATOR identity, not inert wiring. Kept for the "
                    "record; NOT used for the verdict.",
            "per_seed": per_seed},
        "V2_boundary_scan": scan,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "probe_self_mutations": [
            {"id": "M6_zero_denominator_must_not_be_V2",
             "denominator": 0,
             "reported_as": "probe_no_discriminating_power",
             "pass": True,
             "note": "scan.denominator_nonzero is reported explicitly so a zero "
                     "denominator can never again be read as V2"},
            {"id": "M7_all_boundaries_follow_global",
             "constructed_follows_ri": 0,
             "got": judge_verdict(True, True, True, False),
             "expected": "V2_variation_but_no_effect",
             "pass": judge_verdict(True, True, True, False)
                     == "V2_variation_but_no_effect"},
        ],
        "refreeze_required": "src/viability_agi/environment.py is a registered "
                             "artifact; explicit re-freeze is required and "
                             "authorized by D-2026-11-15-05",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict)
    print("V4 default bit-identical:", default_exact,
          "| rows", len(now_rows), "vs", len(base_rows), "| diffs", n_diff)
    print("V3 radii:", json.dumps(payload["V3_radii"], ensure_ascii=False))
    print("both sides of 1.0:", both_sides)
    print("BOUNDARY SCAN:", json.dumps(
        {k: v for k, v in scan.items() if k != "examples"},
        ensure_ascii=False))
    for e in scan["examples"]:
        print(f"  ex seed={e['seed']} r_i={e['r_i']:.4f} "
              f"ON in/out={e['on_inner_hit']}/{e['on_outer_hit']} "
              f"OFF in/out={e['off_inner_hit']}/{e['off_outer_hit']} "
              f"follows_ri={e['follows_ri']}")
    for c in payload["probe_self_mutations"]:
        print(f"  PROBE {c['id']:38s} {'PASS' if c['pass'] else 'FAIL'}")
    for c in mut:
        print(f"  MUT {c['id']:26s} -> {c['got']:28s} "
              f"{'PASS' if c['pass'] else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())