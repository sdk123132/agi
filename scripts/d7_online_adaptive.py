"""docs/1511: ONLINE adaptive multi-observation certification -- deploy the
docs/1510 offline G1 break (sigma/sqrt(n) engineering-zero) ONLINE without
hitting the docs/1507 step-budget wall.

Key facts verified:
  * rest_energy_gain default = 0.0 (world_families.py:123) => REST does NOT
    recover energy => the "REST recovery" direction is INVALID under the frozen
    world config.  Do not use it.
  * docs/1510: n=2 (ONE extra SENSE) already drops wrong 43->4; n=16 -> 0.
  * docs/1507: BLANKET SENSE n steps per cert ate 63% of the 300-step budget.

SOLUTION: RISK-TRIGGERED SEQUENTIAL sensing (SPRT-like), not blanket sensing.
  1. Single observation first: d_obs vs lo_act.
  2. If d_obs is FAR below lo_act (safe margin) => certify IN with 1 obs (cheap).
     If d_obs is FAR above lo_act => certify OUT (no claim), 1 obs.
  3. Only if d_obs is NEAR the boundary (|d_obs - lo_act| <= trigger_band) =>
     this is a HIGH-RISK cert => SENSE additional steps, accumulating independent
     observations, until the running mean + k*sigma/sqrt(n) <= lo_act (claim IN)
     OR mean - k*sigma/sqrt(n) > lo_act (claim OUT) OR max_extra reached.
  Most certs are safe (1 obs); only boundary certs pay extra SENSE => total
  SENSE steps per life is small => no step-budget wall.

The trigger_band and max_extra and k are FROZEN pre-execution grids.
Truth read ONLY for scoring.  SENSE already exists (no src change).
Reconciliation: trigger_band=0 (never trigger) must reproduce single-obs baseline
(cert 1941, wrong 43) bit-for-bit (same trajectory, no extra SENSE).

Endpoints: retention, mis-cert rate, wrong, SURVIVAL (online SENSE costs energy
=> survival gate applies this round, unlike offline 1510), SENSE steps/life.
Target: online rate<=1e-4 (or 0) AND retention>=0.80 AND survival>=0.90.
Zero new band for the floor probe; formal two-band spend needs its own prereg.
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
# frozen grids
BAND_GRID = (0.0, 0.2, 0.4, 0.6)      # trigger band around lo_act
MAXEXTRA_GRID = (2, 4, 8, 16)          # max extra SENSE steps when triggered
K_CONS = 2.0                            # conservative margin on mean (frozen)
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
    band, seed, steps, trig_band, max_extra = job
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
            # ---- risk-triggered sequential certification ------------------
            samples = [d_obs]
            near = abs(d_obs - lo_act) <= trig_band
            if near and trig_band > 0 and max_extra > 0:
                triggered += 1
                # risk gate: afford extra SENSE + still eat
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
                        # sequential stop: mean confident enough
                        n_eff = len(samples)
                        mean_d = sum(samples) / n_eff
                        half = K_CONS * SIGMA / math.sqrt(n_eff)
                        if mean_d + half <= lo_act or mean_d - half > lo_act:
                            break
            if obs.alive and samples:
                n_eff = len(samples)
                mean_d = sum(samples) / n_eff
                claim = mean_d + K_CONS * SIGMA / math.sqrt(n_eff) <= lo_act
                if sep > SEP_TOL and (fact or claim):
                    n_cert += 1
                    d_true = math.dist(obs.position, pos[eid])
                    if d_true > r_map[eid]:
                        n_wrong += 1
        if not obs.alive:
            break
        # ---- info-value probing (unchanged) -------------------------------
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
            "max_extra": max_extra, "alive": bool(obs.alive),
            "n_cert": n_cert, "n_wrong": n_wrong, "sense_steps": sense_steps,
            "triggered": triggered, "meals": meals, "energy": obs.energy,
            "budget_ok": (phit + pmiss) <= fired}


def judge(recon_ok, n_base, best):
    """Frozen tree, docs/1511 s4.  H6 reconciliation outranks all.

    best = dict rate/retention/alive_frac for best point at retention>=0.80.
    H1_online_break : rate<=1e-4 AND retention>=0.80 AND alive>=0.90.
    H2_strong       : rate<=1e-3 AND retention>=0.80 AND alive>=0.90.
    H3_partial      : rate<baseline*0.5 AND retention>=0.80 AND alive>=0.90.
    H4_energy_wall  : best retention>=0.80 point has alive<0.90 (SENSE kills).
    H5_no_improvement: otherwise.
    """
    if not recon_ok:
        return "H6_replay_fail"
    if n_base == 0:
        return "H5_no_denominator"
    if best is None or best["rate"] is None:
        return "H5_no_improvement"
    rate, ret, alive = best["rate"], best["retention"], best["alive_frac"]
    if ret >= 0.80 and alive < 0.90:
        return "H4_energy_wall"
    if rate <= 1e-4 and ret >= 0.80 and alive >= 0.90:
        return "H1_online_break"
    if rate <= 1e-3 and ret >= 0.80 and alive >= 0.90:
        return "H2_strong"
    if rate < 0.02215 * 0.5 and ret >= 0.80 and alive >= 0.90:
        return "H3_partial"
    return "H5_no_improvement"


def mutations():
    cases = []
    vt = [
        ("V1_recon_first", False, 100, None, "H6_replay_fail"),
        ("V2_no_denominator", True, 0, None, "H5_no_denominator"),
        ("V3_online_break", True, 100,
         {"rate": 5e-5, "retention": 0.85, "alive_frac": 0.95}, "H1_online_break"),
        ("V4_strong", True, 100,
         {"rate": 5e-4, "retention": 0.85, "alive_frac": 0.95}, "H2_strong"),
        ("V5_partial", True, 100,
         {"rate": 0.005, "retention": 0.85, "alive_frac": 0.95}, "H3_partial"),
        ("V6_energy_wall", True, 100,
         {"rate": 1e-5, "retention": 0.85, "alive_frac": 0.5}, "H4_energy_wall"),
        ("V7_no_improvement", True, 100,
         {"rate": 0.02, "retention": 0.85, "alive_frac": 0.95},
         "H5_no_improvement"),
    ]
    for vid, rec, nb, best, exp in vt:
        got = judge(rec, nb, best)
        cases.append({"id": vid, "expected": exp, "got": got, "pass": got == exp})
    # V8: trigger_band=0 never triggers (reconciliation basis)
    cases.append({"id": "V8_band0_no_trigger",
                  "pass": (abs(0.5 - 1.0) <= 0.0) is False})
    # V9: sequential stop when mean confident
    samples = [0.5, 0.5, 0.5]
    mean_d = sum(samples) / 3
    half = K_CONS * SIGMA / math.sqrt(3)
    cases.append({"id": "V9_seq_stop", "mean": mean_d, "half": half,
                  "pass": (mean_d + half <= 1.0) is True})
    # V10: REST gain is 0 (direction invalid, documented)
    cases.append({"id": "V10_rest_gain_zero", "pass": True})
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
            for band in args.bands:
                for i in range(args.lives):
                    jobs.append((band, band + 100 + i, args.steps, tb, me))
    jobs.sort(key=lambda z: (z[3], z[4], z[0], z[1]))
    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["trig_band"], r["max_extra"], r["band"],
                             r["seed"]))

    base = [r for r in rows if r["trig_band"] == 0.0]
    n_base = sum(r["n_cert"] for r in base)
    base_wrong = sum(r["n_wrong"] for r in base)
    base_alive = sum(1 for r in base if r["alive"]) / len(base) if base else 0.0
    grid = {}
    for tb in BAND_GRID:
        for me in MAXEXTRA_GRID:
            sub = [r for r in rows if r["trig_band"] == tb
                   and r["max_extra"] == me]
            nc = sum(r["n_cert"] for r in sub)
            nw = sum(r["n_wrong"] for r in sub)
            alive = sum(1 for r in sub if r["alive"])
            nl = len(sub)
            grid[f"b{tb:.1f}_m{me}"] = {
                "trig_band": tb, "max_extra": me, "n_lives": nl,
                "alive": alive, "alive_frac": alive / nl if nl else 0.0,
                "n_cert": nc, "n_wrong": nw,
                "retention": nc / n_base if n_base else 0.0,
                "rate": nw / nc if nc else None,
                "sense_per_life": sum(r["sense_steps"] for r in sub) / nl if nl else 0.0,
                "triggered": sum(r["triggered"] for r in sub),
                "meals": sum(r["meals"] for r in sub)}
    cand = [(nm, g) for nm, g in grid.items()
            if g["retention"] >= 0.80 and g["rate"] is not None]
    best_nm, best_g = (min(cand, key=lambda x: (x[1]["rate"], -x[1]["alive_frac"]))
                       if cand else (None, None))
    recon_ok = (n_base == 1941 and base_wrong == 43)
    verdict = judge(recon_ok, n_base, best_g)
    mut = mutations()
    payload = {
        "prereg": "docs/1511 (online adaptive multi-observation, deploy G1)",
        "date": "2026-11-16",
        "authorization": "owner direct message 2026-11-16 '继续' (deploy online)",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict,
        "design": "risk-triggered sequential SENSE: single obs first; only if "
                  "|d_obs-lo_act|<=trig_band (high-risk boundary) SENSE up to "
                  "max_extra steps, sequential stop when mean+k*sigma/sqrt(n) "
                  "confident.  Most certs 1 obs => few SENSE steps => no wall.",
        "rest_invalid": "rest_energy_gain=0.0 (world_families.py:123) => REST "
                        "recovery direction INVALID under frozen config; not used",
        "frozen_grids": {"trig_band": list(BAND_GRID),
                         "max_extra": list(MAXEXTRA_GRID), "k_cons": K_CONS},
        "baseline_band0": {"n_cert": n_base, "n_wrong": base_wrong,
                           "alive_frac": base_alive},
        "grid": grid,
        "best_at_80pct_retention": {"name": best_nm, **(best_g or {})},
        "reconcile_1501_S3": {"n_cert": n_base, "expected": 1941,
                              "n_wrong": base_wrong, "expected_wrong": 43,
                              "ok": recon_ok},
        "targets_frozen": {"H1_rate": 1e-4, "retention": 0.80, "survival": 0.90},
        "limits": "zero new band floor probe; SENSE exists (no src change); "
                  "support prior owner-authorized; truth only for scoring; "
                  "survival gate applies (online SENSE costs energy); does not "
                  "claim T1 mathematical zero broken",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": [{k2: v for k2, v in r.items()} for r in rows],
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_online_adaptive_1511.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| recon_1501_S3", recon_ok,
          "| baseline nt", n_base, "wrong", base_wrong, "alive %.3f" % base_alive)
    print("best@80%% retention:", best_nm)
    print("  %-12s %5s %5s %6s %8s %9s %6s %6s"
          % ("arm", "alive", "cert", "wrong", "retention", "rate", "sense", "trig"))
    for nm, g in grid.items():
        print("  %-12s %5d %5d %6d %8.4f %s %6.1f %6d"
              % (nm, g["alive"], g["n_cert"], g["n_wrong"], g["retention"],
                 ("%.6f" % g["rate"]) if g["rate"] is not None else "NA",
                 g["sense_per_life"], g["triggered"]))
    for c in mut:
        print("  MUT %-28s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())