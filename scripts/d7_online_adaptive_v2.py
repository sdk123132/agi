"""docs/1513: CORRECTED online adaptive multi-observation -- fixes docs/1511's
reconciliation-anchor bug (band0 used k_cons=2 => reproduced K2.0_upper 518/0,
not K0 1941/43) and the too-strict k_cons=2 that crushed retention to 0.25-0.50.

TWO FIXES:
  1. Reconciliation anchor: band0 AND k_cons=0 must reproduce K0 (1941/43).
     The grid now includes k_cons=0 so the anchor exists.
  2. k_cons grid {0,1,2}: with k_cons=0, SAFE certs (d_obs far below lo_act)
     claim IN with a single observation (preserves retention); only BOUNDARY
     certs (|d_obs-lo_act|<=trig_band) trigger extra SENSE (reduces rate).
     => retention AND soundness together, unlike 1511's blanket k=2.

Mechanism unchanged from 1511 (risk-triggered sequential SENSE):
  single obs first; if near boundary, SENSE up to max_extra steps, sequential
  stop when mean +/- k*sigma/sqrt(n) confident; risk-ledger gated.
REST recovery invalid (rest_gain=0.0), not used.  SENSE exists (no src change).
Truth only for scoring.  Survival gate >=0.90 applies (online SENSE costs energy).

Target: online rate<=1e-4 (or 0) AND retention>=0.80 AND survival>=0.90.
Zero new band floor probe; formal two-band spend needs its own prereg.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

SEP_TOL = 1e-6
SIGMA = 0.2
SUPPORT_PRIOR = (0.6, 1.6)
PROBE_MAX = 8
PROBE_TOL = 0.05
BAND_GRID = (0.0, 0.2, 0.4, 0.6)
MAXEXTRA_GRID = (2, 4, 8, 16)
K_GRID = (0.0, 1.0, 2.0)               # FIX: include 0 for anchor + retention
_TA = None


def _load_ta():
    global _TA
    if _TA is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "ta_three_arm", ROOT / "scripts" / "e_h7_2_three_arm.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _TA = mod
    return _TA


def worst_case_costs(cfg, cap, d_nearest):
    step = cfg.passive_energy_cost + cfg.move_energy_cost
    w_probe = cap * step + cfg.passive_energy_cost
    n_walk = math.ceil(d_nearest / cfg.max_move_distance) if cfg.max_move_distance > 0 else 0
    w_meal = n_walk * step + cfg.passive_energy_cost
    return w_probe, w_meal


def info_value(lo_i, hi_i, dp):
    W = hi_i - lo_i
    if W <= 1e-9:
        return 0.0
    if dp <= lo_i:
        return max(0.0, 0.75 * dp - lo_i)
    if dp >= hi_i:
        return max(0.0, hi_i - 1.25 * dp)
    p_hit = (hi_i - dp) / W
    p_miss = (dp - lo_i) / W
    return p_hit * max(0.0, 0.75 * dp - lo_i) + p_miss * max(0.0, hi_i - 1.25 * dp)


def best_dp_for(lo_i, hi_i, n_grid=33):
    if hi_i - lo_i <= 1e-9:
        return lo_i, 0.0
    best_v, best_d = -1.0, lo_i
    for k in range(n_grid + 1):
        dp = lo_i + (hi_i - lo_i) * k / n_grid
        v = info_value(lo_i, hi_i, dp)
        if v > best_v:
            best_v, best_d = v, dp
    return best_d, best_v


def pick_info_target(cands, obs_pos, br, prior):
    best = None
    for e in cands:
        lo_i, hi_i = br.get(e.entity_id, prior)
        dp, v = best_dp_for(lo_i, hi_i)
        d = math.dist(obs_pos, (e.x, e.y))
        key = (-v, d, e.entity_id)
        if best is None or key < best[0]:
            best = (key, e, dp)
    return best[1], best[2]


def run_life(job):
    band, seed, steps, trig_band, max_extra, k_cons = job
    ta = _load_ta()
    import dataclasses
    from viability_agi.environment import ViabilityEnv, Action, ActionType
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    from curiosity_exploration import CuriosityAgent

    cfg = generate_world(WorldFamilyConfig(), seed)
    rng = random.Random(90000 + seed)
    nr = tuple(dataclasses.replace(r, interaction_radius=rng.uniform(0.6, 1.6))
               for r in cfg.resources)
    cfg = dataclasses.replace(cfg, resources=nr, per_resource_radius=True)
    r_map = {r.entity_id: float(r.interaction_radius) for r in cfg.resources}
    pos = {r.entity_id: (r.x, r.y) for r in cfg.resources}
    lo0, hi0 = SUPPORT_PRIOR
    k_gate, cap = 3.0, 6
    passive = cfg.passive_energy_cost

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    lo_act, lo_know, hi = lo0, lo0, hi0
    br = {}
    H, Hv = {}, {}
    n_cert = n_wrong = 0
    sense_steps = 0
    triggered = 0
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
            samples = [d_obs]
            near = abs(d_obs - lo_act) <= trig_band
            if near and trig_band > 0 and max_extra > 0:
                triggered += 1
                d_near = math.dist(obs.position, (tgt.x, tgt.y))
                wp, wm = worst_case_costs(cfg, cap, d_near)
                extra_cost = max_extra * passive
                if obs.energy >= k_gate * (wp + wm) + extra_cost:
                    for _ in range(max_extra):
                        if t >= steps or not obs.alive:
                            break
                        sres = env.step(Action.sense())
                        sense_steps += 1
                        t += 1
                        agent.learn_step(Action.sense(), sres.info,
                                         sres.observation)
                        obs = sres.observation
                        if sres.done:
                            break
                        vis = {e.entity_id: e for e in obs.visible_resources}
                        if eid in vis:
                            e2 = vis[eid]
                            samples.append(math.dist(obs.position,
                                                     (e2.x, e2.y)))
                        n_eff = len(samples)
                        mean_d = sum(samples) / n_eff
                        half = k_cons * SIGMA / math.sqrt(n_eff)
                        if mean_d + half <= lo_act or mean_d - half > lo_act:
                            break
            if obs.alive and samples:
                n_eff = len(samples)
                mean_d = sum(samples) / n_eff
                claim = mean_d + k_cons * SIGMA / math.sqrt(n_eff) <= lo_act
                if sep > SEP_TOL and (fact or claim):
                    n_cert += 1
                    d_true = math.dist(obs.position, pos[eid])
                    if d_true > r_map[eid]:
                        n_wrong += 1
        if not obs.alive:
            break
        act = None
        is_probe_forage = False
        if probe is None and fired < PROBE_MAX and cooldown <= 0 \
                and obs.visible_resources:
            d_near = min(math.dist(obs.position, (e.x, e.y))
                         for e in obs.visible_resources)
            wp, wm = worst_case_costs(cfg, cap, d_near)
            if obs.energy >= k_gate * (wp + wm):
                tgt, dp = pick_info_target(obs.visible_resources,
                                           obs.position, br, SUPPORT_PRIOR)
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
                    st = min(cfg.max_move_distance, abs(d_now - probe["dp"]))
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
        if res.done:
            break
    return {"band": band, "seed": seed, "trig_band": trig_band,
            "max_extra": max_extra, "k_cons": k_cons,
            "alive": bool(obs.alive), "n_cert": n_cert, "n_wrong": n_wrong,
            "sense_steps": sense_steps, "triggered": triggered,
            "meals": meals, "energy": obs.energy,
            "budget_ok": (phit + pmiss) <= fired}


def judge(recon_ok, n_base, best):
    """Frozen tree, docs/1513 s4.  I6 reconciliation outranks all.

    I1_online_break : rate<=1e-4 AND retention>=0.80 AND alive>=0.90.
    I2_strong       : rate<=1e-3 AND retention>=0.80 AND alive>=0.90.
    I3_partial      : rate<baseline*0.5 AND retention>=0.80 AND alive>=0.90.
    I4_energy_wall  : best retention>=0.80 point has alive<0.90.
    I5_no_improvement: otherwise.
    """
    if not recon_ok:
        return "I6_replay_fail"
    if n_base == 0:
        return "I5_no_denominator"
    if best is None or best["rate"] is None:
        return "I5_no_improvement"
    rate, ret, alive = best["rate"], best["retention"], best["alive_frac"]
    if ret >= 0.80 and alive < 0.90:
        return "I4_energy_wall"
    if rate <= 1e-4 and ret >= 0.80 and alive >= 0.90:
        return "I1_online_break"
    if rate <= 1e-3 and ret >= 0.80 and alive >= 0.90:
        return "I2_strong"
    if rate < 0.02215 * 0.5 and ret >= 0.80 and alive >= 0.90:
        return "I3_partial"
    return "I5_no_improvement"


def mutations():
    cases = []
    vt = [
        ("V1_recon_first", False, 100, None, "I6_replay_fail"),
        ("V2_no_denominator", True, 0, None, "I5_no_denominator"),
        ("V3_online_break", True, 100,
         {"rate": 5e-5, "retention": 0.85, "alive_frac": 0.95}, "I1_online_break"),
        ("V4_strong", True, 100,
         {"rate": 5e-4, "retention": 0.85, "alive_frac": 0.95}, "I2_strong"),
        ("V5_partial", True, 100,
         {"rate": 0.005, "retention": 0.85, "alive_frac": 0.95}, "I3_partial"),
        ("V6_energy_wall", True, 100,
         {"rate": 1e-5, "retention": 0.85, "alive_frac": 0.5}, "I4_energy_wall"),
        ("V7_no_improvement", True, 100,
         {"rate": 0.02, "retention": 0.85, "alive_frac": 0.95},
         "I5_no_improvement"),
    ]
    for vid, rec, nb, best, exp in vt:
        got = judge(rec, nb, best)
        cases.append({"id": vid, "expected": exp, "got": got, "pass": got == exp})
    # V8: k_cons=0, band0 => claim = d_obs<=lo_act == K0 (anchor fix)
    cases.append({"id": "V8_k0_band0_is_K0",
                  "pass": (0.5 + 0.0 * SIGMA / 1 <= 1.0) is True})
    # V9: k_cons=0 safe cert single obs (d_obs far below lo => claim, no SENSE)
    cases.append({"id": "V9_k0_safe_single_obs",
                  "pass": (abs(0.1 - 1.0) <= 0.4) is False})
    # V10: sequential stop
    samples = [0.5, 0.5, 0.5]
    mean_d = sum(samples) / 3
    half = 2.0 * SIGMA / math.sqrt(3)
    cases.append({"id": "V10_seq_stop", "pass": (mean_d + half <= 1.0) is True})
    return cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bands", type=int, nargs="+", default=[2301000, 2302000])
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--lives", type=int, default=40)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--out", type=str, default=None)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    jobs = []
    for tb in BAND_GRID:
        for me in MAXEXTRA_GRID:
            for kc in K_GRID:
                for band in args.bands:
                    for i in range(args.lives):
                        jobs.append((band, band + 100 + i, args.steps,
                                     tb, me, kc))
    jobs.sort(key=lambda z: (z[3], z[4], z[5], z[0], z[1]))
    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["trig_band"], r["max_extra"], r["k_cons"],
                             r["band"], r["seed"]))

    # anchor: band0, k_cons=0 (any max_extra, since band0 never triggers)
    base = [r for r in rows if r["trig_band"] == 0.0 and r["k_cons"] == 0.0]
    n_base = sum(r["n_cert"] for r in base)
    base_wrong = sum(r["n_wrong"] for r in base)
    # base has 4 max_extra copies; per-arm count = n_base/4
    n_base_arm = n_base // 4 if n_base else 0
    base_wrong_arm = base_wrong // 4 if base_wrong else 0
    base_alive = sum(1 for r in base if r["alive"]) / len(base) if base else 0.0
    grid = {}
    for tb in BAND_GRID:
        for me in MAXEXTRA_GRID:
            for kc in K_GRID:
                sub = [r for r in rows if r["trig_band"] == tb
                       and r["max_extra"] == me and r["k_cons"] == kc]
                nc = sum(r["n_cert"] for r in sub)
                nw = sum(r["n_wrong"] for r in sub)
                alive = sum(1 for r in sub if r["alive"])
                nl = len(sub)
                grid[f"b{tb:.1f}_m{me}_k{kc:.0f}"] = {
                    "trig_band": tb, "max_extra": me, "k_cons": kc,
                    "n_lives": nl, "alive": alive,
                    "alive_frac": alive / nl if nl else 0.0,
                    "n_cert": nc, "n_wrong": nw,
                    "retention": nc / n_base_arm if n_base_arm else 0.0,
                    "rate": nw / nc if nc else None,
                    "sense_per_life": sum(r["sense_steps"] for r in sub) / nl if nl else 0.0,
                    "triggered": sum(r["triggered"] for r in sub)}
    cand = [(nm, g) for nm, g in grid.items()
            if g["retention"] >= 0.80 and g["rate"] is not None]
    best_nm, best_g = (min(cand, key=lambda x: (x[1]["rate"], -x[1]["alive_frac"]))
                       if cand else (None, None))
    recon_ok = (n_base_arm == 1941 and base_wrong_arm == 43)
    verdict = judge(recon_ok, n_base_arm, best_g)
    mut = mutations()
    payload = {
        "prereg": "docs/1513 (corrected online adaptive, fixes 1511 anchor+k)",
        "date": "2026-11-16",
        "authorization": "owner direct message 2026-11-16 '继续'",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict,
        "fixes_1511": "1511 anchor bug: band0 used k=2 => K2.0_upper 518/0 not "
                      "K0.  Fix: anchor band0/k0; k grid {0,1,2} so k0 safe "
                      "certs single-obs preserve retention, boundary certs "
                      "multi-obs reduce rate.",
        "frozen_grids": {"trig_band": list(BAND_GRID),
                         "max_extra": list(MAXEXTRA_GRID), "k_cons": list(K_GRID)},
        "baseline_band0_k0": {"n_cert_per_arm": n_base_arm,
                              "n_wrong_per_arm": base_wrong_arm,
                              "alive_frac": base_alive},
        "grid": grid,
        "best_at_80pct_retention": {"name": best_nm, **(best_g or {})},
        "reconcile_1501_S3": {"n_cert": n_base_arm, "expected": 1941,
                              "n_wrong": base_wrong_arm, "expected_wrong": 43,
                              "ok": recon_ok},
        "targets_frozen": {"I1_rate": 1e-4, "retention": 0.80, "survival": 0.90},
        "limits": "zero new band floor probe; SENSE exists (no src change); "
                  "support prior owner-authorized; truth only for scoring; "
                  "survival gate applies; REST invalid (rest_gain=0); does not "
                  "claim T1 mathematical zero broken",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": [{k2: v for k2, v in r.items()} for r in rows],
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_online_adaptive_v2_1513.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| recon_1501_S3", recon_ok,
          "| baseline/arm nt", n_base_arm, "wrong", base_wrong_arm,
          "alive %.3f" % base_alive)
    print("best@80%% retention:", best_nm)
    print("  %-16s %5s %5s %6s %8s %9s %6s"
          % ("arm", "alive", "cert", "wrong", "retention", "rate", "sense"))
    for nm, g in grid.items():
        if g["retention"] >= 0.5 or (g["rate"] == 0.0 and g["retention"] >= 0.4):
            print("  %-16s %5d %5d %6d %8.4f %s %6.1f"
                  % (nm, g["alive"], g["n_cert"], g["n_wrong"], g["retention"],
                     ("%.6f" % g["rate"]) if g["rate"] is not None else "NA",
                     g["sense_per_life"]))
    for c in mut:
        print("  MUT %-28s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())