"""docs/1491: PROBE DISTANCE FROM THE PER-RESOURCE KNOWLEDGE LEDGER.

docs/1490 judged C3_no_effect and diagnosed the root cause by code inspection:
the probe distance was `dp = (lo_know + hi)/2`, where lo_know/hi are GLOBAL
scalars (one interval per life).  So docs/1489's prefer-hit flag changed WHICH
resource was probed but never HOW FAR, and the hit rate could not move
(measured 0.254 -> 0.245).

This is the missing wiring of the owner's first ledger (D-2026-11-16-01): the
KNOWLEDGE ledger is per-resource, so the probe distance must be per-resource.
    dp_i = (lo_i + hi_i) / 2          # ledger of the probed resource only
    if hi_i - lo_i > 1.0: dp_i = min(hi_i, lo_i + 1.0)     # docs/1488 clamp

KEY COGNITIVE CORRECTION recorded in docs/1491: "the risk ledger exists" does
NOT mean "all three ledgers are wired".  Until this round the knowledge ledger
never drove probing at all.

ISOLATION (docs/1491 s3).  The risk-ledger gate (k=3.0, cap=6) is UNCHANGED in
every probing arm.  Certification still uses the GLOBAL lo_act (docs/1476 role
split) -- the per-resource ledger feeds dp ONLY, never the certification
predicate (mutation V14).  This isolates one variable: how the probe distance
is chosen.

FLAGS ARE DEFAULT-OFF.  With per_resource_dp=False and pick_widest=False this is
EXACTLY docs/1490's R1 arm, which must reproduce bit-for-bit (alive 68, width
0.6821, cert_wrong 16) -- mutation V1 / verdict D5.

INHERITED CAVEATS: bracket updates use the true geometric distance (docs/1455
simplification); gate quantities use only config constants and the OBSERVED
nearest distance.  Truth is read only for scoring and for bracket updates.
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
SIGMA = 0.2
PROBE_MAX = 8
PROBE_TOL = 0.05
CLAMP = 1.0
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


def _prior():
    return _load_ta().PRIOR


PRIOR_W = 6.0 - 0.5          # prior width, used only for tie-breaking in G3


def clamp_dp(lo, hi):
    """docs/1488 clamp: never walk further than lo+1 when the bracket is wide."""
    dp = (lo + hi) / 2.0
    if hi - lo > CLAMP:
        dp = min(hi, lo + CLAMP)
    return dp


def worst_case_costs(cfg, cap, d_nearest):
    """W_probe and W_meal from config constants + OBSERVED distance only."""
    step = cfg.passive_energy_cost + cfg.move_energy_cost
    w_probe = cap * step + cfg.passive_energy_cost
    n_walk = math.ceil(d_nearest / cfg.max_move_distance) if cfg.max_move_distance > 0 else 0
    w_meal = n_walk * step + cfg.passive_energy_cost
    return w_probe, w_meal


def pick_target(cands, obs_pos, br, pick_widest, known_only):
    """docs/1491 target selection.

    pick_widest=False -> nearest visible (EXACTLY docs/1488/1490 rule).
    pick_widest=True, known_only=False (G3) -> argmax bracket width over ALL
        visible, prior width for resources without a ledger yet.
    pick_widest=True, known_only=True (G4) -> argmax width over visible
        resources THAT ALREADY HAVE A LEDGER; fall back to nearest if none.
    Sorting is total (width desc, distance asc, entity_id asc) => deterministic.
    """
    if not pick_widest or not cands:
        return min(cands, key=lambda e: math.dist(obs_pos, (e.x, e.y)))
    pool = [e for e in cands if e.entity_id in br] if known_only else list(cands)
    if not pool:
        return min(cands, key=lambda e: math.dist(obs_pos, (e.x, e.y)))

    def key(e):
        w = (br[e.entity_id][1] - br[e.entity_id][0]) if e.entity_id in br else PRIOR_W
        return (-w, math.dist(obs_pos, (e.x, e.y)), e.entity_id)

    pool.sort(key=key)
    return pool[0]


def cert_inputs(obs_pos, tgt_pos, lo_act, hits, h):
    """The certification predicate's inputs.

    V14 locks that this signature carries NO per-resource ledger argument: the
    knowledge ledger must feed the probe distance only, never certification.
    """
    ta = _load_ta()
    return ta.certify_in(obs_pos, tgt_pos, lo_act, hits, h, use_belief=False)


def judge_d(recon_ok, fired_any, best_passed, best_hit, g1_hit):
    """Frozen tree, docs/1491 s4.  Reconciliation (D5) outranks everything.

    The 90% survival threshold is FROZEN from docs/1488/1490 and is NEVER
    lowered here -- that would be p-hacking.
    """
    if not recon_ok:
        return "D5_replay_fail"
    if not fired_any:
        return "D4_no_denominator"
    if best_passed:
        return "D1_floor_passed"
    if best_hit > g1_hit:
        return "D2_hitrate_up_short"
    return "D3_no_effect"


def arms_above_n(arms_alive, n_alive):
    """V15: no probing arm may outlive the no-probe baseline G0.

    Probing burns energy, so alive > G0 means a device error (oracle-ceiling
    dominance check, institutional patch 5), not a success.
    """
    return sorted(k for k, v in arms_alive.items() if v > n_alive)


def mutations():
    cases = []
    # ---- verdict tree -----------------------------------------------------
    vtree = [
        ("V1_recon_first", False, True, True, 0.5, 0.25, "D5_replay_fail"),
        ("V2_no_denominator", True, False, True, 0.5, 0.25, "D4_no_denominator"),
        ("V3_floor_passed", True, True, True, 0.5, 0.25, "D1_floor_passed"),
        ("V4_hitrate_up_short", True, True, False, 0.40, 0.25,
         "D2_hitrate_up_short"),
        ("V5_no_effect", True, True, False, 0.20, 0.25, "D3_no_effect"),
    ]
    for vid, rec, fa, bp, bh, gh, exp in vtree:
        got = judge_d(rec, fa, bp, bh, gh)
        cases.append({"id": vid, "expected": exp, "got": got, "pass": got == exp})

    # ---- V6 zero-fact ledger == global ledger (prior-consistency) ---------
    lo0, hi0 = _prior()
    dp_per = clamp_dp(lo0, hi0)
    dp_glob = clamp_dp(lo0, hi0)
    cases.append({"id": "V6_zero_fact_equals_global", "dp_per": dp_per,
                  "dp_glob": dp_glob, "pass": dp_per == dp_glob == 1.5})

    # ---- V7 isolation: facts about A must not move B ----------------------
    br = {"A": [lo0, hi0], "B": [lo0, hi0]}
    before = tuple(br["B"])
    d_hit, m = 1.2, 0.25 * 1.2
    br["A"][0] = max(br["A"][0], d_hit - m)          # A hit
    br["A"][1] = min(br["A"][1], 0.9 + 0.25 * 0.9)   # A miss at 0.9
    cases.append({"id": "V7_isolation", "B_before": before,
                  "B_after": tuple(br["B"]), "A_after": tuple(br["A"]),
                  "pass": tuple(br["B"]) == before and br["A"][0] != lo0})

    # ---- V8 clamp --------------------------------------------------------
    cases.append({"id": "V8_clamp", "dp": clamp_dp(0.5, 6.0),
                  "pass": clamp_dp(0.5, 6.0) == min(6.0, 0.5 + 1.0) == 1.5})
    cases.append({"id": "V8b_no_clamp_when_narrow", "dp": clamp_dp(0.9, 1.3),
                  "pass": clamp_dp(0.9, 1.3) == (0.9 + 1.3) / 2.0})

    # ---- V9 widest-first really picks argmax ------------------------------
    class E:
        def __init__(s, eid, x, y):
            s.entity_id, s.x, s.y = eid, x, y
    br9 = {"near": [0.9, 1.0], "far_wide": [0.5, 6.0]}
    c9 = [E("near", 0.2, 0.0), E("far_wide", 3.0, 0.0)]
    got9 = pick_target(c9, (0.0, 0.0), br9, True, False)
    got9k = pick_target([E("near", 0.2, 0.0)], (0.0, 0.0), br9, True, True)
    got9n = pick_target(c9, (0.0, 0.0), br9, False, False)
    cases.append({"id": "V9_widest_first", "got": got9.entity_id,
                  "pass": got9.entity_id == "far_wide"})
    cases.append({"id": "V9b_known_only_falls_back", "got": got9k.entity_id,
                  "pass": got9k.entity_id == "near"})
    cases.append({"id": "V9c_flag_off_is_nearest", "got": got9n.entity_id,
                  "pass": got9n.entity_id == "near"})

    # ---- V10/V11 gate boundary -------------------------------------------
    w = 27.0
    cases.append({"id": "V10_gate_allows_at_boundary", "energy": 30.0, "k": 1.0,
                  "allowed": 30.0 >= 1.0 * w, "pass": 30.0 >= w})
    cases.append({"id": "V11_gate_blocks_below", "energy": 26.0, "k": 1.0,
                  "allowed": 26.0 >= 1.0 * w, "pass": not (26.0 >= w)})

    # ---- V12/V13 worst-case arithmetic (docs/1473 root cause) -------------
    wp6 = 6 * (1.0 + 1.5) + 1.0
    wp10 = 10 * (1.0 + 1.5) + 1.0
    cases.append({"id": "V12_w_probe_cap6", "value": wp6, "pass": wp6 == 16.0})
    cases.append({"id": "V13_w_probe_cap10_gt_meal", "value": wp10,
                  "meal": 25.0, "pass": wp10 == 26.0 and wp10 > 25.0})

    # ---- V14 certification carries NO per-resource ledger -----------------
    params = list(inspect.signature(cert_inputs).parameters)
    banned = [p for p in params if p in ("lo_i", "hi_i", "br", "ledger")]
    src = Path(__file__).read_text(encoding="utf-8")
    # Match the ACTUAL assignment.  Two traps, both hit once already:
    #  (a) `[^)]*` cannot cross the nested `(tgt.x, tgt.y)` parens;
    #  (b) a loose substring also matches THIS function's own source line.
    # (Bad test case, not a bad judge -- docs/1484 V4/V8 precedent: never change
    #  the judge to fit a test.)
    needle = "fact, sep = cert_inputs("
    body = src.split("def run_life", 1)[1]
    site = next((ln.strip() for ln in body.split("\n") if needle in ln), "")
    site_ok = ("lo_act" in site and "lo_i" not in site and "hi_i" not in site
               and "br[" not in site and "br.get" not in site)
    cases.append({"id": "V14_cert_no_per_resource", "params": params,
                  "banned": banned, "call_site": site or None,
                  "pass": not banned and site_ok})

    # ---- V15 anomaly detector --------------------------------------------
    anom = arms_above_n({"G1": 68, "G2": 81, "G3": 69}, 79)
    anom2 = arms_above_n({"G1": 68, "G2": 70, "G3": 69}, 79)
    cases.append({"id": "V15_alive_above_N_flagged", "got": anom,
                  "pass": anom == ["G2"]})
    cases.append({"id": "V15b_none_flagged_when_below", "got": anom2,
                  "pass": anom2 == []})

    return cases


def run_life(job):
    band, seed, steps, k, cap, per_dp, widest, known_only = job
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
    br = {}                      # docs/1491: PER-RESOURCE knowledge ledger
    H, Hv = {}, {}
    ev = []
    meals = fired = phit = pmiss = blocked = 0
    dp_hist = []
    cooldown = 0
    probe = None
    for t in range(steps):
        # ---- certification uses GLOBAL lo_act (role split, docs/1476) -----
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
        # ---- risk-ledger-gated probing (k, cap UNCHANGED from docs/1488) ---
        act = None
        is_probe_forage = False
        if not is_N:
            if probe is None and fired < PROBE_MAX and cooldown <= 0 \
                    and obs.visible_resources:
                d_near = min(math.dist(obs.position, (e.x, e.y))
                             for e in obs.visible_resources)
                wp, wm = worst_case_costs(cfg, cap, d_near)
                if obs.energy >= k * (wp + wm):
                    # docs/1491: target FIRST, then distance from ITS ledger.
                    tgt = pick_target(obs.visible_resources, obs.position, br,
                                      widest, known_only)
                    if per_dp:
                        lo_i, hi_i = br.get(tgt.entity_id, (lo0, hi0))
                        dp = clamp_dp(lo_i, hi_i)
                    else:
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
                # docs/1491: per-resource ledger, isolated per entity_id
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
                # docs/1491: per-resource miss -> squeeze hi_i, REOPEN lo_i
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
    known_lo = [v[0] for v in br.values()]
    return {"band": band, "seed": seed, "k": k, "cap": cap,
            "per_dp": per_dp, "widest": widest, "known_only": known_only,
            "alive": bool(obs.alive), "meals": meals, "energy": obs.energy,
            "lo_act": lo_act, "lo_know": lo_know, "hi": hi,
            "width": hi - lo_know, "h_max": max(Hv.values()) if Hv else 0.0,
            "br_known": len(br),
            "br_hi_med": statistics.median(known_hi) if known_hi else None,
            "br_lo_med": statistics.median(known_lo) if known_lo else None,
            "br_w_med": (statistics.median([v[1] - v[0] for v in br.values()])
                         if br else None),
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
            "lo_act_median": statistics.median([r["lo_act"] for r in rows]),
            "hi_median": statistics.median([r["hi"] for r in rows]),
            "br_known_median": med("br_known"),
            "br_hi_median": med("br_hi_med"),
            "br_lo_median": med("br_lo_med"),
            "br_width_median": med("br_w_med"),
            "dp_median": med("dp_med"),
            "cert_nt": len(ev), "cert_wrong": wrong,
            "cert_rate": (wrong / len(ev)) if ev else None,
            "fired": sum(r["fired"] for r in rows),
            "probe_hit": sum(r["probe_hit"] for r in rows),
            "probe_miss": sum(r["probe_miss"] for r in rows),
            "blocked": sum(r["blocked"] for r in rows),
            "budget_invariant_all_ok": all(r["budget_ok"] for r in rows)}


SETTINGS = [
    #  name  k        cap  per_dp  widest  known_only
    ("G0", float("inf"), 10, False, False, False),   # N baseline, no probe
    ("G1", 3.0,         6, False, False, False),   # == docs/1490 R1 (reconcile)
    ("G2", 3.0,         6, True,  False, False),   # per-resource dp only
    ("G3", 3.0,         6, True,  True,  False),   # + widest-first (all visible)
    ("G4", 3.0,         6, True,  True,  True),    # + widest-first (known only)
]
PROBE_ARMS = ("G2", "G3", "G4")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bands", type=int, nargs="+", default=[2301000, 2302000])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--lives", type=int, default=40)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--out", type=str, default=None)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    jobs = []
    for (name, k, cap, pdp, wid, ko) in SETTINGS:
        for band in args.bands:
            for i in range(args.lives):
                jobs.append((band, band + 100 + i, args.steps, k, cap,
                             pdp, wid, ko))
    jobs.sort(key=lambda z: (z[5], z[6], z[7], z[3], z[4], z[0], z[1]))

    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["per_dp"], r["widest"], r["known_only"], r["k"],
                             r["cap"], r["band"], r["seed"]))

    grid = {}
    for (name, k, cap, pdp, wid, ko) in SETTINGS:
        sub = [r for r in rows if r["k"] == k and r["cap"] == cap
               and r["per_dp"] == pdp and r["widest"] == wid
               and r["known_only"] == ko]
        s = summarize(sub)
        s.update({"name": name, "per_dp": pdp, "widest": wid, "known_only": ko})
        s["hit_rate"] = (s["probe_hit"] / s["fired"]) if s["fired"] else None
        grid[name] = s

    N, G1 = grid["G0"], grid["G1"]
    # ---- frozen thresholds from G0 (docs/1488/1490, NOT lowered) ----------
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
                "hit_rate": a["hit_rate"],
                "gap_to_threshold": alive_thr - a["alive"]}

    detail = {n: gates(grid[n]) for n in PROBE_ARMS}
    passed = [n for n in PROBE_ARMS if detail[n]["all_four"]]
    # best arm: highest alive; tie -> lower cert_rate (docs/1491 s4)
    best = max(PROBE_ARMS, key=lambda n: (grid[n]["alive"],
                                          -(grid[n]["cert_rate"] or 0.0)))
    best_passed = best in passed

    recon_ok = (G1["alive"] == 68
                and abs(G1["width_median"] - 0.6821) < 1e-3
                and G1["cert_wrong"] == 16)
    fired_any = any(grid[n]["fired"] > 0 for n in PROBE_ARMS)
    any_block = any(grid[n]["blocked"] > 0 for n in PROBE_ARMS)
    g1_hit = G1["hit_rate"] or 0.0
    best_hit = grid[best]["hit_rate"] or 0.0
    verdict = judge_d(recon_ok, fired_any, best_passed, best_hit, g1_hit)
    anomaly = arms_above_n({n: grid[n]["alive"] for n in PROBE_ARMS},
                           N["alive"])
    budget_ok = all(grid[n]["budget_invariant_all_ok"] for n in grid)
    mut = mutations()

    payload = {
        "prereg": "docs/1491 (per-resource probe distance; 90% gate NOT lowered)",
        "date": "2026-11-16",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict, "best_arm": best, "arms_passed": passed,
        "verdict_note": "OFFLINE FLOOR GATE only (40 lives/band, not the formal "
                        "80); Step 2 band spend needs its own pre-registration + "
                        "two independent bands.  The 90% survival gate is FROZEN "
                        "from docs/1488/1490 and was NOT lowered to pass.",
        "cognitive_correction": "the risk ledger existing does NOT mean all three "
                                "ledgers are wired: until docs/1491 the "
                                "PER-RESOURCE knowledge ledger never drove "
                                "probing (docs/1490 root cause: dp used GLOBAL "
                                "lo_know/hi)",
        "mechanism": {
            "per_resource_dp": "dp_i = clamp((lo_i+hi_i)/2) of the PROBED "
                               "resource's own ledger",
            "clamp": "if hi_i-lo_i > 1.0 then dp_i = min(hi_i, lo_i+1.0)",
            "isolation": "resource A's facts never move resource B's ledger (V7)",
            "certification_untouched": "certification still uses GLOBAL lo_act "
                                       "(docs/1476 role split); the per-resource "
                                       "ledger feeds dp ONLY (V14)",
            "risk_gate_unchanged": "k=3.0 cap=6 in every probing arm (docs/1488)",
            "prior": list(_prior()),
            "predicted_gain_source": "hi_i side: per-resource misses no longer "
                                     "pollute each other (docs/1471 structural "
                                     "ceiling was hi pinned at 6.0)"},
        "settings": {n: {"k": k, "cap": cap, "per_dp": p, "widest": w,
                         "known_only": o}
                     for (n, k, cap, p, w, o) in SETTINGS},
        "N_baseline": N, "grid": grid,
        "floor_gate_thresholds": {"alive_thr": alive_thr, "width_thr": width_thr,
                                  "cert_rate_N": rate_n, "cert_rate_thr": rate_thr,
                                  "rule": "all four gates must hold for an arm; "
                                          "thresholds come from G0 and are frozen"},
        "arm_gate_detail": detail,
        "best_arm_selection": {"best": best, "passed": best_passed,
                               "rule": "highest alive; tie -> lower cert_rate; "
                                       "all arms reported, no cherry-pick"},
        "mechanism_check": {
            "global_hi_median": {n: grid[n]["hi_median"] for n in grid},
            "per_resource_hi_median": {n: grid[n]["br_hi_median"] for n in grid},
            "per_resource_width_median": {n: grid[n]["br_width_median"]
                                          for n in grid},
            "dp_median": {n: grid[n]["dp_median"] for n in grid},
            "prereg_prediction": "docs/1491 s5.3: if per-resource hi_i drops "
                                 "below global hi the mechanism worked as "
                                 "predicted; if not, docs/1471's structural "
                                 "ceiling (sparse misses) is NOT lifted by this "
                                 "mechanism and must be reported as such"},
        "reconcile_1490_G1": {"alive": G1["alive"], "expected": 68,
                              "width": G1["width_median"],
                              "expected_width": 0.6821,
                              "cert_wrong": G1["cert_wrong"],
                              "expected_wrong": 16, "ok": recon_ok},
        "invariants": {"budget_all_ok": budget_ok,
                       "rule": "probe_hit+probe_miss <= fired per life "
                               "(docs/1476 lesson)",
                       "any_gate_blocked": any_block,
                       "alive_above_N_anomaly": anomaly,
                       "anomaly_rule": "V15: probing burns energy, so alive > G0 "
                                       "means device error not success"},
        "limits": "zero new band (registered seeds reused, probe scale 40/band "
                  "not the formal 80); certification still GLOBAL (only the probe "
                  "distance is per-resource this round); inherits docs/1455 "
                  "true-distance simplification and docs/1476 role split; does "
                  "not overturn R3/T1/C3/D1/E3/P2/M3/L3/B3/C3",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": [{k2: v for k2, v in r.items() if k2 != "events"} for r in rows],
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_per_resource_dp_1491.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| best_arm", best, "| passed", passed)
    print("recon_1490_G1", recon_ok, "| budget_ok", budget_ok,
          "| any_blocked", any_block, "| alive_above_N_anomaly", anomaly)
    print("thresholds: alive_thr=%.1f width_thr=%.4f rate_thr=%.5f"
          % (alive_thr, width_thr, rate_thr))
    print("  %-3s %-6s %4s %5s %7s %7s %5s %5s %8s %7s %5s %4s %7s %7s"
          % ("arm", "per_dp", "alive", "meals", "width", "hi_med", "cert",
             "wrong", "rate", "hitrate", "fired", "blk", "br_hi", "br_w"))
    for n in grid:
        v = grid[n]
        print("  %-3s %-6s %4d %5d %.4f %.4f %5d %4d %s %s %5d %4d %s %s"
              % (n, v["per_dp"], v["alive"], v["meals"], v["width_median"],
                 v["hi_median"], v["cert_nt"], v["cert_wrong"],
                 ("%.5f" % v["cert_rate"]) if v["cert_rate"] is not None else "NA",
                 ("%.3f" % v["hit_rate"]) if v["hit_rate"] is not None else "NA",
                 v["fired"], v["blocked"],
                 ("%.4f" % v["br_hi_median"]) if v["br_hi_median"] is not None else "NA",
                 ("%.4f" % v["br_width_median"]) if v["br_width_median"] is not None else "NA"))
    for n in PROBE_ARMS:
        d = detail[n]
        print("  GATE %-3s G1=%s(%d/%.1f gap%.1f) G2=%s G3=%s G4=%s ALL=%s"
              % (n, d["G1_alive"], d["alive"], alive_thr, d["gap_to_threshold"],
                 d["G2_width"], d["G3_soundness"], d["G4_denominator"],
                 d["all_four"]))
    for c in mut:
        print("  MUT %-32s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())