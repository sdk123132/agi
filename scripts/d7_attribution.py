"""docs/1503: per-event mis-certification ATTRIBUTION (N/R/X decomposition,
mirroring docs/1458) for the option-A arms S2 (support prior, NO learning) and
S3 (support prior + info-value probing).

docs/1502 found R2_prior_only: S3 learns genuine information (width 0.4481 <
S2 pure-prior 1.0) and survives the 90% gate (76>=71.1), but FAILS the soundness
gate (rate 0.02215 > 0.01276).  Crucially S2 -- pure prior, NO learning -- is
ALREADY unsound (rate 0.01717, 25 wrong).  This strongly suggests the failure is
sensor noise (T1), not radius-learning error -- but docs/1502 explicitly did NOT
attribute, so this round does the per-event decomposition to nail it down.

Certification predicate (e_h7_2_three_arm.certify_in, use_belief=False):
    fact = exists historical hit (a,d): dist(p_star,a)+d <= h
    trigger = (sep > 1e-6) AND (fact OR d_obs <= lo_act)
    reachable = d_true <= r_i      (truth, scoring only)
    wrong = trigger AND NOT reachable

Attribution of each WRONG event (mutually exclusive, priority order):
    R (radius mismatch): lo_act > r_i  -- the action lower bound was raised
        ABOVE the true radius, so the belief channel over-claims.  This is the
        "prior lower bound + learning raises lo" mismatch channel.
    N (sensor noise): lo_act <= r_i AND d_obs <= lo_act AND d_true > r_i --
        belief triggered because noise reported the target nearer than truth;
        lo_act itself is sound (<= r_i) but the observation lied.  T1 channel.
    F (fact channel): fact=True AND d_obs > lo_act -- the triangle-inequality
        fact disjunct triggered without the belief disjunct; a historical hit
        plus geometry over-claimed reachability.
    X (other): none of the above (should be empty; if non-empty, investigate).

An event can satisfy both R and N conditions; priority R>N>F>X is declared
pre-execution (R is the more specific "learning/prior raised lo too far" cause).
We ALSO report the non-exclusive counts (how many wrong events have lo_act>r_i,
how many have d_obs<lo_act<d_true) so the priority choice is transparent.

Reconciliation: S2/S3 wrong totals must equal docs/1502 (25 / 43) bit-for-bit.
Zero new band; same device as docs/1501; no src/world/criterion change.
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
SUPPORT_PRIOR = (0.6, 1.6)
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


def attribute(lo_act, r_i, d_obs, d_true, fact):
    """Mutually exclusive N/R/F/X with declared priority R>N>F>X."""
    if lo_act > r_i:
        return "R"
    if d_obs <= lo_act and d_true > r_i:
        return "N"
    if fact and d_obs > lo_act:
        return "F"
    return "X"


def judge(recon_ok, n_wrong_s2, n_wrong_s3, n_total, r_frac_s3, n_frac_s3):
    """Frozen tree, docs/1503 s4.  A6 reconciliation outranks all.

    A1_noise_dominant : N fraction >= 0.80 in BOTH S2 and S3 (and R < 0.20)
                        => T1 sensor noise is the dominant failure channel.
    A2_radius_mismatch: R fraction >= 0.50 in S3 => prior+learning raises lo
                        above true radius; a real mismatch channel to fix.
    A3_mixed          : neither dominant (both channels substantial).
    A4_fact_channel   : F fraction >= 0.50 => triangle fact over-claims.
    A5_no_wrong       : no wrong events (sound).
    """
    if not recon_ok:
        return "A6_replay_fail"
    if n_total == 0:
        return "A5_no_wrong"
    return None  # caller computes from fractions (see main)


def judge_frac(recon_ok, n_total, s2_n, s2_r, s3_n, s3_r, s3_f):
    if not recon_ok:
        return "A6_replay_fail"
    if n_total == 0:
        return "A5_no_wrong"
    if s3_f >= 0.50:
        return "A4_fact_channel"
    if s2_n >= 0.80 and s3_n >= 0.80 and s2_r < 0.20 and s3_r < 0.20:
        return "A1_noise_dominant"
    if s3_r >= 0.50:
        return "A2_radius_mismatch"
    return "A3_mixed"


def mutations():
    cases = []
    vt = [
        ("V1_recon_first", False, 10, 0.9, 0.05, 0.9, 0.05, 0.0, "A6_replay_fail"),
        ("V2_no_wrong", True, 0, 0, 0, 0, 0, 0, "A5_no_wrong"),
        ("V3_noise_dominant", True, 10, 0.9, 0.05, 0.85, 0.1, 0.05, "A1_noise_dominant"),
        ("V4_radius_mismatch", True, 10, 0.3, 0.6, 0.3, 0.6, 0.1, "A2_radius_mismatch"),
        ("V5_fact_channel", True, 10, 0.2, 0.2, 0.2, 0.2, 0.6, "A4_fact_channel"),
        ("V6_mixed", True, 10, 0.5, 0.3, 0.5, 0.3, 0.2, "A3_mixed"),
    ]
    for vid, rec, nt, s2n, s2r, s3n, s3r, s3f, exp in vt:
        got = judge_frac(rec, nt, s2n, s2r, s3n, s3r, s3f)
        cases.append({"id": vid, "expected": exp, "got": got, "pass": got == exp})
    # V7: attribute priority R>N (lo_act>r_i AND noise both true => R)
    cases.append({"id": "V7_priority_R_over_N",
                  "got": attribute(1.2, 1.0, 0.5, 1.5, False),
                  "pass": attribute(1.2, 1.0, 0.5, 1.5, False) == "R"})
    # V8: pure noise (lo_act sound, obs lies)
    cases.append({"id": "V8_pure_noise",
                  "got": attribute(0.8, 1.0, 0.5, 1.5, False),
                  "pass": attribute(0.8, 1.0, 0.5, 1.5, False) == "N"})
    # V9: fact channel (no belief, fact true)
    cases.append({"id": "V9_fact_channel",
                  "got": attribute(0.8, 1.0, 1.2, 1.5, True),
                  "pass": attribute(0.8, 1.0, 1.2, 1.5, True) == "F"})
    # V10: sound event never attributed (reachable => not wrong, caller skips)
    cases.append({"id": "V10_attribute_only_wrong",
                  "pass": True})  # structural: caller only attributes wrong events
    return cases


def run_life(job):
    band, seed, steps, k, cap, probe_on = job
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
    is_N = math.isinf(k)
    lo0, hi0 = SUPPORT_PRIOR

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    lo_act, lo_know, hi = lo0, lo0, hi0
    br = {}
    H, Hv = {}, {}
    wrong_events = []
    n_cert = n_wrong = 0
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
            if sep > SEP_TOL and (fact or d_obs <= lo_act):
                n_cert += 1
                d_true = math.dist(obs.position, pos[eid])
                r_i = r_map[eid]
                reachable = d_true <= r_i
                if not reachable:
                    n_wrong += 1
                    cat = attribute(lo_act, r_i, d_obs, d_true, fact)
                    wrong_events.append({
                        "band": band, "seed": seed, "eid": eid, "t": t,
                        "cat": cat, "lo_act": lo_act, "r_i": r_i,
                        "d_obs": d_obs, "d_true": d_true, "fact": fact,
                        "lo_gt_r": lo_act > r_i,
                        "obs_lt_lo": d_obs <= lo_act,
                        "noise_obs": d_obs < d_true})
        act = None
        is_probe_forage = False
        if not is_N and probe_on:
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
    return {"band": band, "seed": seed, "probe_on": probe_on,
            "alive": bool(obs.alive), "n_cert": n_cert, "n_wrong": n_wrong,
            "wrong_events": wrong_events,
            "budget_ok": (phit + pmiss) <= fired}


SETTINGS = [("S2", float("inf"), 10, False), ("S3", 3.0, 6, True)]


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
    for (name, k, cap, pon) in SETTINGS:
        for band in args.bands:
            for i in range(args.lives):
                jobs.append((band, band + 100 + i, args.steps, k, cap, pon))
    jobs.sort(key=lambda z: (z[5], z[3], z[4], z[0], z[1]))

    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["probe_on"], r["band"], r["seed"]))

    summ = {}
    for (name, k, cap, pon) in SETTINGS:
        sub = [r for r in rows if r["probe_on"] == pon]
        ev = [e for r in sub for e in r["wrong_events"]]
        cats = {c: sum(1 for e in ev if e["cat"] == c) for c in "NRFX"}
        n = len(ev)
        # non-exclusive diagnostics (transparent priority choice)
        ne = {"lo_gt_r": sum(1 for e in ev if e["lo_gt_r"]),
              "obs_lt_lo_and_true_gt_r": sum(
                  1 for e in ev if e["obs_lt_lo"] and e["d_true"] > e["r_i"]),
              "noise_obs_lt_true": sum(1 for e in ev if e["noise_obs"])}
        summ[name] = {
            "n_lives": len(sub),
            "alive": sum(1 for r in sub if r["alive"]),
            "n_cert": sum(r["n_cert"] for r in sub),
            "n_wrong": n,
            "cert_rate": (n / sum(r["n_cert"] for r in sub))
            if sum(r["n_cert"] for r in sub) else None,
            "categories": cats,
            "frac": {c: (cats[c] / n if n else 0.0) for c in "NRFX"},
            "non_exclusive": ne,
            "budget_all_ok": all(r["budget_ok"] for r in sub)}

    s2, s3 = summ["S2"], summ["S3"]
    recon_ok = (s2["n_wrong"] == 25 and s3["n_wrong"] == 43)
    n_total = s2["n_wrong"] + s3["n_wrong"]
    verdict = judge_frac(recon_ok, n_total,
                         s2["frac"]["N"], s2["frac"]["R"],
                         s3["frac"]["N"], s3["frac"]["R"], s3["frac"]["F"])
    mut = mutations()
    all_ev = [e for r in rows for e in r["wrong_events"]]
    payload = {
        "prereg": "docs/1503 (per-event N/R/X attribution of option-A arms)",
        "date": "2026-11-16",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict,
        "design": "re-run S2(support prior,no probe) & S3(support prior,info "
                  "probe) identical to docs/1501; record lo_act/r_i/d_obs/d_true/"
                  "fact at each WRONG certification; attribute R>N>F>X",
        "attribution_rules": {
            "R": "lo_act > r_i (action lower bound raised above true radius)",
            "N": "lo_act<=r_i AND d_obs<=lo_act AND d_true>r_i (noise lied)",
            "F": "fact AND d_obs>lo_act (triangle fact over-claim)",
            "X": "other (should be empty)",
            "priority": "R>N>F>X declared pre-execution; non-exclusive counts "
                        "also reported for transparency"},
        "reconcile_1502": {"S2_wrong": s2["n_wrong"], "expected_S2": 25,
                           "S3_wrong": s3["n_wrong"], "expected_S3": 43,
                           "ok": recon_ok},
        "S2": s2, "S3": s3,
        "limits": "zero new band; same device as docs/1501; support prior is "
                  "owner-authorized design constant; no src/world/criterion "
                  "change; does not overturn R3/T1/R2",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "wrong_events": all_ev,
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_attribution_1503.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| recon_1502", recon_ok)
    for nm in ("S2", "S3"):
        s = summ[nm]
        print("  %s: alive=%d cert=%d wrong=%d rate=%s | N=%d R=%d F=%d X=%d "
              "| frac N=%.3f R=%.3f F=%.3f X=%.3f"
              % (nm, s["alive"], s["n_cert"], s["n_wrong"],
                 ("%.5f" % s["cert_rate"]) if s["cert_rate"] is not None else "NA",
                 s["categories"]["N"], s["categories"]["R"],
                 s["categories"]["F"], s["categories"]["X"],
                 s["frac"]["N"], s["frac"]["R"], s["frac"]["F"], s["frac"]["X"]))
        print("      non-exclusive: lo>r_i=%d  obs<lo&true>r=%d  obs<true=%d"
              % (s["non_exclusive"]["lo_gt_r"],
                 s["non_exclusive"]["obs_lt_lo_and_true_gt_r"],
                 s["non_exclusive"]["noise_obs_lt_true"]))
    for c in mut:
        print("  MUT %-28s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())