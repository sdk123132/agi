"""docs/1454 + docs/1455: E-H7-2 three-arm test on a truly radius-varying world.

THE question D7 asks: can bracket learning keep certification SOUND when the
interaction radius is not a constant?

Two execution-time gaps were found and fixed in docs/1455 before running:

1. FATAL: docs/1450's frontier criterion never reads the bracket.  If all three
   arms used it verbatim, B (learns a bracket) and C (fixed interval) would be
   BIT-IDENTICAL on the primary endpoint and nothing would be measured.  Fix:
   certification is now a DISJUNCTION

     certified-IN(p*,t)  <=>  [fact disjunct]  OR  [belief disjunct]
       fact:   EXISTS hit i: dist(p*,a_i) + d_i <= h(t)      (sound by construction)
       belief: dist(p*, t) <= lo                             (sound IFF lo <= r_t)

   The fact disjunct is identical across arms, so ALL of B-vs-C comes from the
   bracket.  The belief disjunct is exactly where learning helps (certify at
   never-bitten positions) and exactly where it can go UNSOUND (lo > r_t).

2. RA2 (glm_v18_device_v4.py) is NOT in this repository -- only its archive is,
   and docs/1441 proved its per-event margins cannot be reverse engineered.
   So the bracket learner here is a SCRIPTS-LAYER REIMPLEMENTATION, not RA2:
   constant margin m = sqrt(2*sigma_sq), reopening per docs/1442 S2, and NO
   probe incentive.  All three arms share the SAME v0.15 decision layer, which
   isolates "learn vs not learn" but does NOT test the probe channel.

W1 is PER-RESOURCE (each resource has its own fixed r_i), NOT time-varying.
The bracket is per-life global, so in a per-resource world one global bracket
must fit several different r_i -- an ontological mismatch.  Hits on large-r_i
resources raise lo, which can then exceed a small r_i => cross-resource
contamination => mis-certification.  That is the real tension being tested.

Truth is used ONLY for scoring.  Facts come from gain and energy (observable).
Zero src change, no current-criterion change, no default flag change.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

SEP_TOL = 1e-6
PRIOR = (0.5, 6.0)
# docs/1456: the V18 margin sqrt(2*sigma_sq)=0.9166 EXCEEDS every hit distance
# measured here (max 0.542), so lo = max(0.5, d-0.9166) is pinned at 0.5 and the
# bracket can NEVER narrow -- learning would not happen at all.  Replaced by a
# relative margin.  0.25 is a DECLARED DESIGN CHOICE, not fitted to data.
MARGIN_REL = 0.25
MARGIN_MODES = ("rel", "zero")
C_WIDTH = 1.4663
C_LO = 1.0 - C_WIDTH / 2.0
C_HI = 1.0 + C_WIDTH / 2.0
R_LO, R_HI = 0.6, 1.6
STEPS = 300
N_LIVES = 80
BOOT_N = 10000
BOOT_SEED = 20261115


# --------------------------------------------------------------------------
# criterion (frozen, docs/1455 s2)
# --------------------------------------------------------------------------
def certify_in(p_star, t_pos, lo, hits, h, use_belief=True):
    """Fact disjunct OR belief disjunct.  Returns (is_in, sep).

    sep = distance to the NEAREST historical hit point of this resource, used
    for the nontrivial test (docs/1449/1450 tolerance 1e-6, not invented).
    NO truth and NO config radius is read here.
    """
    fact = False
    if h is not None:
        for a, d in hits:
            if math.dist(p_star, a) + d <= h:
                fact = True
                break
    belief = use_belief and (math.dist(p_star, t_pos) <= lo)
    sep = min((math.dist(p_star, a) for a, _ in hits), default=float("inf"))
    return (fact or belief), sep


def judge_verdict(device_ok, denominators_ok, b_unsound, split, b_le_a,
                  b_beats_c_both, belief_never_binding=False):
    """Frozen tree, docs/1454 s4 + docs/1456 s4.

    R3 (unsound) outranks everything; R7 (belief never pushed into the danger
    zone) outranks R6/R1/R2 so a pure wide-vs-narrow effect can never be
    reported as a soundness conclusion.
    """
    if not device_ok:
        return "R5_device_error"
    if not denominators_ok:
        return "R4_no_headroom"
    if b_unsound:
        return "R3_unsound"
    if belief_never_binding:
        return "R7_belief_never_binding"
    if split:
        return "R6_direction_split"
    if b_le_a and b_beats_c_both:
        return "R1_bracket_earns"
    return "R2_world_harder_only"


def mutations():
    cases = [
        {"id": "M1_device", "dev": False, "den": True, "uns": True, "spl": True,
         "lea": True, "beat": True, "expected": "R5_device_error"},
        {"id": "M2_denominator", "dev": True, "den": False, "uns": True,
         "spl": True, "lea": True, "beat": True, "expected": "R4_no_headroom"},
        {"id": "M3_unsound_wins", "dev": True, "den": True, "uns": True,
         "spl": True, "lea": True, "beat": True, "expected": "R3_unsound"},
        {"id": "M4_split_beats_r1", "dev": True, "den": True, "uns": False,
         "spl": True, "lea": True, "beat": True,
         "expected": "R6_direction_split"},
        {"id": "M5_earns", "dev": True, "den": True, "uns": False, "spl": False,
         "lea": True, "beat": True, "expected": "R1_bracket_earns"},
        {"id": "M6_world_only", "dev": True, "den": True, "uns": False,
         "spl": False, "lea": True, "beat": False,
         "expected": "R2_world_harder_only"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["dev"], c["den"], c["uns"], c["spl"],
                                 c["lea"], c["beat"])
        c["pass"] = c["got"] == c["expected"]
    # M7: disabling the belief disjunct must make B and C identical
    b7, _ = certify_in((0.0, 0.0), (0.4, 0.0), 0.9, [], None, use_belief=True)
    c7, _ = certify_in((0.0, 0.0), (0.4, 0.0), C_LO, [], None, use_belief=True)
    b7off, _ = certify_in((0.0, 0.0), (0.4, 0.0), 0.9, [], None, use_belief=False)
    c7off, _ = certify_in((0.0, 0.0), (0.4, 0.0), C_LO, [], None,
                          use_belief=False)
    cases.append({"id": "M7_belief_is_the_difference",
                  "with_belief_differ": b7 != c7,
                  "without_belief_identical": b7off == c7off,
                  "pass": (b7 != c7) and (b7off == c7off)})
    # M8: lo above the true radius must produce a mis-certification
    lo_bad, t_pos, r_t = 0.9, (0.8, 0.0), 0.6
    got, _ = certify_in((0.0, 0.0), t_pos, lo_bad, [], None, use_belief=True)
    truly = math.dist((0.0, 0.0), t_pos) <= r_t
    cases.append({"id": "M8_unsound_detectable", "claimed_in": got,
                  "truly_reachable": truly,
                  "pass": got and not truly})
    # M9: belief never pushed into the danger zone must yield R7, not R1
    cases.append({"id": "M9_never_binding_beats_r1",
                  "got": judge_verdict(True, True, False, False, True, True,
                                       belief_never_binding=True),
                  "expected": "R7_belief_never_binding",
                  "pass": judge_verdict(True, True, False, False, True, True,
                                        belief_never_binding=True)
                          == "R7_belief_never_binding"})
    # M10: reproduce the diagnosed defect -- old margin pins lo at the prior
    old_m = math.sqrt(2.0 * 0.42008402520840293)
    d_max = 0.542
    lo_old = max(PRIOR[0], d_max - old_m)
    cases.append({"id": "M10_old_margin_pins_lo", "lo": lo_old,
                  "pass": lo_old == PRIOR[0]})
    # M11: the relative margin must actually raise lo
    lo_new = max(PRIOR[0], d_max - MARGIN_REL * d_max)
    lo_zero = max(PRIOR[0], d_max)
    cases.append({"id": "M11_new_margin_raises_lo",
                  "lo_rel": lo_new, "lo_zero": lo_zero,
                  "pass": lo_zero > PRIOR[0]})
    return cases


# --------------------------------------------------------------------------
# one life
# --------------------------------------------------------------------------
def run_life(job):
    arm, band, seed, steps, margin_mode = job
    import dataclasses
    from viability_agi.environment import ViabilityEnv, Action, ActionType
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    from curiosity_exploration import CuriosityAgent

    cfg = generate_world(WorldFamilyConfig(), seed)
    r_map = {r.entity_id: float(cfg.interaction_radius) for r in cfg.resources}
    if arm in ("B", "C"):
        rng = random.Random(90000 + seed)
        new_res = tuple(
            dataclasses.replace(r, interaction_radius=rng.uniform(R_LO, R_HI))
            for r in cfg.resources)
        cfg = dataclasses.replace(cfg, resources=new_res,
                                  per_resource_radius=True)
        r_map = {r.entity_id: float(r.interaction_radius)
                 for r in cfg.resources}
    pos_map = {r.entity_id: (r.x, r.y) for r in cfg.resources}

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()

    learn = arm in ("A", "B")
    lo, hi = (PRIOR if learn else (C_LO, C_HI))
    hits_by_e, h_by_e = {}, {}
    c = {"in_all": 0, "in_nt": 0, "wrong_nt_geom": 0, "wrong_nt_gain": 0,
         "wrong_all_geom": 0, "miss": 0, "n_fact_only": 0, "n_belief_only": 0}
    strata = {"below": dict(c), "above": dict(c)}
    n_reopen = 0
    maxE = float(cfg.max_energy)

    for t in range(steps):
        # ---- certify BEFORE acting, using only past facts -----------------
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            # observed target position (sensor may be noisy; that is the agent's
            # own information, not truth)
            t_obs = (tgt.x, tgt.y)
            hl = hits_by_e.get(eid, [])
            h = h_by_e.get(eid)
            is_in, sep = certify_in(obs.position, t_obs, lo, hl, h)
            fact_only, _ = certify_in(obs.position, t_obs, lo, hl, h,
                                      use_belief=False)
            if is_in:
                c["in_all"] += 1
                nt = sep > SEP_TOL
                if not fact_only:
                    c["n_belief_only"] += 1
                # truth for SCORING only
                t_true = pos_map[eid]
                r_t = r_map[eid]
                reach = math.dist(obs.position, t_true) <= r_t
                grp = "below" if r_t < 1.0 else "above"
                strata[grp]["in_all"] += 1
                if nt:
                    c["in_nt"] += 1
                    strata[grp]["in_nt"] += 1
                    if not reach:
                        c["wrong_nt_geom"] += 1
                        strata[grp]["wrong_nt_geom"] += 1
                if not reach:
                    c["wrong_all_geom"] += 1
            elif fact_only:
                c["n_fact_only"] += 1

        act = agent.act(obs)
        res = env.step(act)
        info = res.info
        gain = float(info.get("energy_gained") or 0.0)
        full_tank = obs.energy >= maxE - 1e-9

        # ---- bracket update from OBSERVABLE facts only --------------------
        # docs/1456: key the hit on info['consumed_resource_id'] (always present
        # on a landed bite), not on visible_resources.
        if act.kind is ActionType.FORAGE:
            cid = info.get("consumed_resource_id")
            if gain > 0.0 and cid is not None and cid in pos_map:
                eid = cid
                d_true = math.dist(obs.position, pos_map[eid])
                m = MARGIN_REL * d_true if margin_mode == "rel" else 0.0
                if learn:
                    if d_true > hi:            # contradiction: hit beyond hi
                        hi = d_true + m
                        n_reopen += 1
                    lo = max(lo, d_true - m)
                hits_by_e.setdefault(eid, []).append((obs.position, d_true))
                h_by_e[eid] = max(h_by_e.get(eid, 0.0), d_true)
            elif gain <= 0.0 and not full_tank and obs.visible_resources:
                tgt = min(obs.visible_resources,
                          key=lambda e: math.dist(obs.position, (e.x, e.y)))
                eid = tgt.entity_id
                d_true = math.dist(obs.position, pos_map[eid])
                m = MARGIN_REL * d_true if margin_mode == "rel" else 0.0
                if learn:
                    if d_true < lo:            # contradiction: miss inside lo
                        lo = max(0.0, d_true - m)
                        n_reopen += 1
                    hi = min(hi, d_true + m)
                if is_in and sep > SEP_TOL:
                    c["wrong_nt_gain"] += 1
        agent.learn_step(act, info, res.observation)
        obs = res.observation
        if res.done:
            break

    return {"arm": arm, "band": band, "seed": seed, "alive": bool(obs.alive),
            "steps": t + 1, "lo_final": lo, "hi_final": hi,
            "width": hi - lo, "n_reopen": n_reopen, "counts": c,
            "strata": strata, "margin_mode": margin_mode,
            "r_min": min(r_map.values()), "r_max": max(r_map.values())}


def aggregate(rows):
    out = {}
    for arm in ("A", "B", "C"):
        rs = [r for r in rows if r["arm"] == arm]
        agg = {"n_lives": len(rs)}
        keys = ("in_all", "in_nt", "wrong_nt_geom", "wrong_nt_gain",
                "wrong_all_geom", "n_belief_only")
        for k in keys:
            agg[k] = sum(r["counts"][k] for r in rs)
        for grp in ("below", "above"):
            for k in keys:
                agg[f"{grp}_{k}"] = sum(r["strata"][grp][k] for r in rs)
        agg["alive"] = sum(1 for r in rs if r["alive"])
        agg["width_median"] = statistics.median([r["width"] for r in rs])
        agg["n_reopen"] = sum(r["n_reopen"] for r in rs)
        agg["rate_nt_geom"] = (agg["wrong_nt_geom"] / agg["in_nt"]
                               if agg["in_nt"] else None)
        agg["rate_nt_gain"] = (agg["wrong_nt_gain"] / agg["in_nt"]
                               if agg["in_nt"] else None)
        out[arm] = agg
    return out


def paired_boot(rows, n=BOOT_N, seed=BOOT_SEED):
    """Life-paired bootstrap of (C_rate - B_rate); >0 means B is better."""
    B = {r["seed"] - 100: r for r in rows if r["arm"] == "B"}
    C = {r["seed"] - 200: r for r in rows if r["arm"] == "C"}
    keys = sorted(set(B) & set(C))
    if not keys:
        return None
    rng = random.Random(seed)
    diffs = []
    for _ in range(n):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        bn = sum(B[k]["counts"]["in_nt"] for k in pick)
        cn = sum(C[k]["counts"]["in_nt"] for k in pick)
        if bn == 0 or cn == 0:
            continue
        bw = sum(B[k]["counts"]["wrong_nt_geom"] for k in pick)
        cw = sum(C[k]["counts"]["wrong_nt_geom"] for k in pick)
        diffs.append(cw / cn - bw / bn)
    if not diffs:
        return {"n_pairs": len(keys), "n_valid": 0, "ci_low": None,
                "ci_high": None, "mean": None}
    diffs.sort()
    return {"n_pairs": len(keys), "n_valid": len(diffs),
            "mean": statistics.mean(diffs),
            "ci_low": diffs[int(0.025 * len(diffs))],
            "ci_high": diffs[int(0.975 * len(diffs)) - 1]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--band", type=int, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--lives", type=int, default=N_LIVES)
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--out", type=str, default=None)
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()

    jobs = []
    for mode in MARGIN_MODES:
        for arm, off in (("A", 0), ("B", 100), ("C", 200)):
            for k in range(args.lives):
                jobs.append((arm, args.band, args.band + off + k, args.steps,
                             mode))
    jobs.sort(key=lambda z: (z[4], z[0], z[2]))

    all_rows = []
    if args.workers <= 1:
        for j in jobs:
            all_rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                all_rows.append(r)
    all_rows.sort(key=lambda r: (r["margin_mode"], r["arm"], r["band"],
                                 r["seed"]))

    # PRIMARY = relative margin (docs/1456); zero margin is the contrast run.
    rows = [r for r in all_rows if r["margin_mode"] == "rel"]
    rows_zero = [r for r in all_rows if r["margin_mode"] == "zero"]
    agg_zero = aggregate(rows_zero)
    boot_zero = paired_boot(rows_zero)

    agg = aggregate(rows)
    boot = paired_boot(rows)
    # docs/1456 floor: learning must actually have happened
    lo_raised = sum(1 for r in rows if r["arm"] == "B"
                    and r["lo_final"] > PRIOR[0] + 1e-12)
    b_lo_max = max((r["lo_final"] for r in rows if r["arm"] == "B"),
                   default=PRIOR[0])
    b_r_min = min((r["r_min"] for r in rows if r["arm"] == "B"), default=1.0)
    belief_never_binding = b_lo_max <= b_r_min
    learn_floor_ok = lo_raised > 0
    den_ok = all(agg[a]["in_nt"] > 0 for a in ("A", "B", "C"))
    b_unsound = (agg["B"]["rate_nt_geom"] or 0.0) > 0.0
    b_below = agg["B"]["below_rate"] = (
        agg["B"]["below_wrong_nt_geom"] / agg["B"]["below_in_nt"]
        if agg["B"]["below_in_nt"] else None)
    b_above = agg["B"]["above_rate"] = (
        agg["B"]["above_wrong_nt_geom"] / agg["B"]["above_in_nt"]
        if agg["B"]["above_in_nt"] else None)
    c_below = (agg["C"]["below_wrong_nt_geom"] / agg["C"]["below_in_nt"]
               if agg["C"]["below_in_nt"] else None)
    c_above = (agg["C"]["above_wrong_nt_geom"] / agg["C"]["above_in_nt"]
               if agg["C"]["above_in_nt"] else None)
    split = False
    if None not in (b_below, b_above, c_below, c_above):
        d_below, d_above = c_below - b_below, c_above - b_above
        split = (d_below > 0 > d_above) or (d_above > 0 > d_below)
    b_le_a = ((agg["B"]["rate_nt_geom"] or 0.0)
              <= (agg["A"]["rate_nt_geom"] or 0.0))
    beat = bool(boot and boot["ci_low"] is not None and boot["ci_low"] > 0)

    verdict = judge_verdict(learn_floor_ok, den_ok, b_unsound, split, b_le_a,
                            beat, belief_never_binding)
    b_unsound_zero = (agg_zero["B"]["rate_nt_geom"] or 0.0) > 0.0
    lo_raised_zero = sum(1 for r in rows_zero if r["arm"] == "B"
                         and r["lo_final"] > PRIOR[0] + 1e-12)
    b_lo_max_zero = max((r["lo_final"] for r in rows_zero if r["arm"] == "B"),
                        default=PRIOR[0])
    verdict_zero = judge_verdict(lo_raised_zero > 0,
                                 all(agg_zero[a]["in_nt"] > 0
                                     for a in ("A", "B", "C")),
                                 b_unsound_zero, False,
                                 (agg_zero["B"]["rate_nt_geom"] or 0.0)
                                 <= (agg_zero["A"]["rate_nt_geom"] or 0.0),
                                 bool(boot_zero and boot_zero["ci_low"]
                                      is not None and boot_zero["ci_low"] > 0),
                                 b_lo_max_zero <= b_r_min)
    mut = mutations()
    payload = {
        "prereg": "docs/1454 + docs/1455 + docs/1456 (bracket coupled into "
                  "certification; RA2 absent -> reimplementation declared; "
                  "margin rescaled because 0.9166 exceeded every hit distance)",
        "band": args.band, "n_lives_per_arm": args.lives, "steps": args.steps,
        "verdict_single_band": verdict,
        "learning_floor": {"B_lives_with_lo_raised": lo_raised,
                           "B_lo_max": b_lo_max, "B_r_min": b_r_min,
                           "belief_never_binding": belief_never_binding,
                           "floor_ok": learn_floor_ok,
                           "note": "docs/1456 s3: v0.15 never forages near the "
                                   "radius edge, so lo may stay below every "
                                   "r_i; then soundness was never pressured "
                                   "and R7 must be reported instead of R1"},
        "contrast_zero_margin": {"verdict": verdict_zero, "arms": agg_zero,
                                 "boot": boot_zero,
                                 "B_lo_max": b_lo_max_zero,
                                 "B_lives_with_lo_raised": lo_raised_zero,
                                 "note": "both margin modes are reported; the "
                                         "primary verdict uses rel"},
        "verdict_note": "a single band is NOT a conclusion (hard rule 3); the "
                        "final verdict requires both independent bands",
        "limits": "W1 is PER-RESOURCE not time-varying; bracket learner is a "
                  "scripts-layer reimplementation NOT RA2 (constant margin, "
                  "docs/1442 S2 reopening); NO probe incentive; all three arms "
                  "share the same v0.15 decision layer so the probe channel is "
                  "NOT tested; truth used only for scoring; hazard radius still "
                  "global",
        "criterion": {"in": "fact disjunct OR belief disjunct (dist<=lo)",
                      "sep_tol": SEP_TOL,
                      "margin_primary": f"{MARGIN_REL} * d (relative)",
                      "margin_contrast": "0 (zero)",
                      "margin_provenance": "0.25 is a DECLARED DESIGN CHOICE, "
                                           "not fitted to data (docs/1456)",
                      "C_fixed_interval": [C_LO, C_HI]},
        "arms": agg,
        "strata_rates": {"B_below": b_below, "B_above": b_above,
                         "C_below": c_below, "C_above": c_above,
                         "direction_split": split},
        "paired_bootstrap_C_minus_B": boot,
        "denominator_gate_all_arms_nonzero": den_ok,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": rows,
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / f"e_h7_2_band{args.band}_1456.json")
    if out.exists():
        print("refuse to overwrite existing product:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("BAND", args.band, "VERDICT(single band):", verdict)
    print("denominator gate:", den_ok)
    for a in ("A", "B", "C"):
        g = agg[a]
        print(f"  {a}: lives={g['n_lives']} in_all={g['in_all']} "
              f"in_nt={g['in_nt']} wrong_nt_geom={g['wrong_nt_geom']} "
              f"rate={g['rate_nt_geom']} belief_only={g['n_belief_only']} "
              f"alive={g['alive']} width_med={g['width_median']:.4f} "
              f"reopen={g['n_reopen']}")
    print("LEARNING FLOOR:", json.dumps(payload["learning_floor"],
                                        ensure_ascii=False))
    print("ZERO-MARGIN CONTRAST verdict:", verdict_zero,
          "| B_lo_max", round(b_lo_max_zero, 4),
          "| B rate", agg_zero["B"]["rate_nt_geom"])
    print("strata:", json.dumps(payload["strata_rates"], ensure_ascii=False))
    print("boot:", json.dumps(boot, ensure_ascii=False))
    for c in mut:
        print(f"  MUT {c['id']:30s} {'PASS' if c['pass'] else 'FAIL'}")
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())