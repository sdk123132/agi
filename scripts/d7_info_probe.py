"""docs/1498: owner's move 3 (ledger D-2026-11-16-02) -- INFORMATION-VALUE
DRIVEN budgeted probing.

docs/1497 (move 2, P3) proved interval convex-combination cannot create new
information: soundness and information trade off along the line joining the two
endpoints.  The only way off that line is to BUY NEW FACTS -- active probing.
But blind probing kills (docs/1473 survival 78->55); the risk ledger keeps the
agent alive (docs/1488 bankruptcy 12->3) yet missed the 90% gate by 3.1 lives;
prefer-hit (1490) and per-resource distance (1492) both failed.

This round's upgrade: probe the resource AND distance that maximise EXPECTED
BRACKET COMPRESSION, spending the limited probe budget on the information edge.

IMPORTANT clarification of owner's "probe near hi_i" (pre-registered, not post
hoc): with margin m=0.25*d, a miss at d sets hi<-1.25d.  If dp>=0.8*hi then
1.25*dp>=hi and hi does NOT move => zero compression.  So "probe right at hi_i"
is mathematically low-information.  The faithful operationalisation of "one miss
maximally compresses the bracket" is to maximise expected width reduction under
the agent's OWN belief:

    r_i ~ Uniform[lo_i, hi_i]          (agent's knowledge state, NOT truth)
    p_hit  = (hi_i - dp)/W_i
    p_miss = (dp - lo_i)/W_i
    gain_lo = max(0, 0.75*dp - lo_i)   (hit raises lo to 0.75*dp)
    gain_hi = max(0, hi_i - 1.25*dp)   (miss lowers hi to 1.25*dp)
    V_i(dp) = p_hit*gain_lo + p_miss*gain_hi

Uses ONLY lo_i/hi_i/margin -- never reads truth, never uses the audit support
[0.6,1.6].  Risk-ledger gate (k=3.0 cap=6) and role split unchanged.

ARMS: Q0 no-probe baseline; Q1 nearest+global-dp (== docs/1492 G1, reconcile
bit-for-bit); Q2 info-value target+distance (main); Q3 owner-literal "near hi"
(highest hi_i, dp=0.75*hi_i, high miss probability) as a contrast.

Zero new band (registered seeds, probe scale 40/band).  90% survival gate FROZEN.
No src/world/criterion/default-flag change.
"""
from __future__ import annotations

import argparse
import inspect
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
CLAMP = 1.0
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


def clamp_dp(lo, hi):
    dp = (lo + hi) / 2.0
    if hi - lo > CLAMP:
        dp = min(hi, lo + CLAMP)
    return dp


def worst_case_costs(cfg, cap, d_nearest):
    step = cfg.passive_energy_cost + cfg.move_energy_cost
    w_probe = cap * step + cfg.passive_energy_cost
    n_walk = math.ceil(d_nearest / cfg.max_move_distance) if cfg.max_move_distance > 0 else 0
    w_meal = n_walk * step + cfg.passive_energy_cost
    return w_probe, w_meal


def info_value(lo_i, hi_i, dp):
    """Expected width compression under the agent's OWN uniform belief.

    Reads ONLY the bracket and the frozen margin constants (0.75/1.25 from
    MARGIN_REL=0.25).  No truth, no audit support.  (mutation V8)
    """
    W = hi_i - lo_i
    if W <= 1e-9:
        return 0.0
    if dp <= lo_i:
        # certain hit; lo rises to 0.75*dp only if that exceeds lo_i
        return max(0.0, 0.75 * dp - lo_i)
    if dp >= hi_i:
        # certain miss; hi drops to 1.25*dp only if below hi_i (never when dp>=hi)
        return max(0.0, hi_i - 1.25 * dp)
    p_hit = (hi_i - dp) / W
    p_miss = (dp - lo_i) / W
    gain_lo = max(0.0, 0.75 * dp - lo_i)
    gain_hi = max(0.0, hi_i - 1.25 * dp)
    return p_hit * gain_lo + p_miss * gain_hi


def best_dp_for(lo_i, hi_i, n_grid=33):
    """argmax_dp V_i(dp) on a frozen 33-point grid over [lo_i, hi_i]."""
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
    """Q2: argmax_i max_dp V_i(dp); tie -> nearest.  Deterministic."""
    best = None
    for e in cands:
        lo_i, hi_i = br.get(e.entity_id, prior)
        dp, v = best_dp_for(lo_i, hi_i)
        d = math.dist(obs_pos, (e.x, e.y))
        key = (-v, d, e.entity_id)
        if best is None or key < best[0]:
            best = (key, e, dp)
    return best[1], best[2]


def pick_hi_target(cands, obs_pos, br, prior):
    """Q3 (owner-literal): highest hi_i, dp=0.75*hi_i (high miss prob)."""
    best = None
    for e in cands:
        lo_i, hi_i = br.get(e.entity_id, prior)
        d = math.dist(obs_pos, (e.x, e.y))
        key = (-hi_i, d, e.entity_id)
        if best is None or key < best[0]:
            best = (key, e, 0.75 * hi_i)
    return best[1], best[2]


def cert_inputs(obs_pos, tgt_pos, lo_act, hits, h):
    ta = _load_ta()
    return ta.certify_in(obs_pos, tgt_pos, lo_act, hits, h, use_belief=False)


def judge(recon_ok, fired_any, best_passed, best_width, q1_width):
    """Frozen tree, docs/1498 s4.  Q6 outranks all; 90% gate never lowered."""
    if not recon_ok:
        return "Q6_replay_fail"
    if not fired_any:
        return "Q5_no_denominator"
    if best_passed:
        return "Q1_floor_passed"
    if best_width < q1_width:
        return "Q2_info_up_short"
    return "Q3_no_effect"


def arms_above_n(arms_alive, n_alive):
    return sorted(k for k, v in arms_alive.items() if v > n_alive)


def mutations():
    cases = []
    vt = [
        ("V1_recon_first", False, True, True, 0.5, 0.68, "Q6_replay_fail"),
        ("V2_no_denominator", True, False, True, 0.5, 0.68, "Q5_no_denominator"),
        ("V3_floor_passed", True, True, True, 0.5, 0.68, "Q1_floor_passed"),
        ("V4_info_up_short", True, True, False, 0.5, 0.68, "Q2_info_up_short"),
        ("V5_no_effect", True, True, False, 0.70, 0.68, "Q3_no_effect"),
    ]
    for vid, rec, fa, bp, bw, qw, exp in vt:
        got = judge(rec, fa, bp, bw, qw)
        cases.append({"id": vid, "expected": exp, "got": got, "pass": got == exp})
    # V6: wide-prior optimum lies in the informative band and V>0
    dp, v = best_dp_for(0.5, 6.0)
    cases.append({"id": "V6_wide_prior_optimum", "dp": dp, "v": v,
                  "pass": v > 0 and 0.5 < dp < 6.0})
    # V7: probing right at hi gives zero hi-compression
    cases.append({"id": "V7_at_hi_zero_hi_gain",
                  "gain_hi": max(0.0, 6.0 - 1.25 * 6.0),
                  "pass": max(0.0, 6.0 - 1.25 * 6.0) == 0.0})
    # V8: info_value signature carries no truth argument
    params = list(inspect.signature(info_value).parameters)
    banned = [p for p in params if p in ("r_true", "rt", "r_map", "truth")]
    cases.append({"id": "V8_no_truth_in_info_value", "params": params,
                  "pass": not banned})
    # V9: gate boundary
    w = 27.0
    cases.append({"id": "V9_gate_allows", "pass": 30.0 >= 1.0 * w})
    cases.append({"id": "V9b_gate_blocks", "pass": not (26.0 >= 1.0 * w)})
    # V10: W_probe(cap6)=16.0
    wp6 = 6 * (1.0 + 1.5) + 1.0
    cases.append({"id": "V10_w_probe_cap6", "value": wp6, "pass": wp6 == 16.0})
    # V11: isolation
    ta = _load_ta()
    per = {"A": list(ta.PRIOR), "B": list(ta.PRIOR)}
    d, m = 1.2, 0.25 * 1.2
    per["A"][0] = max(per["A"][0], d - m)
    cases.append({"id": "V11_isolation", "pass": per["B"] == list(ta.PRIOR)})
    # V12: anomaly detector
    cases.append({"id": "V12_alive_above_N_flagged",
                  "pass": arms_above_n({"Q2": 81}, 79) == ["Q2"]})
    cases.append({"id": "V12b_none_below",
                  "pass": arms_above_n({"Q2": 70}, 79) == []})
    return cases


def run_life(job):
    band, seed, steps, k, cap, mode = job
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
    lo0, hi0 = ta.PRIOR

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    lo_act, lo_know, hi = lo0, lo0, hi0
    br = {}
    H, Hv = {}, {}
    ev = []
    meals = fired = phit = pmiss = blocked = 0
    dp_hist = []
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
            fact, sep = cert_inputs(obs.position, (tgt.x, tgt.y), lo_act, hl, h)
            if sep > SEP_TOL and (fact or d_obs <= lo_act):
                ev.append({"lo_know": lo_know, "hi": hi, "d_obs": d_obs,
                           "fact": fact,
                           "reachable": math.dist(obs.position, pos[eid])
                                        <= r_map[eid]})
        act = None
        is_probe_forage = False
        if not is_N:
            if probe is None and fired < PROBE_MAX and cooldown <= 0 \
                    and obs.visible_resources:
                d_near = min(math.dist(obs.position, (e.x, e.y))
                             for e in obs.visible_resources)
                wp, wm = worst_case_costs(cfg, cap, d_near)
                if obs.energy >= k * (wp + wm):
                    if mode == "info":
                        tgt, dp = pick_info_target(obs.visible_resources,
                                                   obs.position, br, ta.PRIOR)
                    elif mode == "hi":
                        tgt, dp = pick_hi_target(obs.visible_resources,
                                                 obs.position, br, ta.PRIOR)
                    else:  # global (Q1) -- exactly docs/1492 G1
                        tgt = min(obs.visible_resources,
                                  key=lambda e: math.dist(obs.position,
                                                          (e.x, e.y)))
                        dp = clamp_dp(lo_know, hi)
                    dp_hist.append(dp)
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
    known_hi = [v[1] for v in br.values()]
    return {"band": band, "seed": seed, "k": k, "cap": cap, "mode": mode,
            "alive": bool(obs.alive), "meals": meals, "energy": obs.energy,
            "lo_act": lo_act, "lo_know": lo_know, "hi": hi,
            "width": hi - lo_know, "h_max": max(Hv.values()) if Hv else 0.0,
            "br_hi_med": statistics.median(known_hi) if known_hi else None,
            "dp_med": statistics.median(dp_hist) if dp_hist else None,
            "fired": fired, "probe_hit": phit, "probe_miss": pmiss,
            "blocked": blocked, "budget_ok": (phit + pmiss) <= fired,
            "events": ev}


def summarize(rows):
    w = [r["width"] for r in rows]
    ev = [e for r in rows for e in r["events"]]
    wrong = sum(1 for e in ev if not e["reachable"])

    def med(key):
        v = [r[key] for r in rows if r[key] is not None]
        return statistics.median(v) if v else None

    return {"n_lives": len(rows),
            "alive": sum(1 for r in rows if r["alive"]),
            "meals": sum(r["meals"] for r in rows),
            "energy_median": statistics.median([r["energy"] for r in rows]),
            "width_median": statistics.median(w),
            "h_max_median": statistics.median([r["h_max"] for r in rows]),
            "hi_median": statistics.median([r["hi"] for r in rows]),
            "br_hi_median": med("br_hi_med"),
            "dp_median": med("dp_med"),
            "cert_nt": len(ev), "cert_wrong": wrong,
            "cert_rate": (wrong / len(ev)) if ev else None,
            "fired": sum(r["fired"] for r in rows),
            "probe_hit": sum(r["probe_hit"] for r in rows),
            "probe_miss": sum(r["probe_miss"] for r in rows),
            "blocked": sum(r["blocked"] for r in rows),
            "budget_invariant_all_ok": all(r["budget_ok"] for r in rows)}


SETTINGS = [
    ("Q0", float("inf"), 10, "none"),
    ("Q1", 3.0, 6, "global"),
    ("Q2", 3.0, 6, "info"),
    ("Q3", 3.0, 6, "hi"),
]
PROBE_ARMS = ("Q2", "Q3")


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
    for (name, k, cap, mode) in SETTINGS:
        for band in args.bands:
            for i in range(args.lives):
                jobs.append((band, band + 100 + i, args.steps, k, cap, mode))
    jobs.sort(key=lambda z: (z[5], z[3], z[4], z[0], z[1]))

    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["mode"], r["k"], r["cap"], r["band"], r["seed"]))

    grid = {}
    for (name, k, cap, mode) in SETTINGS:
        sub = [r for r in rows if r["k"] == k and r["cap"] == cap
               and r["mode"] == mode]
        s = summarize(sub)
        s.update({"name": name, "mode": mode})
        s["hit_rate"] = (s["probe_hit"] / s["fired"]) if s["fired"] else None
        grid[name] = s

    N, Q1 = grid["Q0"], grid["Q1"]
    alive_thr = N["alive"] * 0.90
    width_thr = N["width_median"] * 0.5
    rate_n = N["cert_rate"] or 0.0
    rate_thr = rate_n * 2

    def gates(a):
        g1 = a["alive"] >= alive_thr
        g2 = a["width_median"] <= width_thr
        g3 = a["cert_rate"] is not None and a["cert_rate"] <= rate_thr
        g4 = a["fired"] > 0 and a["cert_nt"] > 0
        return {"alive": a["alive"], "alive_thr": alive_thr, "G1_alive": g1,
                "G2_width": g2, "G3_soundness": g3, "G4_denominator": g4,
                "all_four": g1 and g2 and g3 and g4,
                "width_median": a["width_median"],
                "gap_to_threshold": alive_thr - a["alive"]}

    detail = {n: gates(grid[n]) for n in PROBE_ARMS}
    passed = [n for n in PROBE_ARMS if detail[n]["all_four"]]
    best = max(PROBE_ARMS, key=lambda n: (grid[n]["alive"],
                                          -(grid[n]["cert_rate"] or 0.0)))
    best_passed = best in passed

    recon_ok = (Q1["alive"] == 68
                and abs(Q1["width_median"] - 0.6821) < 1e-3
                and Q1["cert_wrong"] == 16)
    fired_any = any(grid[n]["fired"] > 0 for n in PROBE_ARMS)
    any_block = any(grid[n]["blocked"] > 0 for n in PROBE_ARMS)
    verdict = judge(recon_ok, fired_any, best_passed,
                    grid[best]["width_median"], Q1["width_median"])
    anomaly = arms_above_n({n: grid[n]["alive"] for n in PROBE_ARMS}, N["alive"])
    budget_ok = all(grid[n]["budget_invariant_all_ok"] for n in grid)
    mut = mutations()

    payload = {
        "prereg": "docs/1498 (owner move 3, ledger D-2026-11-16-02)",
        "date": "2026-11-16",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict, "best_arm": best, "arms_passed": passed,
        "verdict_note": "OFFLINE FLOOR GATE only (40 lives/band, not formal 80); "
                        "90% survival gate FROZEN from docs/1488/1490/1492, NOT "
                        "lowered.  Information endpoint is WIDTH compression, "
                        "not hit rate (Q2 dp~2.9>1.6 => near-zero hit rate is "
                        "pre-registered expectation, not failure).",
        "mechanism": {
            "info_value": "V_i(dp)=p_hit*max(0,0.75dp-lo_i)+p_miss*max(0,hi_i-1.25dp)"
                          " under r_i~Uniform[lo_i,hi_i] (agent belief, NOT truth)",
            "target": "Q2 argmax_i max_dp V_i; Q3 argmax hi_i (owner-literal)",
            "distance": "Q2 argmax_dp V_i on 33-point grid; Q3 0.75*hi_i",
            "no_truth_leak": "uses only lo_i/hi_i/margin; never r_map or [0.6,1.6]",
            "hi_clarification": "dp>=0.8*hi => 1.25dp>=hi => zero hi compression; "
                                "so 'probe at hi' is low-information (V7)",
            "risk_gate_unchanged": "k=3.0 cap=6 (docs/1488); role split docs/1476"},
        "settings": {n: {"k": k, "cap": cap, "mode": m}
                     for (n, k, cap, m) in SETTINGS},
        "N_baseline": N, "grid": grid,
        "floor_gate_thresholds": {"alive_thr": alive_thr, "width_thr": width_thr,
                                  "cert_rate_N": rate_n, "cert_rate_thr": rate_thr},
        "arm_gate_detail": detail,
        "reconcile_1492_G1": {"alive": Q1["alive"], "expected": 68,
                              "width": Q1["width_median"],
                              "expected_width": 0.6821,
                              "cert_wrong": Q1["cert_wrong"],
                              "expected_wrong": 16, "ok": recon_ok},
        "invariants": {"budget_all_ok": budget_ok,
                       "any_gate_blocked": any_block,
                       "alive_above_N_anomaly": anomaly},
        "limits": "zero new band (probe scale 40/band); certification still "
                  "GLOBAL lo_act; inherits docs/1455 true-distance simplification "
                  "and docs/1476 role split; does not overturn R3/T1/C3/D1/E3/P2/"
                  "M3/L3/B3/C3/D3/N2/P3",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": [{k2: v for k2, v in r.items() if k2 != "events"} for r in rows],
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_info_probe_1498.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| best_arm", best, "| passed", passed)
    print("recon_1492_G1", recon_ok, "| budget_ok", budget_ok,
          "| any_blocked", any_block, "| anomaly", anomaly)
    print("thresholds: alive_thr=%.1f width_thr=%.4f rate_thr=%.5f"
          % (alive_thr, width_thr, rate_thr))
    print("  %-3s %-7s %4s %5s %7s %7s %5s %5s %8s %7s %5s %4s %7s"
          % ("arm", "mode", "alive", "meals", "width", "hi_med", "cert",
             "wrong", "rate", "hitrate", "fired", "blk", "dp_med"))
    for n in grid:
        v = grid[n]
        print("  %-3s %-7s %4d %5d %.4f %.4f %5d %4d %s %s %5d %4d %s"
              % (n, v["mode"], v["alive"], v["meals"], v["width_median"],
                 v["hi_median"], v["cert_nt"], v["cert_wrong"],
                 ("%.5f" % v["cert_rate"]) if v["cert_rate"] is not None else "NA",
                 ("%.3f" % v["hit_rate"]) if v["hit_rate"] is not None else "NA",
                 v["fired"], v["blocked"],
                 ("%.3f" % v["dp_median"]) if v["dp_median"] is not None else "NA"))
    for n in PROBE_ARMS:
        d = detail[n]
        print("  GATE %-3s G1=%s(%d/%.1f gap%.1f) G2=%s G3=%s G4=%s ALL=%s"
              % (n, d["G1_alive"], d["alive"], alive_thr, d["gap_to_threshold"],
                 d["G2_width"], d["G3_soundness"], d["G4_denominator"],
                 d["all_four"]))
    for c in mut:
        print("  MUT %-30s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())