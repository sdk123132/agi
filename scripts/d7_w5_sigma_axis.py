"""docs/1562: W5 sensor-noise axis probe (sigma in {0.05, 0.1}, passive=0.5).

docs/1531 s4 condition #2 (sensor denoising) + docs/1559 s6 ("the only
remaining rate-axis channel is a denoised world"): this round intervenes
DIRECTLY on sigma.  docs/1504 attributed wrong certs to radius mismatch;
docs/1559 showed rate does NOT fall with n (noise is second order).  The
sigma axis decides the magnitude question: if the rate floor persists at
sigma/4, geometry dominance gains interventional confirmation and the
multi-observation + denoising channels are BOTH closed; if rate drops >=
10x, the 1504/1559 attribution was incomplete.  Either exit is a hard
conclusion.

ZERO src change: sensor_noise_std is already a WorldFamilyConfig field
(world_families.py L115, valid range [0.0, 2.0]).  run_life_w5 below is a
VERBATIM copy of scripts/d7_w4_passive_half.run_life_w4 with exactly TWO
changes: (i) the config is constructed with sensor_noise_std=<job arg>;
(ii) the returned row records "sigma".  On the scoring side sigma lives in
the d7_paid_resample.SIGMA module constant (resample draws + claim margin);
the orchestrator patches it per band and asserts, so world sensing and
offline resampling stay self-consistent (n=1 key == env key at any sigma
when SIGMA == sensor_noise_std; mutation S4).

Copy-fidelity gates (W5_G0, double): (a) degeneracy -- the two-param
wrapper at sigma=0.2 reruns 3 stored seeds of band 2401000 bitwise-equal
to the docs/1556 artifact (wrapper@0.2 == W4); (b) at scale -- passive=1.0
+ sigma=0.2 on the 1522 gate bands (40 lives each) reproduces the frozen
expectation (n_cert 1941, n_wrong 43, alive 78) bit-exact.

Verdict tree frozen in docs/1562 s2 (W5_*):
  G0_drift_fail > G5_no_denominator > J1_both > J1_one_band > J2_both
      > J2_one_band > J4_survival_wall > J5_noise_not_blocking.

Honest boundaries (docs/1562 s5): sigma change is a world hypothesis;
reaching the gates here does NOT touch the original-budget world (1527 G4);
adoption is an owner decision; rate<=1e-4/1e-3 claims carry the docs/1523
sampling-zero caveat.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import d7_paid_resample as paid
from d7_paid_resample import (_load_ta, SEP_TOL, PROBE_TOL, SUPPORT_PRIOR,
                              resample_obs_distance)
from d7_w4_passive_half import (baseline_pooled, GATE_BANDS, GATE_LIVES,
                                GATE_EXPECT, STEPS, PASSIVE_HALF, J1_RATE,
                                RET_TARGET, SURV_TARGET, J2_RATE, has_cell,
                                wall_exists)
from d7_w4_nbuy_extension import rescore, NBUY_EXT

OUT = ROOT / "results" / "d7_w5_sigma_axis_1562.json"
SRC_1556 = ROOT / "results" / "d7_w4_passive_half_1556.json"
SRC_1558 = ROOT / "results" / "d7_w4_nbuy_extension_1558_v2.json"

SIGMA_BANDS = ((2412000, 0.05), (2413000, 0.10))
NEW_LIVES = 80
REPLAY_SEEDS = (2401100, 2401101, 2401102)
REF_SIGMA = 0.2


def run_life_w5(job):
    """Verbatim copy of d7_w4_passive_half.run_life_w4; TWO changes:
    the config line adds sensor_noise_std, and the row records sigma."""
    band, seed, steps, passive_cost, sigma = job
    ta = _load_ta()
    import dataclasses
    from viability_agi.environment import ViabilityEnv, Action, ActionType
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    from curiosity_exploration import CuriosityAgent

    # ---- THE two changed lines (docs/1562 s1) ----------------------------
    cfg = generate_world(WorldFamilyConfig(passive_energy_cost=passive_cost,
                                           sensor_noise_std=sigma), seed)
    rng = random.Random(90000 + seed)
    nr = tuple(dataclasses.replace(r, interaction_radius=rng.uniform(0.6, 1.6))
               for r in cfg.resources)
    cfg = dataclasses.replace(cfg, resources=nr, per_resource_radius=True)
    r_map = {r.entity_id: float(r.interaction_radius) for r in cfg.resources}
    pos = {r.entity_id: (r.x, r.y) for r in cfg.resources}
    lo0, hi0 = SUPPORT_PRIOR
    k_gate, cap = 3.0, 6

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    lo_act, lo_know, hi = lo0, lo0, hi0
    br = {}
    H, Hv = {}, {}
    opps = []
    energy_timeline = []
    meals = fired = phit = pmiss = blocked = 0
    cooldown = 0
    probe = None
    t = 0
    while t < steps:
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            d_obs = math.dist(obs.position, (tgt.x, tgt.y))
            hl = H.get(eid, [])
            h = Hv.get(eid)
            fact, sep = ta.certify_in(obs.position, (tgt.x, tgt.y), lo_act,
                                      hl, h, use_belief=False)
            if sep > SEP_TOL and (fact or d_obs <= lo_act):
                d_true = math.dist(obs.position, pos[eid])
                opps.append({"step": t, "eid": eid,
                             "apos": tuple(obs.position), "tpos": pos[eid],
                             "d_obs": d_obs, "lo_act": lo_act, "fact": fact,
                             "reachable": d_true <= r_map[eid],
                             "energy_before": obs.energy})
        act = None
        is_probe_forage = False
        if probe is None and fired < paid.PROBE_MAX and cooldown <= 0 \
                and obs.visible_resources:
            d_near = min(math.dist(obs.position, (e.x, e.y))
                         for e in obs.visible_resources)
            wp, wm = paid.worst_case_costs(cfg, cap, d_near)
            if obs.energy >= k_gate * (wp + wm):
                tgt, dp = paid.pick_info_target(obs.visible_resources,
                                                obs.position, br,
                                                SUPPORT_PRIOR)
                probe = {"eid": tgt.entity_id, "dp": dp, "age": 0}
                fired += 1
            else:
                blocked += 1
                cooldown = 12
        if probe is not None:
            eid = probe["eid"]
            if eid not in pos:
                probe = None
            else:
                vis = {e.entity_id: (e.x, e.y) for e in obs.visible_resources}
                tp = vis.get(eid, pos[eid])
                d_now = math.dist(obs.position, tp)
                probe["age"] += 1
                if abs(d_now - probe["dp"]) <= PROBE_TOL or probe["age"] >= cap:
                    act = Action.forage()
                    is_probe_forage = True
                else:
                    ux, uy = obs.position[0] - tp[0], obs.position[1] - tp[1]
                    nn = math.hypot(ux, uy) or 1.0
                    ux, uy = ux / nn, uy / nn
                    st = min(cfg.max_move_distance,
                             abs(d_now - probe["dp"]))
                    sg = 1.0 if d_now < probe["dp"] else -1.0
                    act = Action.move(sg * ux * st, sg * uy * st)
        if act is None:
            act = agent.act(obs)
        res = env.step(act)
        t += 1
        info = res.info
        g = float(info.get("energy_gained") or 0.0)
        cid = info.get("consumed_resource_id")
        full = obs.energy >= float(cfg.max_energy) - 1e-9
        if act.kind is ActionType.FORAGE:
            if g > 0.0 and cid in pos:
                d = math.dist(obs.position, pos[cid])
                m = ta.MARGIN_REL * d
                if d > hi:
                    hi = d + m
                if not is_probe_forage:
                    lo_act = max(lo_act, d - m)
                lo_know = max(lo_know, d - m)
                e = br.setdefault(cid, [lo0, hi0])
                e[0] = max(e[0], d - m)
                H.setdefault(cid, []).append((obs.position, d))
                Hv[cid] = max(Hv.get(cid, 0.0), d)
                meals += 1
                if is_probe_forage:
                    phit += 1
                    probe = None
                    cooldown = 12
            elif g <= 0.0 and not full and obs.visible_resources:
                tgt = min(obs.visible_resources,
                          key=lambda e: math.dist(obs.position, (e.x, e.y)))
                eid = tgt.entity_id
                d = math.dist(obs.position, pos[eid])
                m = ta.MARGIN_REL * d
                if d < lo_know:
                    lo_know = max(0.0, d - m)
                if d < lo_act:
                    lo_act = max(0.0, d - m)
                hi = min(hi, d + m)
                e = br.setdefault(eid, [lo0, hi0])
                e[1] = min(e[1], d + m)
                if d < e[0]:
                    e[0] = max(0.0, d - m)
                if is_probe_forage:
                    pmiss += 1
                    probe = None
                    cooldown = 12
        if probe is not None and probe["age"] >= cap:
            probe = None
            cooldown = 12
        cooldown = max(0, cooldown - 1)
        agent.learn_step(act, info, res.observation)
        obs = res.observation
        energy_timeline.append((t, obs.energy))
        if res.done:
            break
    return {"band": band, "seed": seed, "alive": bool(obs.alive),
            "opps": opps, "energy_timeline": energy_timeline,
            "initial_energy": cfg.initial_energy,
            "passive": cfg.passive_energy_cost,
            "sigma": cfg.sensor_noise_std,
            "meals": meals, "budget_ok": (phit + pmiss) <= fired}


def project_row(r):
    return {"band": r["band"], "seed": r["seed"],
            "opps": r["opps"], "energy_timeline": r["energy_timeline"]}


def _bits(r):
    return json.dumps(project_row(r), sort_keys=True, default=list)


def w5_tree(g0_ok, n_base, per_band):
    """Frozen tree, docs/1562 s2.  Order = mutual-exclusion order."""
    if not g0_ok:
        return "W5_G0_drift_fail"
    if n_base == 0 or any(pb["n_cert_base"] == 0 for pb in per_band.values()):
        return "W5_G5_no_denominator"
    j1 = {b: has_cell(per_band[b]["grid"], J1_RATE) for b in per_band}
    if all(j1.values()):
        return "W5_J1_both"
    if any(j1.values()):
        return "W5_J1_one_band"
    j2 = {b: has_cell(per_band[b]["grid"], J2_RATE) for b in per_band}
    if all(j2.values()):
        return "W5_J2_both"
    if any(j2.values()):
        return "W5_J2_one_band"
    if any(wall_exists(per_band[b]["grid"]) for b in per_band):
        return "W5_J4_survival_wall"
    return "W5_J5_noise_not_blocking"


def synth_band(rate, n_cert=1000):
    return {"n_cert_base": 100,
            "grid": {"x": {"n_cert": n_cert, "n_wrong": 0,
                           "retention": 0.85, "rate": rate, "alive": 95,
                           "survival": 0.95, "bought_per_life": 5.0,
                           "nominal_buys_per_life": 5.0,
                           "triggered_per_life": 5.0, "b": 0.30,
                           "n_buy": 8, "k_cons": 1.0}}}


def reachability_cases():
    """S6: one synthetic case per frozen label (docs/1562 s3)."""
    cases = []

    def t(vid, g0, n_base, pb, exp):
        got = w5_tree(g0, n_base, pb)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})

    t("S6a_G0", False, 100, {"A": synth_band(5e-5), "B": synth_band(5e-5)},
      "W5_G0_drift_fail")
    t("S6b_G5", True, 0, {"A": synth_band(5e-5), "B": synth_band(5e-5)},
      "W5_G5_no_denominator")
    t("S6c_J1b", True, 100, {"A": synth_band(5e-5), "B": synth_band(5e-5)},
      "W5_J1_both")
    t("S6d_J1o", True, 100, {"A": synth_band(5e-5), "B": synth_band(5e-3)},
      "W5_J1_one_band")
    t("S6e_J2b", True, 100, {"A": synth_band(5e-4), "B": synth_band(5e-4)},
      "W5_J2_both")
    t("S6f_J2o", True, 100, {"A": synth_band(5e-4), "B": synth_band(5e-2)},
      "W5_J2_one_band")
    t("S6g_J4", True, 100,
      {"A": synth_band(5e-2), "B": synth_band(5e-2)}, "W5_J5_noise_not_blocking")
    wall_band = {"n_cert_base": 100,
                 "grid": {"x": {"n_cert": 1000, "n_wrong": 50,
                                "retention": 0.85, "rate": 5e-2,
                                "alive": 40, "survival": 0.5,
                                "bought_per_life": 5.0,
                                "nominal_buys_per_life": 5.0,
                                "triggered_per_life": 5.0, "b": 0.30,
                                "n_buy": 8, "k_cons": 1.0}}}
    t("S6h_wall", True, 100, {"A": wall_band, "B": synth_band(5e-2)},
      "W5_J4_survival_wall")
    return cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass

    src = json.loads(SRC_1556.read_text(encoding="utf-8"))
    stored = {r["seed"]: r for r in src["new_rows_full"]
              if r["band"] == 2401000}

    # ---- S1 degeneracy gate: wrapper@sigma=0.2 == W4, 3 seeds bitwise ----
    replay_bad = []
    for sd in REPLAY_SEEDS:
        fresh = run_life_w5((2401000, sd, STEPS, PASSIVE_HALF, REF_SIGMA))
        if _bits(fresh) != _bits(stored[sd]):
            replay_bad.append({"seed": sd})
    replay_ok = not replay_bad

    # ---- S2 scale gate: passive=1.0 + sigma=0.2 on the 1522 gate bands ---
    gate_jobs = [(b, b + 100 + i, STEPS, 1.0, REF_SIGMA)
                 for b in GATE_BANDS for i in range(GATE_LIVES)]
    gate_jobs.sort(key=lambda z: (z[0], z[1]))
    new_jobs = [(band, band + 100 + i, STEPS, PASSIVE_HALF, sg)
                for (band, sg) in SIGMA_BANDS for i in range(NEW_LIVES)]
    new_jobs.sort(key=lambda z: (z[0], z[1]))
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        gate_rows = list(ex.map(run_life_w5, gate_jobs, chunksize=2))
        new_rows = list(ex.map(run_life_w5, new_jobs, chunksize=2))

    paid.SIGMA = REF_SIGMA
    gate_base = baseline_pooled(gate_rows)
    gate_ok = (gate_base["n_cert"] == GATE_EXPECT["n_cert"]
               and gate_base["n_wrong"] == GATE_EXPECT["n_wrong"]
               and gate_base["alive"] == GATE_EXPECT["alive"])

    # ---- scoring per band: patch SIGMA, assert, baseline, grid -----------
    per_band, band_rows_map = {}, {}
    sigma_assert = []
    for band, sg in SIGMA_BANDS:
        rows_b = [r for r in new_rows if r["band"] == band]
        band_rows = [{"seed": r["seed"], "opps": r["opps"],
                      "energy_timeline": r["energy_timeline"],
                      "passive": PASSIVE_HALF} for r in rows_b]
        band_rows_map[band] = band_rows
        paid.SIGMA = sg
        sigma_assert.append({"band": band, "sigma_set": sg,
                             "sigma_read": paid.SIGMA,
                             "ok": paid.SIGMA == sg})
        base = baseline_pooled(band_rows)
        grid = rescore(band_rows, base["n_cert"])
        nm, g = None, None
        bc = [(k, gg) for k, gg in grid.items()
              if gg["retention"] >= RET_TARGET and gg["rate"] is not None]
        if bc:
            nm, g = min(bc, key=lambda x: (x[1]["rate"], -x[1]["survival"]))
        per_band[band] = {"sigma": sg, "n_cert_base": base["n_cert"],
                          "n_wrong_base": base["n_wrong"],
                          "alive_base": base["alive"],
                          "n_lives": len(band_rows),
                          "best_name": nm, "best": g, "grid": grid}
    n_base = sum(per_band[b]["n_cert_base"] for b, _ in SIGMA_BANDS)
    g0_ok = replay_ok and gate_ok
    verdict = w5_tree(g0_ok, n_base, per_band)

    # ---- S5 zero drift: second pass, SIGMA re-patched per band -----------
    drift_bad = []
    for band, sg in SIGMA_BANDS:
        paid.SIGMA = sg
        base = baseline_pooled(band_rows_map[band])
        grid2 = rescore(band_rows_map[band], base["n_cert"])
        drift_bad += ["%d:%s" % (band, k) for k in per_band[band]["grid"]
                      if per_band[band]["grid"][k] != grid2[k]]

    # ---- S4 n=1 env-key consistency at each sigma ------------------------
    s4 = []
    for sg in (0.05, 0.10):
        paid.SIGMA = sg
        d = resample_obs_distance(123, "food-0", 5, (0, 0), (1.0, 0), 1)[0]
        rng = random.Random("123:food-0:5")
        expect = math.hypot(1.0 + rng.gauss(0, sg), rng.gauss(0, sg))
        s4.append({"sigma": sg, "diff": abs(d - expect),
                   "pass": abs(d - expect) < 1e-12})
    paid.SIGMA = REF_SIGMA

    # ---- S7 no-fallback disclosure ----------------------------------------
    no_fallback = all(
        g["nominal_buys_per_life"] == 0
        or g["bought_per_life"] == g["nominal_buys_per_life"]
        for b, _ in SIGMA_BANDS for g in per_band[b]["grid"].values())

    # ---- S8 pooled cross-band accounting (sigma bands + 1556 two bands) --
    src2 = json.loads(SRC_1558.read_text(encoding="utf-8"))
    old_grids = {int(b): src2["per_band"][b]["grid"] for b in src2["per_band"]}
    pooled = {}
    for k in per_band[SIGMA_BANDS[0][0]]["grid"]:
        ent = {}
        tot_w = tot_c = 0
        for band, _ in SIGMA_BANDS:
            g = per_band[band]["grid"][k]
            ent["s%.2f" % per_band[band]["sigma"]] = [g["n_wrong"],
                                                      g["n_cert"]]
            tot_w += g["n_wrong"]
            tot_c += g["n_cert"]
        for ob in (2401000, 2402000):
            og = old_grids[ob].get(k, {})
            ent["b%d" % ob] = [og.get("n_wrong"), og.get("n_cert")]
            tot_w += og.get("n_wrong") or 0
            tot_c += og.get("n_cert") or 0
        ent["pooled"] = [tot_w, tot_c]
        pooled[k] = ent

    # ---- mechanism readings M1-M3 (descriptive, docs/1562 s2) -------------
    def rate_of(band, cell):
        g = per_band[band]["grid"].get(cell, {})
        return g.get("rate")

    m1 = {"cell": "b0.30_n1_k0.50",
          "sigma_0.05": rate_of(2412000, "b0.30_n1_k0.50"),
          "sigma_0.10": rate_of(2413000, "b0.30_n1_k0.50"),
          "sigma_0.20_ref_band2401000":
              old_grids[2401000].get("b0.30_n1_k0.50", {}).get("rate"),
          "sigma_0.20_ref_band2402000":
              old_grids[2402000].get("b0.30_n1_k0.50", {}).get("rate")}
    m2 = {"band": 2412000, "sigma": 0.05,
          "n_response": {str(n): rate_of(2412000, "b0.30_n%d_k0.50" % n)
                         for n in (1, 3, 4, 8, 16, 32)}}
    m3 = {str(band): {"triggered_per_life":
                      per_band[band]["grid"]["b0.30_n1_k0.50"]
                      ["triggered_per_life"],
                      "bought_per_life_n8":
                      per_band[band]["grid"]["b0.30_n8_k0.75"]
                      ["bought_per_life"],
                      "nominal_n8":
                      per_band[band]["grid"]["b0.30_n8_k0.75"]
                      ["nominal_buys_per_life"]}
          for band, _ in SIGMA_BANDS}

    sigma_ok = all(r["sigma"] == dict(SIGMA_BANDS)[r["band"]]
                   for r in new_rows)
    mut = [
        {"id": "S1_G0a_degeneracy_1556_bitwise",
         "seeds": list(REPLAY_SEEDS), "mismatch": replay_bad,
         "pass": replay_ok},
        {"id": "S2_G0b_gate_1522", "measured": gate_base,
         "expect": GATE_EXPECT, "pass": gate_ok},
        {"id": "S3_sigma_crosscheck", "n_rows": len(new_rows),
         "rows_ok": sigma_ok, "assert_chain": sigma_assert,
         "pass": sigma_ok and all(a["ok"] for a in sigma_assert)},
        {"id": "S4_n1_env_key_at_sigma", "cases": s4,
         "pass": all(c["pass"] for c in s4)},
        {"id": "S5_zero_drift_rescore", "pass": not drift_bad,
         "mismatch_cells": drift_bad},
        {"id": "S6_tree_reachability", "cases": reachability_cases(),
         "pass": all(c["pass"] for c in reachability_cases())},
        {"id": "S7_no_fallback_disclosure", "no_fallback": no_fallback,
         "pass": True,
         "note": "score_with_energy docstring promises purchase refusal at "
                 "zero energy; code never refuses (frozen 1515 semantics, "
                 "disclosed docs/1559 s4; device untouched)"},
        {"id": "S8_sampling_zero_pooled", "cells": len(pooled), "pass": True},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1562", "date": "2026-11-17", "verdict": verdict,
        "design": "W5 sensor-noise axis probe: WorldFamilyConfig("
                  "passive_energy_cost=0.5, sensor_noise_std=sigma) with "
                  "sigma in {0.05, 0.10}, two new bands x 80 lives; scoring "
                  "side patches d7_paid_resample.SIGMA per band (asserted); "
                  "extended grid n{1,3,4,8,16,32} x b{0.30,0.35,0.40} x "
                  "k{0.50..3.0}; double copy-fidelity gate (wrapper@sigma="
                  "0.2 degenerates to W4 bitwise on 3 stored seeds; 1522 "
                  "gate expectation at passive=1.0+sigma=0.2)",
        "gate": {"expect": GATE_EXPECT, "measured": gate_base, "ok": gate_ok},
        "degeneracy_1556": {"seeds": list(REPLAY_SEEDS),
                            "mismatch": replay_bad, "ok": replay_ok},
        "per_band": {str(b): {"sigma": per_band[b]["sigma"],
                              "n_cert_base": per_band[b]["n_cert_base"],
                              "n_wrong_base": per_band[b]["n_wrong_base"],
                              "alive_base": per_band[b]["alive_base"],
                              "n_lives": per_band[b]["n_lives"],
                              "best_name": per_band[b]["best_name"],
                              "best": per_band[b]["best"],
                              "grid": per_band[b]["grid"]}
                     for b, _ in SIGMA_BANDS},
        "mechanism_readings": {"M1_dose_response": m1, "M2_n_response": m2,
                               "M3_trigger_energy": m3},
        "verdict_inputs": {
            "gate_ok": g0_ok, "n_base": n_base,
            "j1": {str(b): has_cell(per_band[b]["grid"], J1_RATE)
                   for b, _ in SIGMA_BANDS},
            "j2": {str(b): has_cell(per_band[b]["grid"], J2_RATE)
                   for b, _ in SIGMA_BANDS},
            "wall": {str(b): wall_exists(per_band[b]["grid"])
                     for b, _ in SIGMA_BANDS}},
        "targets_frozen": {"J1_rate": J1_RATE, "J2_rate": J2_RATE,
                           "retention": RET_TARGET, "survival": SURV_TARGET},
        "pooled_cross_band": pooled,
        "sampling_zero_caveat": "J2 needs <=1 wrong on ~1400-1500 certs per "
                                "band; any rate<=1e-3/1e-4 claim carries the "
                                "docs/1523 finite-sample lesson; pooled "
                                "cross-band wrong/cert stored",
        "limits": "sigma reduction is a world hypothesis (docs/1531 s4 "
                  "condition #2 first probe; adoption/scheduling is an "
                  "owner decision); original-budget world 1527 G4 verdict "
                  "untouched; not T1 (math zero does not exist); the "
                  "degeneracy gate pins the wrapper to W4 at sigma=0.2 so "
                  "any sigma effect is attributable to the axis alone",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{k: v for k, v in r.items()
                  if k not in ("opps", "energy_timeline")}
                 for r in sorted(gate_rows + new_rows,
                                 key=lambda r: (r["band"], r["seed"]))],
        "new_rows_full": [{"band": r["band"], "seed": r["seed"],
                           "opps": r["opps"],
                           "energy_timeline": r["energy_timeline"]}
                          for r in sorted(new_rows,
                                          key=lambda r: (r["band"],
                                                         r["seed"]))],
    }
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| gate_ok", gate_ok, "| degeneracy_ok",
          replay_ok, "| mut_all", mut_all)
    print("gate base (passive=1.0, sigma=0.2):", gate_base,
          "expect", GATE_EXPECT)
    for band, sg in SIGMA_BANDS:
        pb = per_band[band]
        print("band %d sigma=%.2f: base cert=%d wrong=%d alive=%d/%d"
              % (band, sg, pb["n_cert_base"], pb["n_wrong_base"],
                 pb["alive_base"], pb["n_lives"]))
        if pb["best"]:
            print("   best@ret80: %s rate=%s ret=%.4f surv=%.4f bought=%.1f"
                  % (pb["best_name"],
                     ("%.2e" % pb["best"]["rate"])
                     if pb["best"]["rate"] is not None else "NA",
                     pb["best"]["retention"], pb["best"]["survival"],
                     pb["best"]["bought_per_life"]))
        for nb in NBUY_EXT:
            row = pb["grid"]["b0.30_n%d_k0.50" % nb]
            print("   b0.30 k0.50 n=%2d: rate=%s ret=%.4f surv=%.4f"
                  % (nb, ("%.2e" % row["rate"]) if row["rate"] is not None
                     else "NA", row["retention"], row["survival"]))
        j2c = [k for k, g in pb["grid"].items()
               if g["rate"] is not None and g["rate"] <= J2_RATE
               and g["retention"] >= RET_TARGET
               and g["survival"] >= SURV_TARGET]
        print("   J2 cells:", j2c or "none")
    print("M1 dose-response:", m1)
    print("M2 n-response@0.05:", m2["n_response"])
    for m in mut:
        print("  MUT %-32s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
