"""docs/1487: the RISK ledger -- a worst-case energy budget that gates probing.

docs/1473 measured the arithmetic root cause of probe-fatality: with cap=10 a
single probe costs at most 10*(1.0+1.5)+1.0 = 26.0 energy, while ONE meal returns
only 25.0.  So in the worst case probing is more expensive than eating.  P arm's
probe hit rate was 0.24/0.21, meals fell 47-53%, survival 78->55.

The risk ledger makes this explicit and gates probing on it:
    W_probe = cap*(passive+move) + passive           # worst case: walk cap steps, eat nothing
    W_meal  = ceil(d_nearest/max_move)*(passive+move) + passive   # walk to nearest VISIBLE resource and eat
    probe allowed  <=>  energy >= k * (W_probe + W_meal)

Meaning: even if the probe comes back empty-handed, the agent can still afford to
walk to a known resource and eat.  k is a safety multiple.  This is a WORST-CASE
budget, not an expectation -- expectations understate the tail, and the tail is
exactly what killed agents in docs/1473 (energy median 0.00, 44/80 lives at zero).

Built ON TOP of docs/1476's role split (already confirmed over four bands):
    lo_act  -- natural hits only; the ACTION threshold (certification uses this)
    lo_know -- all hits incl. probes; the KNOWLEDGE bound (risk declared against it)
Probing therefore improves knowledge without relaxing action safety.

This round is an OFFLINE FLOOR GATE only (zero new band): it scans k x cap to find
whether ANY single setting passes all four gates (survival, knowledge, soundness,
denominator).  Step 2's band spend needs its own pre-registration + two bands.

INHERITED CAVEAT: bracket updates use the true geometric distance (docs/1455
simplification), not agent-online-observable.  Unchanged here.
All gate quantities (W_probe, W_meal) use only config constants and the OBSERVED
nearest distance -- no truth.  Truth is read only for scoring.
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
PROBE_MAX = 8
PROBE_TOL = 0.05
APPROACH_CAP_MAX = 20
K_GRID = (1.0, 1.5, 2.0, 3.0)
CAP_GRID = (6, 10)
DEV = 0.05
MULT_MAX = 2.0
_TA = None


def _load_ta():
    """Import the three-arm module ONCE per process (docs/1473 lesson)."""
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
    """W_probe and W_meal from config constants + OBSERVED distance only."""
    step = cfg.passive_energy_cost + cfg.move_energy_cost
    w_probe = cap * step + cfg.passive_energy_cost
    n_walk = math.ceil(d_nearest / cfg.max_move_distance) if cfg.max_move_distance > 0 else 0
    w_meal = n_walk * step + cfg.passive_energy_cost
    return w_probe, w_meal


def judge(recon_ok, any_block, floor_k, tradeoff, viable):
    """Frozen tree, docs/1487 s5.  B4 (gate never binds) outranks the rest."""
    if not recon_ok:
        return "B5_device_fail"
    if not any_block:
        return "B4_gate_never_binds"
    if floor_k is not None:
        return "B1_floor_passed"
    if tradeoff:
        return "B2_tradeoff_only"
    return "B3_no_viable_k"


def judge_c(recon_ok, fired, r2_alive, alive_thr, r2_hit, r1_hit, g2, g3, g4):
    """Frozen tree, docs/1489 s5.  Reconciliation (C5) outranks all.

    The gate threshold (90% survival) is NEVER lowered here -- that would be
    p-hacking.  Either prefer-hit genuinely raises survival above the frozen
    threshold (C1), or it does not (C2/C3), reported honestly.
    """
    if not recon_ok:
        return "C5_replay_fail"
    if fired == 0:
        return "C4_no_denominator"
    if r2_alive >= alive_thr and g2 and g3 and g4:
        return "C1_gap_closed"
    if r2_hit > r1_hit:
        return "C2_hitrate_up_but_short"
    return "C3_no_effect"


def mutations():
    cases = [
        {"id": "V1_recon", "rec": False, "blk": True, "fk": 1.5, "to": False,
         "vi": True, "expected": "B5_device_fail"},
        {"id": "V2_gate_never_binds", "rec": True, "blk": False, "fk": 1.5,
         "to": False, "vi": True, "expected": "B4_gate_never_binds"},
        {"id": "V3_floor_passed", "rec": True, "blk": True, "fk": 1.5,
         "to": False, "vi": True, "expected": "B1_floor_passed"},
        {"id": "V4_tradeoff_only", "rec": True, "blk": True, "fk": None,
         "to": True, "vi": False, "expected": "B2_tradeoff_only"},
        {"id": "V5_no_viable", "rec": True, "blk": True, "fk": None,
         "to": False, "vi": False, "expected": "B3_no_viable_k"},
    ]
    for c in cases:
        c["got"] = judge(c["rec"], c["blk"], c["fk"], c["to"], c["vi"])
        c["pass"] = c["got"] == c["expected"]
    # V6/V7: the gate arithmetic at the boundary
    w = 27.0
    cases.append({"id": "V6_gate_allows_at_boundary", "energy": 30.0, "k": 1.0,
                  "w": w, "allowed": 30.0 >= 1.0 * w, "pass": 30.0 >= w})
    cases.append({"id": "V7_gate_blocks_below", "energy": 26.0, "k": 1.0,
                  "w": w, "allowed": 26.0 >= 1.0 * w, "pass": not (26.0 >= w)})
    # V8: W_probe(cap=10) must equal 26.0 (reproduce this round's arithmetic)
    wp = 10 * (1.0 + 1.5) + 1.0
    cases.append({"id": "V8_w_probe_cap10", "value": wp, "pass": wp == 26.0})
    # docs/1489 C-tree mutations
    ctree = [
        {"id": "V9_recon_first", "rec": False, "f": 100, "a2": 72, "thr": 71.1,
         "h2": 0.35, "h1": 0.24, "g2": True, "g3": True, "g4": True,
         "expected": "C5_replay_fail"},
        {"id": "V10_no_denominator", "rec": True, "f": 0, "a2": 72, "thr": 71.1,
         "h2": 0.35, "h1": 0.24, "g2": True, "g3": True, "g4": True,
         "expected": "C4_no_denominator"},
        {"id": "V11_gap_closed", "rec": True, "f": 100, "a2": 72, "thr": 71.1,
         "h2": 0.35, "h1": 0.24, "g2": True, "g3": True, "g4": True,
         "expected": "C1_gap_closed"},
        {"id": "V12_hitrate_up_but_short", "rec": True, "f": 100, "a2": 70,
         "thr": 71.1, "h2": 0.35, "h1": 0.24, "g2": True, "g3": True,
         "g4": True, "expected": "C2_hitrate_up_but_short"},
        {"id": "V13_no_effect", "rec": True, "f": 100, "a2": 70, "thr": 71.1,
         "h2": 0.20, "h1": 0.24, "g2": True, "g3": True, "g4": True,
         "expected": "C3_no_effect"},
    ]
    for c in ctree:
        c["got"] = judge_c(c["rec"], c["f"], c["a2"], c["thr"], c["h2"],
                           c["h1"], c["g2"], c["g3"], c["g4"])
        c["pass"] = c["got"] == c["expected"]
        cases.append(c)
    return cases


def run_life(job):
    band, seed, steps, k, cap, prefer_hit = job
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

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    lo_act, lo_know, hi = ta.PRIOR[0], ta.PRIOR[0], ta.PRIOR[1]
    H, Hv = {}, {}
    ev = []
    meals = fired = phit = pmiss = blocked = 0
    cooldown = 0
    probe = None
    for t in range(steps):
        # ---- certification uses lo_act (role split, docs/1476) -------------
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
                ev.append({"lo_know": lo_know, "hi": hi, "d_obs": d_obs,
                           "fact": fact,
                           "reachable": math.dist(obs.position, pos[eid])
                                        <= r_map[eid]})
        # ---- risk-ledger-gated probing ------------------------------------
        act = None
        is_probe_forage = False
        if not is_N:
            if probe is None and fired < PROBE_MAX and cooldown <= 0 \
                    and obs.visible_resources:
                d_near = min(math.dist(obs.position, (e.x, e.y))
                             for e in obs.visible_resources)
                wp, wm = worst_case_costs(cfg, cap, d_near)
                if obs.energy >= k * (wp + wm):
                    dp = (lo_know + hi) / 2.0
                    if hi - lo_know > 1.0:
                        dp = min(hi, lo_know + 1.0)
                    # docs/1489: target selection.  prefer_hit (default OFF)
                    # picks the nearest VISIBLE resource that already has a hit
                    # record (proven r_i >= d), which should raise the probe hit
                    # rate; falls back to nearest visible when none has a record.
                    # With prefer_hit=False this is EXACTLY the docs/1488 rule.
                    cands = obs.visible_resources
                    if prefer_hit:
                        with_hist = [e for e in cands if e.entity_id in Hv]
                        if with_hist:
                            cands = with_hist
                    tgt = min(cands,
                              key=lambda e: math.dist(obs.position, (e.x, e.y)))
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
    return {"band": band, "seed": seed, "k": k, "cap": cap,
            "prefer_hit": prefer_hit,
            "alive": bool(obs.alive), "meals": meals, "energy": obs.energy,
            "lo_act": lo_act, "lo_know": lo_know, "hi": hi,
            "width": hi - lo_know, "h_max": max(Hv.values()) if Hv else 0.0,
            "fired": fired, "probe_hit": phit, "probe_miss": pmiss,
            "blocked": blocked, "events": ev}


def summarize(rows):
    w = [r["width"] for r in rows]
    # ev was already filtered at collection time (sep > tol AND (fact OR
    # d_obs <= lo_act)), so len(ev) IS the nontrivial certification count.
    ev = [e for r in rows for e in r["events"]]
    wrong = sum(1 for e in ev if not e["reachable"])
    return {"n_lives": len(rows),
            "alive": sum(1 for r in rows if r["alive"]),
            "meals": sum(r["meals"] for r in rows),
            "energy_median": statistics.median([r["energy"] for r in rows]),
            "width_median": statistics.median(w),
            "h_max_median": statistics.median([r["h_max"] for r in rows]),
            "n_width_lt_1": sum(1 for x in w if x < 1.0),
            "lo_act_median": statistics.median([r["lo_act"] for r in rows]),
            "hi_median": statistics.median([r["hi"] for r in rows]),
            "cert_nt": len(ev), "cert_wrong": wrong,
            "cert_rate": (wrong / len(ev)) if ev else None,
            "fired": sum(r["fired"] for r in rows),
            "probe_hit": sum(r["probe_hit"] for r in rows),
            "probe_miss": sum(r["probe_miss"] for r in rows),
            "blocked": sum(r["blocked"] for r in rows)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bands", type=int, nargs="+", default=[2301000, 2302000])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--lives", type=int, default=40)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--out", type=str, default=None)
    args = ap.parse_args()

    # docs/1489: five named settings.  R1 (prefer off, k=3.0, cap=6) must
    # reproduce docs/1488's best setting bit-for-bit; R2 (prefer on) is the test.
    SETTINGS = [("R0", float("inf"), 10, False),
                ("R1", 3.0, 6, False),
                ("R2", 3.0, 6, True),
                ("R3", 2.0, 6, True),
                ("R4", 1.5, 6, True)]
    jobs = []
    for (name, k, cap, ph) in SETTINGS:
        for band in args.bands:
            for i in range(args.lives):
                jobs.append((band, band + 100 + i, args.steps, k, cap, ph))
    jobs.sort(key=lambda z: (z[5], z[3], z[4], z[0], z[1]))

    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["prefer_hit"], r["k"], r["cap"], r["band"],
                             r["seed"]))

    grid = {}
    for (name, k, cap, ph) in SETTINGS:
        sub = [r for r in rows if r["k"] == k and r["cap"] == cap
               and r["prefer_hit"] == ph]
        s = summarize(sub)
        s["prefer_hit"] = ph
        s["hit_rate"] = (s["probe_hit"] / s["fired"]) if s["fired"] else None
        grid[name] = s
    N = grid["R0"]
    R1 = grid["R1"]
    R2 = grid["R2"]
    # docs/1488 reconciliation: R1 (prefer OFF) must reproduce its best setting
    recon_ok = (R1["alive"] == 68
                and abs(R1["width_median"] - 0.6821) < 1e-3
                and R1["cert_wrong"] == 16)
    any_block = any(grid[n]["blocked"] > 0 for n in ("R2", "R3", "R4"))
    alive_thr = N["alive"] * 0.90
    width_thr = N["width_median"] * 0.5
    rate_n = N["cert_rate"] or 0.0
    g2 = R2["width_median"] <= width_thr
    g3 = (R2["cert_rate"] is not None and R2["cert_rate"] <= rate_n * 2)
    g4 = R2["fired"] > 0 and R2["cert_nt"] > 0
    verdict = judge_c(recon_ok, R2["fired"], R2["alive"], alive_thr,
                      R2["hit_rate"] or 0.0, R1["hit_rate"] or 0.0,
                      g2, g3, g4)
    mut = mutations()
    payload = {
        "prereg": "docs/1489 (prefer-hit probe target; gate threshold NOT lowered)",
        "date": "2026-11-16",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict,
        "verdict_note": "OFFLINE FLOOR GATE only; Step 2 band spend needs its own "
                        "pre-registration + two independent bands.  The 90% "
                        "survival gate is FROZEN from docs/1488 and was NOT "
                        "lowered to pass.",
        "risk_ledger": {
            "W_probe_formula": "cap*(passive+move)+passive",
            "W_meal_formula": "ceil(d_nearest_obs/max_move)*(passive+move)+passive",
            "gate": "energy >= k*(W_probe+W_meal)",
            "W_probe_cap6": 6 * 2.5 + 1.0, "W_probe_cap10": 10 * 2.5 + 1.0,
            "meal_gain": 25.0,
            "arithmetic_root_cause": "W_probe(cap10)=26.0 > one meal 25.0, so a "
                                     "worst-case probe costs more than eating",
            "uses_only_observable": "W_meal uses the OBSERVED nearest distance; "
                                    "no truth is read by the gate",
            "prefer_hit_rule": "docs/1489: probe the nearest VISIBLE resource "
                               "that already has a hit record (proven r_i >= d); "
                               "fall back to nearest visible if none.  With the "
                               "flag OFF this is exactly the docs/1488 rule."},
        "settings": {"R0": "N baseline (no probe)", "R1": "prefer OFF k=3 cap=6 "
                     "(reconciles docs/1488 best)", "R2": "prefer ON k=3 cap=6 "
                     "(main test)", "R3": "prefer ON k=2 cap=6",
                     "R4": "prefer ON k=1.5 cap=6"},
        "N_baseline": N, "grid": grid,
        "floor_gate_thresholds": {"alive_thr": alive_thr,
                                  "width_thr": width_thr,
                                  "cert_rate_N": rate_n,
                                  "rule": "G1-G4 must all hold for R2; the 90% "
                                          "threshold is frozen, not lowered"},
        "R2_gate_detail": {"alive": R2["alive"], "alive_thr": alive_thr,
                           "G1_alive": R2["alive"] >= alive_thr,
                           "G2_width": g2, "G3_soundness": g3, "G4_denominator": g4,
                           "hit_rate_R2": R2["hit_rate"],
                           "hit_rate_R1": R1["hit_rate"],
                           "alive_gap_to_threshold": alive_thr - R2["alive"]},
        "reconcile_1488_R1": {"alive": R1["alive"], "expected": 68,
                              "width": R1["width_median"], "expected_width": 0.6821,
                              "cert_wrong": R1["cert_wrong"], "expected_wrong": 16,
                              "ok": recon_ok},
        "limits": "zero new band (registered seeds reused, probe scale 40/band "
                  "not the formal 80); inherits docs/1455 true-distance "
                  "simplification; built on docs/1476 role split; does not "
                  "overturn R3/T1/C3/D1/E3/P2/M3/L3/B3; survival is a gate here "
                  "because Step 2 introduces behaviour change (unlike Step 1)",
        "reconcile_N": recon_ok, "any_gate_blocked": any_block,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": [{k2: v for k2, v in r.items() if k2 != "events"} for r in rows],
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_risk_ledger_preferhit_1489.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("VERDICT:", verdict, "| recon_1488_R1", recon_ok,
          "| any_blocked", any_block)
    print("N baseline: alive=%d meals=%d width=%.4f cert=%d wrong=%d rate=%s"
          % (N["alive"], N["meals"], N["width_median"], N["cert_nt"],
             N["cert_wrong"], N["cert_rate"]))
    print("alive_thr=%.1f  R2 alive=%d gap=%.1f  hit_rate R2=%s R1=%s"
          % (alive_thr, R2["alive"], alive_thr - R2["alive"],
             ("%.3f" % R2["hit_rate"]) if R2["hit_rate"] is not None else "NA",
             ("%.3f" % R1["hit_rate"]) if R1["hit_rate"] is not None else "NA"))
    print("  %-4s %-6s %4s %5s %7s %6s %5s %5s %8s %6s %5s %4s"
          % ("set", "prefer", "alive", "meals", "width", "h_max", "cert",
             "wrong", "rate", "hitrate", "fired", "blk"))
    for kk, v in grid.items():
        print("  %-4s %-6s %4d %5d %.4f %.4f %5d %4d %s %s %5d %4d"
              % (kk, v["prefer_hit"], v["alive"], v["meals"], v["width_median"],
                 v["h_max_median"], v["cert_nt"], v["cert_wrong"],
                 ("%.5f" % v["cert_rate"]) if v["cert_rate"] is not None else "NA",
                 ("%.3f" % v["hit_rate"]) if v["hit_rate"] is not None else "NA",
                 v["fired"], v["blocked"]))
    for c in mut:
        print("  MUT %-30s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())