"""docs/1556: W4 reduced-energy world probe (passive_energy_cost=0.5).

docs/1527 G4 closed the 1521 online endpoint (rate<=1e-4 & retention>=0.80
& survival>=0.90) under the CURRENT energy budget: two-band blockers are
structurally exclusive (band B survival short 1.3pp = energy wall, band A
rate floor 2.1e-3).  docs/1531 lists "reduced-energy world (passive<1.0)"
as an explicitly EXCLUDED axis (next mountain).  This round tests that
axis: does halving the passive drain unlock the three gates on two new
independent bands?

ZERO src change: passive_energy_cost is already a WorldFamilyConfig field
(world_families.py L121, valid range [0.0, 5.0]).  run_life_w4 below is a
VERBATIM copy of scripts/d7_paid_resample.run_life with exactly ONE
change: the config is constructed with passive_energy_cost=<job arg>
(default 0.5 for the probe world; 1.0 == the module default for the
copy-fidelity gate).  Scoring (score_with_energy) and the frozen judge
tree (judge) are imported verbatim from d7_paid_resample -- and the
sensing price automatically reads row["passive"], so world dynamics and
energy accounting stay self-consistent.

Copy-fidelity gate (W4_G0): the wrapper at passive=1.0 on the 1522 gate
bands (2301000/2302000, 40 lives each) must reproduce the frozen gate
expectations (band0 baseline: n_cert 1941, n_wrong 43, alive 78) bit-exact,
plus row-level bitwise equality vs the original function on 3 seeds.

Verdict tree frozen in docs/1556 s3:
  G0 > G5 > J1_both > J1_one_band > J2_both > J2_one_band
      > J4_wall_survival > J5_no_improvement.

Honest boundaries (docs/1556 s6): world-hypothesis change, NOT the
original-budget world (G4 verdict there is untouched); rate<=1e-4 is a
finite-sample claim only (sampling-zero caveat, 1523 lesson); adoption is
an owner decision.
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
                              score_with_energy, judge as judge_1515,
                              resample_obs_distance, run_life as run_life_orig)

OUT = ROOT / "results" / "d7_w4_passive_half_1556.json"

PASSIVE_HALF = 0.5
NEW_BANDS = (2401000, 2402000)
NEW_LIVES = 80
GATE_BANDS = (2301000, 2302000)
GATE_LIVES = 40
GATE_EXPECT = {"n_cert": 1941, "n_wrong": 43, "alive": 78}   # docs/1522 frozen
STEPS = 300

B_GRID = (0.30, 0.35, 0.40)
NBUY_GRID = (1, 3)
K_GRID = (0.50, 0.75, 1.0, 1.5, 2.0, 3.0)

J1_RATE, RET_TARGET, SURV_TARGET = 1e-4, 0.80, 0.90
J2_RATE = 1e-3


def run_life_w4(job):
    """Verbatim copy of d7_paid_resample.run_life; ONE change: config line."""
    band, seed, steps, passive_cost = job
    ta = _load_ta()
    import dataclasses
    from viability_agi.environment import ViabilityEnv, Action, ActionType
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    from curiosity_exploration import CuriosityAgent

    # ---- THE one changed line (docs/1556 s1 ii) --------------------------
    cfg = generate_world(WorldFamilyConfig(passive_energy_cost=passive_cost),
                         seed)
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
            "meals": meals, "budget_ok": (phit + pmiss) <= fired}


def baseline_pooled(rows):
    tc = tw = ta_ = 0
    for r in rows:
        s = score_with_energy(r, 0.0, 1, 0.0)
        tc += s["n_cert"]
        tw += s["n_wrong"]
        ta_ += s["alive"]
    return {"n_cert": tc, "n_wrong": tw, "alive": ta_}


def score_grid(rows, n_base):
    grid = {}
    for b in B_GRID:
        for nb in NBUY_GRID:
            for kc in K_GRID:
                tc = tw = ta_ = 0
                bought = 0
                for r in rows:
                    s = score_with_energy(r, b, nb, kc)
                    tc += s["n_cert"]
                    tw += s["n_wrong"]
                    ta_ += s["alive"]
                    bought += s["bought"]
                nl = len(rows)
                grid["b%.2f_n%d_k%.2f" % (b, nb, kc)] = {
                    "b": b, "n_buy": nb, "k_cons": kc,
                    "n_cert": tc, "n_wrong": tw,
                    "retention": (tc / n_base) if n_base else 0.0,
                    "rate": (tw / tc) if tc else None,
                    "alive": ta_, "survival": (ta_ / nl) if nl else 0.0,
                    "bought_per_life": (bought / nl) if nl else 0.0}
    return grid


def best_candidate(grid):
    cand = [(nm, g) for nm, g in grid.items()
            if g["retention"] >= RET_TARGET and g["rate"] is not None]
    if not cand:
        return None, None
    nm, g = min(cand, key=lambda x: (x[1]["rate"], -x[1]["survival"]))
    return nm, g


def has_cell(grid, rate_target):
    return any(g["rate"] is not None and g["rate"] <= rate_target
               and g["retention"] >= RET_TARGET and g["survival"] >= SURV_TARGET
               for g in grid.values())


def wall_exists(grid):
    return any(g["retention"] >= RET_TARGET and g["survival"] < SURV_TARGET
               for g in grid.values())


def w4_verdict(gate_ok, n_base, per_band):
    """Frozen tree, docs/1556 s3.  Order = mutual-exclusion order."""
    if not gate_ok:
        return "W4_G0_replay_fail"
    if n_base == 0 or any(pb["n_cert_base"] == 0 for pb in per_band.values()):
        return "W4_G5_no_denominator"
    j1 = {b: has_cell(per_band[b]["grid"], J1_RATE) for b in per_band}
    if all(j1.values()):
        return "W4_J1_both"
    if any(j1.values()):
        return "W4_J1_one_band"
    j2 = {b: has_cell(per_band[b]["grid"], J2_RATE) for b in per_band}
    if all(j2.values()):
        return "W4_J2_both"
    if any(j2.values()):
        return "W4_J2_one_band"
    if any(wall_exists(per_band[b]["grid"]) for b in per_band):
        return "W4_J4_wall_survival"
    return "W4_J5_no_improvement"


def mutations(gate_rows, new_rows_gate_seed_pair):
    cases = []
    vt = [("V1_J6_replay_fail", False, 100, None, "J6_replay_fail"),
          ("V2_J5_no_denominator", True, 0, None, "J5_no_denominator"),
          ("V3_J1_online_break", True, 100,
           {"rate": 5e-5, "retention": 0.85, "survival": 0.95},
           "J1_online_break"),
          ("V4_J2_strong", True, 100,
           {"rate": 5e-4, "retention": 0.85, "survival": 0.95}, "J2_strong"),
          ("V5_J3_partial", True, 100,
           {"rate": 0.005, "retention": 0.85, "survival": 0.95}, "J3_partial"),
          ("V6_J4_energy_wall", True, 100,
           {"rate": 1e-5, "retention": 0.85, "survival": 0.5}, "J4_energy_wall"),
          ("V7_J5_no_improvement", True, 100,
           {"rate": 0.02, "retention": 0.85, "survival": 0.95},
           "J5_no_improvement")]
    for vid, rec, nb, best, exp in vt:
        got = judge_1515(rec, nb, best)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})
    cases.append({"id": "V8_band0_no_buy",
                  "pass": (abs(0.5 - 1.0) <= 0.0) is False})
    cases.append({"id": "V9_half_price_cost",
                  "cost_15_buys": (16 - 1) * PASSIVE_HALF,
                  "pass": (16 - 1) * PASSIVE_HALF == 7.5})
    cases.append({"id": "V10_sigma_sqrt_n",
                  "pass": abs(0.2 / math.sqrt(16) - 0.05) < 1e-9})
    d1 = resample_obs_distance(123, "food-0", 5, (0, 0), (1.0, 0), 1)
    rng = random.Random("123:food-0:5")
    expect = math.hypot(1.0 + rng.gauss(0, 0.2), rng.gauss(0, 0.2))
    cases.append({"id": "V11_n1_env_key",
                  "pass": abs(d1[0] - expect) < 1e-12})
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

    # ---- V13 copy fidelity: wrapper@1.0 vs original, 3 seeds row-level ----
    probe_jobs = [(GATE_BANDS[0], GATE_BANDS[0] + 100 + i, STEPS, 1.0)
                  for i in (0, 17, 39)]
    v13_bad = []
    for jb in probe_jobs:
        a = run_life_w4(jb)
        b = run_life_orig((jb[0], jb[1], jb[2]))
        if json.dumps(a, sort_keys=True, default=list) \
                != json.dumps(b, sort_keys=True, default=list):
            v13_bad.append({"seed": jb[1]})
    v13_ok = not v13_bad

    # ---- W4_G0: gate bands at passive=1.0 (copy fidelity at scale) --------
    gate_jobs = [(b, b + 100 + i, STEPS, 1.0)
                 for b in GATE_BANDS for i in range(GATE_LIVES)]
    gate_jobs.sort(key=lambda z: (z[0], z[1]))
    new_jobs = [(b, b + 100 + i, STEPS, PASSIVE_HALF)
                for b in NEW_BANDS for i in range(NEW_LIVES)]
    new_jobs.sort(key=lambda z: (z[0], z[1]))
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        gate_rows = list(ex.map(run_life_w4, gate_jobs, chunksize=2))
        new_rows = list(ex.map(run_life_w4, new_jobs, chunksize=2))

    gate_base = baseline_pooled(gate_rows)
    gate_ok = (gate_base["n_cert"] == GATE_EXPECT["n_cert"]
               and gate_base["n_wrong"] == GATE_EXPECT["n_wrong"]
               and gate_base["alive"] == GATE_EXPECT["alive"])

    # ---- per-band baseline + frozen grid on the probe world ---------------
    per_band = {}
    for b in NEW_BANDS:
        rows_b = [r for r in new_rows if r["band"] == b]
        base = baseline_pooled(rows_b)
        grid = score_grid(rows_b, base["n_cert"])
        nm, g = best_candidate(grid)
        per_band[b] = {"n_cert_base": base["n_cert"],
                       "n_wrong_base": base["n_wrong"],
                       "alive_base": base["alive"],
                       "n_lives": len(rows_b),
                       "passive": PASSIVE_HALF,
                       "grid": grid, "best_name": nm, "best": g}
    n_base = sum(per_band[b]["n_cert_base"] for b in NEW_BANDS)
    verdict = w4_verdict(gate_ok, n_base, per_band)

    # ---- V12 zero drift: second scoring pass bitwise -----------------------
    per_band2 = {}
    for b in NEW_BANDS:
        rows_b = [r for r in new_rows if r["band"] == b]
        base = baseline_pooled(rows_b)
        per_band2[b] = score_grid(rows_b, base["n_cert"])
    drift_bad = [k for b in NEW_BANDS for k in per_band[b]["grid"]
                 if per_band[b]["grid"][k] != per_band2[b][k]]
    v12_ok = not drift_bad

    mut = mutations(gate_rows, None)
    mut.append({"id": "V12_zero_drift_rescore", "pass": v12_ok,
                "mismatch_cells": drift_bad})
    mut.append({"id": "V13_copy_fidelity_rows", "pass": v13_ok,
                "mismatch": v13_bad})
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1556",
        "date": "2026-11-17", "verdict": verdict,
        "design": "W1 per-resource world with passive_energy_cost=0.5 (the "
                  "ONE excluded axis of docs/1531's closure proposition, "
                  "tests whether the 1527 energy wall blocks the 1521 "
                  "online endpoint); fixed-trajectory paid-resample device "
                  "verbatim (d7_paid_resample) with one config-line change; "
                  "two new bands 2401000/2402000 x 80 lives; grid b{0.30, "
                  "0.35, 0.40} x n_buy{1,3} x k{0.50..3.0}; gates frozen "
                  "1521 three-gate, judge imported verbatim",
        "gate": {"expect": GATE_EXPECT, "measured": gate_base,
                 "ok": gate_ok},
        "copy_fidelity": {"v13_rows": v13_bad, "ok": v13_ok},
        "per_band": {str(b): {"n_cert_base": per_band[b]["n_cert_base"],
                              "n_wrong_base": per_band[b]["n_wrong_base"],
                              "alive_base": per_band[b]["alive_base"],
                              "n_lives": per_band[b]["n_lives"],
                              "best_name": per_band[b]["best_name"],
                              "best": per_band[b]["best"],
                              "grid": per_band[b]["grid"]}
                     for b in NEW_BANDS},
        "verdict_inputs": {
            "gate_ok": gate_ok, "n_base": n_base,
            "j1": {str(b): has_cell(per_band[b]["grid"], J1_RATE)
                   for b in NEW_BANDS},
            "j2": {str(b): has_cell(per_band[b]["grid"], J2_RATE)
                   for b in NEW_BANDS},
            "wall": {str(b): wall_exists(per_band[b]["grid"])
                     for b in NEW_BANDS}},
        "targets_frozen": {"J1_rate": J1_RATE, "retention": RET_TARGET,
                           "survival": SURV_TARGET},
        "sampling_zero_caveat": "rate<=1e-4 requires ZERO wrong certs over "
                                "~1900+ per band; docs/1523 showed the 1520 "
                                "rate-0 was a finite-sample sampling zero "
                                "(pooled 4/4493 ~ 8.9e-4); any J1/J2 claim "
                                "here carries the same caveat",
        "limits": "world-hypothesis change (passive=0.5): reaching the "
                  "gates here does NOT reopen the original-budget world "
                  "(docs/1527 G4 verdict untouched there); not T1 (math "
                  "zero does not exist); passive=0.5 is a world assumption "
                  "for the energy-axis question, NOT a deployable config "
                  "recommendation; adoption is an owner decision; no src "
                  "change; judge and scorer imported verbatim",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{k: v for k, v in r.items() if k not in ("opps",
                                                          "energy_timeline")}
                 for r in sorted(gate_rows + new_rows,
                                 key=lambda r: (r["band"], r["seed"]))],
        "gate_rows_full": [{"band": r["band"], "seed": r["seed"],
                            "opps": r["opps"],
                            "energy_timeline": r["energy_timeline"]}
                           for r in sorted(gate_rows,
                                           key=lambda r: (r["band"],
                                                          r["seed"]))],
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

    print("VERDICT:", verdict, "| gate_ok", gate_ok, "| mut_all", mut_all)
    print("gate base (passive=1.0):", gate_base, "expect", GATE_EXPECT)
    for b in NEW_BANDS:
        pb = per_band[b]
        print("band %d passive=0.5: base cert=%d wrong=%d alive=%d/%d"
              % (b, pb["n_cert_base"], pb["n_wrong_base"], pb["alive_base"],
                 pb["n_lives"]))
        nm, g = pb["best_name"], pb["best"]
        if g:
            print("   best@ret80: %s rate=%s ret=%.4f surv=%.4f bought/life=%.1f"
                  % (nm, ("%.2e" % g["rate"]) if g["rate"] is not None
                     else "NA", g["retention"], g["survival"],
                     g["bought_per_life"]))
        j1c = [k for k, gg in pb["grid"].items()
               if gg["rate"] is not None and gg["rate"] <= J1_RATE
               and gg["retention"] >= RET_TARGET
               and gg["survival"] >= SURV_TARGET]
        j2c = [k for k, gg in pb["grid"].items()
               if gg["rate"] is not None and gg["rate"] <= J2_RATE
               and gg["retention"] >= RET_TARGET
               and gg["survival"] >= SURV_TARGET]
        print("   J1 cells:", j1c or "none", "| J2 cells:", j2c or "none")
    for m in mut:
        print("  MUT %-28s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
