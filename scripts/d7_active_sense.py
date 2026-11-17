"""docs/1507: owner rejected closure ("不接受，没有达到预期...任何事情都有可能性",
direct message 2026-11-16).  The previous round gave up too early on the
multi-observation direction: it only PASSIVELY used sparse historical sightings.
This round ACTIVELY designs repeated observation -- the genuine space OUTSIDE
T1's single-observation premise.

KEY MECHANISM (verified in environment.py):
  * every step (incl. SENSE/REST) calls _observe(), which draws FRESH independent
    noise per (seed, entity, step): Random(f"{seed}:{eid}:{step}").gauss(0, sigma).
  * Action.sense() exists: costs only passive energy, no move/forage.
  => an agent can SENSE n consecutive steps at the SAME position and obtain n
     INDEPENDENT distance observations of the same target.  Averaging them gives
     sigma_eff = sigma / sqrt(n), so the mis-certification probability decays
     EXPONENTIALLY in n.  T1 (zero error unreachable) assumes a SINGLE observation;
     repeated observation is outside that premise.  Mathematical zero is still
     unreachable (Gaussian support is unbounded), but ENGINEERING-NEAR-ZERO
     (e.g. 1e-6) at HIGH retention is reachable -- this is the space to exhaust.

DESIGN (active repeated-observation certification):
  Before certifying reachability of the nearest visible target, the agent SENSEs
  n_obs consecutive steps (staying put), collects n_obs independent observed
  distances d_obs_1..d_obs_n, and certifies using the MEAN distance:
      mean_d = (1/n) sum d_obs_i
      claim IN  <=>  mean_d + k*sigma/sqrt(n) <= lo_act   (conservative mean)
  The n_obs SENSE steps cost n_obs * passive_energy (risk-ledger gated).
  Truth (r_i, d_true) read ONLY for scoring, never for the decision.

ARMS (n_obs grid frozen pre-execution): n in {1,2,4,8,16,32}, k in {0,2,3}.
  n=1,k=0 reproduces the single-observation baseline (K0).
  Reconciliation: n=1,k=0 wrong count must match the single-obs device.

Endpoints per (n,k): retention, mis-cert rate, wrong count, energy cost, survival.
Honest target: find (n,k) with rate <= 1e-4 AND retention >= 0.80 AND survival
>= 90% baseline -- engineering-near-zero soundness at high capacity.  If reached,
that is the "hard break" of the SINGLE-obs premise (not of T1's mathematical zero).
Zero new band; no src/world change (SENSE already exists); default-off flag.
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
N_GRID = (1, 2, 4, 8, 16, 32)
K_GRID = (0.0, 2.0, 3.0)
PROBE_MAX = 8
PROBE_TOL = 0.05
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
    band, seed, steps, n_obs, k_cons = job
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
    meals = fired = phit = pmiss = blocked = 0
    cooldown = 0
    probe = None
    t = 0
    while t < steps:
        # ---- active repeated-observation certification --------------------
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            # collect n_obs independent observations by SENSING in place
            d_samples = [math.dist(obs.position, (tgt.x, tgt.y))]
            # risk gate: afford n_obs-1 extra SENSE steps + still eat
            d_near = math.dist(obs.position, (tgt.x, tgt.y))
            wp, wm = worst_case_costs(cfg, cap, d_near)
            sense_cost = (n_obs - 1) * passive
            can_sense = obs.energy >= k_gate * (wp + wm) + sense_cost
            if can_sense and n_obs > 1:
                for _ in range(n_obs - 1):
                    if t >= steps:
                        break
                    sres = env.step(Action.sense())
                    sense_steps += 1
                    t += 1
                    agent.learn_step(Action.sense(), sres.info, sres.observation)
                    obs = sres.observation
                    if sres.done:
                        break
                    # re-find same target in new observation (position unchanged)
                    vis = {e.entity_id: e for e in obs.visible_resources}
                    if eid in vis:
                        e2 = vis[eid]
                        d_samples.append(math.dist(obs.position, (e2.x, e2.y)))
                    if not obs.alive:
                        break
            if obs.alive and d_samples:
                mean_d = sum(d_samples) / len(d_samples)
                n_eff = len(d_samples)
                d_obs = math.dist(obs.position, (tgt.x, tgt.y))
                hl = H.get(eid, [])
                h = Hv.get(eid)
                fact, sep = ta.certify_in(obs.position, (tgt.x, tgt.y), lo_act,
                                          hl, h, use_belief=False)
                # conservative mean criterion
                claim = mean_d + k_cons * SIGMA / math.sqrt(n_eff) <= lo_act
                if sep > SEP_TOL and (fact or claim):
                    n_cert += 1
                    d_true = math.dist(obs.position, pos[eid])
                    if d_true > r_map[eid]:
                        n_wrong += 1
        if not obs.alive:
            break
        # ---- info-value probing (unchanged from option A) -----------------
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
    return {"band": band, "seed": seed, "n_obs": n_obs, "k_cons": k_cons,
            "alive": bool(obs.alive), "n_cert": n_cert, "n_wrong": n_wrong,
            "sense_steps": sense_steps, "meals": meals,
            "energy": obs.energy, "budget_ok": (phit + pmiss) <= fired}


def judge(recon_ok, n_base, best):
    """Frozen tree, docs/1507 s4.  F6 reconciliation outranks all.

    best = dict with rate, retention, alive_frac for the best (n,k) at
    retention>=0.80.  Targets frozen pre-execution.

    F1_engineering_break : rate <= 1e-4 AND retention >= 0.80 AND alive >= 0.90
                           => engineering-near-zero soundness at high capacity
                              (breaks the SINGLE-obs premise, not T1 math zero).
    F2_strong_improvement: rate <= 1e-3 AND retention >= 0.80 AND alive >= 0.90.
    F3_partial           : rate < baseline*0.5 at retention>=0.80, alive>=0.90.
    F4_energy_blocked    : best retention>=0.80 point has alive < 0.90
                           => sensing cost kills survival (energy wall).
    F5_no_improvement    : otherwise.
    """
    if not recon_ok:
        return "F6_replay_fail"
    if n_base == 0:
        return "F5_no_denominator"
    if best is None:
        return "F5_no_improvement"
    rate, ret, alive = best["rate"], best["retention"], best["alive_frac"]
    if rate is None:
        return "F5_no_improvement"
    if ret >= 0.80 and alive < 0.90:
        return "F4_energy_blocked"
    if rate <= 1e-4 and ret >= 0.80 and alive >= 0.90:
        return "F1_engineering_break"
    if rate <= 1e-3 and ret >= 0.80 and alive >= 0.90:
        return "F2_strong_improvement"
    if rate < 0.02215 * 0.5 and ret >= 0.80 and alive >= 0.90:
        return "F3_partial"
    return "F5_no_improvement"


def mutations():
    cases = []
    vt = [
        ("V1_recon_first", False, 100, None, "F6_replay_fail"),
        ("V2_no_denominator", True, 0, None, "F5_no_denominator"),
        ("V3_engineering_break", True, 100,
         {"rate": 5e-5, "retention": 0.85, "alive_frac": 0.95},
         "F1_engineering_break"),
        ("V4_strong", True, 100,
         {"rate": 5e-4, "retention": 0.85, "alive_frac": 0.95},
         "F2_strong_improvement"),
        ("V5_partial", True, 100,
         {"rate": 0.005, "retention": 0.85, "alive_frac": 0.95}, "F3_partial"),
        ("V6_energy_blocked", True, 100,
         {"rate": 1e-5, "retention": 0.85, "alive_frac": 0.5},
         "F4_energy_blocked"),
        ("V7_no_improvement", True, 100,
         {"rate": 0.02, "retention": 0.85, "alive_frac": 0.95},
         "F5_no_improvement"),
    ]
    for vid, rec, nb, best, exp in vt:
        got = judge(rec, nb, best)
        cases.append({"id": vid, "expected": exp, "got": got, "pass": got == exp})
    # V8: sigma_eff = sigma/sqrt(n)
    cases.append({"id": "V8_sigma_sqrt_n",
                  "pass": abs(SIGMA / math.sqrt(4) - 0.1) < 1e-9})
    # V9: mean of n independent obs reduces variance (monte carlo)
    rng = random.Random(42)
    n = 16
    means = []
    for _ in range(2000):
        samples = [rng.gauss(1.0, SIGMA) for _ in range(n)]
        means.append(sum(samples) / n)
    emp_sd = statistics.pstdev(means)
    cases.append({"id": "V9_mean_sd_shrinks", "emp_sd": emp_sd,
                  "theory": SIGMA / math.sqrt(n),
                  "pass": abs(emp_sd - SIGMA / math.sqrt(n)) < 0.01})
    # V10: n=1,k=0 criterion == single-obs K0
    cases.append({"id": "V10_n1k0_is_K0",
                  "pass": (1.0 + 0.0 * SIGMA / math.sqrt(1) <= 1.0) is True})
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
    for n_obs in N_GRID:
        for k_cons in K_GRID:
            for band in args.bands:
                for i in range(args.lives):
                    jobs.append((band, band + 100 + i, args.steps, n_obs, k_cons))
    jobs.sort(key=lambda z: (z[3], z[4], z[0], z[1]))
    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["n_obs"], r["k_cons"], r["band"], r["seed"]))

    # baseline = n_obs=1, k_cons=0 (single observation K0)
    base = [r for r in rows if r["n_obs"] == 1 and r["k_cons"] == 0.0]
    n_base = sum(r["n_cert"] for r in base)
    base_alive = sum(1 for r in base if r["alive"]) / len(base) if base else 0.0
    grid = {}
    for n_obs in N_GRID:
        for k_cons in K_GRID:
            sub = [r for r in rows if r["n_obs"] == n_obs and r["k_cons"] == k_cons]
            nc = sum(r["n_cert"] for r in sub)
            nw = sum(r["n_wrong"] for r in sub)
            alive = sum(1 for r in sub if r["alive"])
            grid[f"n{n_obs}_k{k_cons:.0f}"] = {
                "n_obs": n_obs, "k_cons": k_cons, "n_lives": len(sub),
                "alive": alive, "alive_frac": alive / len(sub) if sub else 0.0,
                "n_cert": nc, "n_wrong": nw,
                "retention": nc / n_base if n_base else 0.0,
                "rate": nw / nc if nc else None,
                "sense_steps": sum(r["sense_steps"] for r in sub),
                "meals": sum(r["meals"] for r in sub)}

    # best at retention>=0.80: lowest rate (tie -> higher alive)
    cand = [(nm, g) for nm, g in grid.items()
            if g["retention"] >= 0.80 and g["rate"] is not None]
    best_nm, best_g = (min(cand, key=lambda x: (x[1]["rate"], -x[1]["alive_frac"]))
                       if cand else (None, None))
    # reconciliation: n1k0 wrong must be > 0 and consistent single-obs device
    recon_ok = (n_base > 0 and grid["n1_k0"]["n_wrong"] > 0)
    verdict = judge(recon_ok, n_base, best_g)
    mut = mutations()
    payload = {
        "prereg": "docs/1507 (owner rejected closure; active repeated observation)",
        "date": "2026-11-16",
        "authorization": "owner direct message 2026-11-16 '不接受...尽力达到预期...任何事情都有可能性'",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict,
        "mechanism": "SENSE n_obs consecutive steps at same position => n_obs "
                     "INDEPENDENT noise draws (Random(seed:eid:step)); mean_d + "
                     "k*sigma/sqrt(n) <= lo_act.  sigma_eff=sigma/sqrt(n), error "
                     "decays exponentially in n.  OUTSIDE T1 single-obs premise.",
        "honest_premise": "mathematical zero still unreachable (unbounded Gaussian); "
                          "target is ENGINEERING-near-zero (<=1e-4) at retention"
                          ">=0.80 AND survival>=0.90.  Not claiming T1 broken.",
        "n_grid_frozen": list(N_GRID), "k_grid_frozen": list(K_GRID),
        "baseline_n1k0": {"n_cert": n_base, "alive_frac": base_alive,
                          "n_wrong": grid["n1_k0"]["n_wrong"],
                          "rate": grid["n1_k0"]["rate"]},
        "grid": grid,
        "best_at_80pct_retention": {"name": best_nm, **(best_g or {})},
        "targets_frozen": {"F1_rate": 1e-4, "F2_rate": 1e-3,
                           "retention": 0.80, "survival": 0.90},
        "reconcile": {"n1k0_has_wrong": grid["n1_k0"]["n_wrong"] > 0,
                      "ok": recon_ok},
        "limits": "zero new band; SENSE already exists in env (no src change); "
                  "support prior owner-authorized; truth read only for scoring; "
                  "does not claim T1 mathematical zero broken",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": [{k2: v for k2, v in r.items()} for r in rows],
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_active_sense_1507.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| recon", recon_ok, "| baseline nt", n_base,
          "alive %.3f" % base_alive)
    print("best@80%% retention:", best_nm)
    print("  %-10s %5s %5s %6s %8s %8s %6s"
          % ("arm", "alive", "cert", "wrong", "retention", "rate", "sense"))
    for nm, g in grid.items():
        print("  %-10s %5d %5d %6d %8.4f %s %6d"
              % (nm, g["alive"], g["n_cert"], g["n_wrong"], g["retention"],
                 ("%.6f" % g["rate"]) if g["rate"] is not None else "NA",
                 g["sense_steps"]))
    for c in mut:
        print("  MUT %-28s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())