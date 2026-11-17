"""docs/1505: owner chose option 2 and authorized "穷举硬破解，否则找更好的替代"
(direct message 2026-11-16).  Exhaustive certification-criterion sweep on the
OPTION-A support-prior device, plus the multi-observation averaging alternative.

HONEST PREMISE (T1 is a theorem): under unbounded Gaussian noise, ZERO
mis-certification at non-zero retention is mathematically unreachable for any
single-observation criterion.  So "hard-break" is honestly defined as: find the
PARETO-OPTIMAL criterion (lowest mis-cert rate at a given retention), and test
whether MULTI-OBSERVATION AVERAGING (sigma_eff = sigma/sqrt(n)) can push the error
probability down exponentially -- a genuinely better mechanism, not score-farming.

Reuses the mature framework of docs/1460 (d7_noise_bound_v2.py):
  * certification never feeds back into actions/bracket => trajectory IDENTICAL
    across all criteria => replay each life ONCE, score all criteria on it
    (apples-to-apples, efficient).
  * Kmean_fixed normalises each historical sighting to the CURRENT query point
    via triangle inequality (d_obs_i + dist(p*, a_i)) then averages -- the
    geometrically VALID multi-observation estimator (docs/1460 fix #2).

CRITERION GRID (frozen pre-execution):
  K0_point      : d_obs <= lo                         (baseline, == S3 belief)
  Krel_f        : d_obs*(1+f) <= lo,  f in {0.10,0.25,0.50,0.75,1.00}
  Kk_upper      : d_obs + k*sigma <= lo,  k in {0.5,1,1.5,2,2.5,3,4,5}
  Kmean_n       : mean(norm_hist) + 3*sigma/sqrt(n) <= lo  (multi-obs, n>=1)
  Kmean_n_k     : mean(norm_hist) + k*sigma/sqrt(n) <= lo, k in {2,3,4}
  Kmin          : min(norm_hist) + 3*sigma <= lo

Device: option-A support prior [0.6,1.6] + info-value probing (== docs/1501 S3).
Reconciliation: K0_point must reproduce S3 (cert 1941, wrong 43, rate 0.02215).

Endpoints per criterion: retention (nt_claimed / nt_baseline), mis-cert rate,
wrong count.  Pareto front computed.  NEVER lower a frozen gate to pass.
Zero new band; no src/world/criterion-default change.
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
PROBE_MAX = 8
PROBE_TOL = 0.05
SIGMA = 0.2
SUPPORT_PRIOR = (0.6, 1.6)
REL_GRID = (0.10, 0.25, 0.50, 0.75, 1.00)
K_GRID = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0)
KMEAN_GRID = (2.0, 3.0, 4.0)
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


def criterion_names():
    names = ["K0_point"]
    names += [f"Krel_{f:.2f}" for f in REL_GRID]
    names += [f"K{k:.1f}_upper" for k in K_GRID]
    names += [f"Kmean_k{k:.1f}" for k in KMEAN_GRID]
    names += ["Kmin"]
    return names


def belief_all(p_star, d_obs, hist, lo):
    """Evaluate every frozen criterion.  No truth read here (docs/1460)."""
    out = {}
    out["K0_point"] = d_obs <= lo
    for f in REL_GRID:
        out[f"Krel_{f:.2f}"] = d_obs * (1.0 + f) <= lo
    for k in K_GRID:
        out[f"K{k:.1f}_upper"] = d_obs + k * SIGMA <= lo
    norm = [d + math.dist(p_star, a) for a, d in hist]
    if norm:
        n = len(norm)
        mean = sum(norm) / n
        for k in KMEAN_GRID:
            out[f"Kmean_k{k:.1f}"] = mean + k * SIGMA / math.sqrt(n) <= lo
        out["Kmin"] = min(norm) + 3.0 * SIGMA <= lo
    else:
        for k in KMEAN_GRID:
            out[f"Kmean_k{k:.1f}"] = d_obs + k * SIGMA <= lo
        out["Kmin"] = d_obs + 3.0 * SIGMA <= lo
    return out


def run_life(job):
    band, seed, steps = job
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
    k, cap = 3.0, 6

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    lo_act, lo_know, hi = lo0, lo0, hi0
    br = {}
    H, Hv = {}, {}
    # per-criterion counters; baseline = K0_point nontrivial certifications
    names = criterion_names()
    claim = {nm: 0 for nm in names}
    wrong = {nm: 0 for nm in names}
    nt_baseline = 0
    meals = fired = phit = pmiss = blocked = 0
    cooldown = 0
    probe = None
    for t in range(steps):
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            d_obs = math.dist(obs.position, (tgt.x, tgt.y))
            hl = H.get(eid, [])
            h = Hv.get(eid)
            fact, sep = ta.certify_in(obs.position, (tgt.x, tgt.y), lo_act,
                                      hl, h, use_belief=False)
            # nontrivial test identical to docs/1501: sep>tol AND (fact OR belief)
            # baseline belief = K0_point (d_obs<=lo_act)
            if sep > SEP_TOL and (fact or d_obs <= lo_act):
                nt_baseline += 1
                d_true = math.dist(obs.position, pos[eid])
                reachable = d_true <= r_map[eid]
                # score every criterion on this same certification opportunity
                # fact disjunct is shared; belief disjunct varies by criterion
                beliefs = belief_all(obs.position, d_obs, hl, lo_act)
                for nm in names:
                    triggered = fact or beliefs[nm]
                    if sep > SEP_TOL and triggered:
                        claim[nm] += 1
                        if not reachable:
                            wrong[nm] += 1
        act = None
        is_probe_forage = False
        if probe is None and fired < PROBE_MAX and cooldown <= 0 \
                and obs.visible_resources:
            d_near = min(math.dist(obs.position, (e.x, e.y))
                         for e in obs.visible_resources)
            wp, wm = worst_case_costs(cfg, cap, d_near)
            if obs.energy >= k * (wp + wm):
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
    return {"band": band, "seed": seed, "alive": bool(obs.alive),
            "nt_baseline": nt_baseline, "claim": claim, "wrong": wrong,
            "budget_ok": (phit + pmiss) <= fired}


def pareto_front(points):
    """points: list of (name, retention, rate).  Pareto: maximize retention,
    minimize rate.  A point is dominated if another has >= retention AND <= rate
    with at least one strict."""
    front = []
    for nm, ret, rate in points:
        dominated = False
        for nm2, ret2, rate2 in points:
            if nm2 == nm:
                continue
            if ret2 >= ret and rate2 <= rate and (ret2 > ret or rate2 < rate):
                dominated = True
                break
        if not dominated:
            front.append(nm)
    return front


def judge(recon_ok, n_base, best_rate_at_80, k0_rate, any_zero_nonzero_ret):
    """Frozen tree, docs/1505 s4.  E6 reconciliation outranks all.

    E1_hard_break   : some criterion has rate==0 AND retention>0  => would
                      contradict T1; if seen, MUST investigate (likely a bug or
                      a degenerate near-zero-retention criterion).  Reported
                      honestly, never claimed as success without scrutiny.
    E2_better_found : best rate at retention>=0.80 is < K0 rate by >=20% relative
                      => a genuinely better criterion exists (the "alternative").
    E3_pareto_only  : improvements exist but <20% relative at 80% retention
                      => trade-off curve mapped, no dominant breakthrough.
    E4_no_improvement: no criterion beats K0 at >=80% retention.
    """
    if not recon_ok:
        return "E6_replay_fail"
    if n_base == 0:
        return "E5_no_denominator"
    if any_zero_nonzero_ret:
        return "E1_hard_break_INVESTIGATE"
    if best_rate_at_80 is not None and best_rate_at_80 < k0_rate * 0.80:
        return "E2_better_found"
    if best_rate_at_80 is not None and best_rate_at_80 < k0_rate:
        return "E3_pareto_only"
    return "E4_no_improvement"


def mutations():
    cases = []
    vt = [
        ("V1_recon_first", False, 100, 0.01, 0.02, False, "E6_replay_fail"),
        ("V2_no_denominator", True, 0, None, 0.02, False, "E5_no_denominator"),
        ("V3_hard_break_investigate", True, 100, 0.0, 0.02, True,
         "E1_hard_break_INVESTIGATE"),
        ("V4_better_found", True, 100, 0.01, 0.02, False, "E2_better_found"),
        ("V5_pareto_only", True, 100, 0.018, 0.02, False, "E3_pareto_only"),
        ("V6_no_improvement", True, 100, 0.025, 0.02, False, "E4_no_improvement"),
    ]
    for vid, rec, nb, br80, k0r, az, exp in vt:
        got = judge(rec, nb, br80, k0r, az)
        cases.append({"id": vid, "expected": exp, "got": got, "pass": got == exp})
    # V7: K0 reproduces baseline belief
    b = belief_all((0, 0), 0.5, [], 1.0)
    cases.append({"id": "V7_K0_belief", "pass": b["K0_point"] is True})
    # V8: Krel stricter than K0
    b2 = belief_all((0, 0), 0.9, [], 1.0)
    cases.append({"id": "V8_Krel_stricter",
                  "pass": b2["K0_point"] is True and b2["Krel_0.25"] is False})
    # V9: multi-obs mean uses triangle normalisation (valid)
    hist = [((1.0, 0.0), 0.5)]   # sighting at (1,0) with d_obs 0.5
    b3 = belief_all((0, 0), 0.5, hist, 2.0)
    # norm = 0.5 + dist((0,0),(1,0)) = 1.5; mean=1.5; +3*0.2/sqrt(1)=0.6 => 2.1>2 False
    cases.append({"id": "V9_Kmean_triangle_norm",
                  "pass": b3["Kmean_k3.0"] is False})
    # V10: pareto front excludes dominated point
    pts = [("A", 0.9, 0.01), ("B", 0.8, 0.02), ("C", 0.9, 0.005)]
    front = pareto_front(pts)
    cases.append({"id": "V10_pareto_dominated", "front": front,
                  "pass": "A" not in front and "C" in front})
    # V11: criterion grid frozen size
    cases.append({"id": "V11_grid_size",
                  "n": len(criterion_names()),
                  "pass": len(criterion_names()) == 1 + 5 + 8 + 3 + 1})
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

    jobs = [(band, band + 100 + i, args.steps)
            for band in args.bands for i in range(args.lives)]
    jobs.sort(key=lambda z: (z[0], z[1]))
    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["band"], r["seed"]))

    names = criterion_names()
    n_base = sum(r["nt_baseline"] for r in rows)
    claim = {nm: sum(r["claim"][nm] for r in rows) for nm in names}
    wrong = {nm: sum(r["wrong"][nm] for r in rows) for nm in names}
    table = {}
    for nm in names:
        ret = claim[nm] / n_base if n_base else 0.0
        rate = wrong[nm] / claim[nm] if claim[nm] else None
        table[nm] = {"claim": claim[nm], "wrong": wrong[nm],
                     "retention": ret, "rate": rate}

    k0_rate = table["K0_point"]["rate"] or 0.0
    recon_ok = (claim["K0_point"] == 1941 and wrong["K0_point"] == 43)
    # best rate among criteria with retention >= 0.80
    cand = [(nm, table[nm]["rate"]) for nm in names
            if table[nm]["retention"] >= 0.80 and table[nm]["rate"] is not None]
    best80 = min(cand, key=lambda x: x[1]) if cand else (None, None)
    any_zero = any(table[nm]["rate"] == 0.0 and table[nm]["retention"] > 0.0
                   for nm in names)
    verdict = judge(recon_ok, n_base, best80[1], k0_rate, any_zero)
    points = [(nm, table[nm]["retention"], table[nm]["rate"])
              for nm in names if table[nm]["rate"] is not None]
    front = pareto_front(points)
    mut = mutations()
    payload = {
        "prereg": "docs/1505 (owner option 2 '穷举硬破解否则找更好替代')",
        "date": "2026-11-16",
        "authorization": "owner direct message 2026-11-16 option 2 + exhaustive "
                         "sweep / better-alternative mandate",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict,
        "honest_premise": "T1 theorem: zero mis-cert at non-zero retention is "
                          "unreachable for single-observation criteria under "
                          "unbounded noise; hard-break = Pareto-optimal + test "
                          "multi-observation averaging (sigma/sqrt(n))",
        "device": "option-A support prior [0.6,1.6] + info-value probing "
                  "(== docs/1501 S3); trajectory identical across criteria "
                  "(certification never feeds back), replay once score all",
        "criterion_grid_frozen": names,
        "n_baseline_nontrivial": n_base,
        "table": table,
        "best_at_80pct_retention": {"name": best80[0], "rate": best80[1]},
        "K0_rate": k0_rate,
        "pareto_front": front,
        "reconcile_1501_S3": {"K0_claim": claim["K0_point"], "expected": 1941,
                              "K0_wrong": wrong["K0_point"], "expected_wrong": 43,
                              "ok": recon_ok},
        "limits": "zero new band; no src/world/criterion-default change; support "
                  "prior owner-authorized; frozen gates not lowered; does not "
                  "overturn R3/T1/A1",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_cert_sweep_1505.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| recon_1501_S3", recon_ok,
          "| baseline nt", n_base)
    print("best@80%% retention: %s rate=%s | K0 rate=%.5f"
          % (best80[0], ("%.5f" % best80[1]) if best80[1] is not None else "NA",
             k0_rate))
    print("  %-16s %6s %5s %8s %8s" % ("criterion", "claim", "wrong",
                                        "retention", "rate"))
    for nm in names:
        t = table[nm]
        print("  %-16s %6d %5d %8.4f %s"
              % (nm, t["claim"], t["wrong"], t["retention"],
                 ("%.5f" % t["rate"]) if t["rate"] is not None else "NA"))
    print("PARETO FRONT:", front)
    for c in mut:
        print("  MUT %-30s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())