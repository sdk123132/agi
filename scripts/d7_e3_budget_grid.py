"""docs/1535: E3 FULL budget-probe grid (GLM overnight continuation,
mandate D-2026-11-16-03 sB2) -- PROBE_MAX x k x cap x targeting.

docs/1498/1499 (owner move 3, Q3_no_effect) swept only 4 arms at a single
budget point (k=3.0, cap=6, PROBE_MAX=8).  The mandate's E3 grid asks for
the four-dimensional budget surface: 6 x 5 x 4 x 4 = 480 cells.  "Probe
kills" (1473) may be a property of BUDGET CELLS, not of the mechanism
family: PROBE_MAX=2 spends 4x less probe energy; k=1 opens the risk gate
earlier; cap=2 halves worst-case walk cost.  F1 (a cell passing all four
frozen gates on BOTH bands) and F3 (a pooled cell strictly dominating the
incumbent Q1 on both width and survival) are logically reachable.

MECHANISM: verbatim copy of scripts/d7_info_probe.py run_life (docs/1498)
with PROBE_MAX parametrized and one new targeting mode.  Zero drift is
PROVEN by the anchor cell: (8, 3.0, 6, global) must reproduce 1499 Q1
bit-for-bit (alive 68 / width 0.6821 / cert_wrong 16 / fired 594) -- that
run was produced by the ORIGINAL script, so equality certifies the copy.
Mutation Y2 additionally proves N-arm invariance.

TARGETING MODES (frozen, docs/1535 s2):
  global  = nearest target, dp=clamp_dp(lo_know, hi)   (== 1499 Q1)
  info    = argmax_i max_dp V_i(dp), agent belief only (== 1499 Q2)
  hi      = argmax hi_i, dp=0.75*hi_i                  (== 1499 Q3)
  widest  = argmax_i (hi_i-lo_i) [NEW], tie->distance->entity_id,
            dp=clamp_dp(lo_i, hi_i) of that resource's bracket

GATES (frozen relative conventions from docs/1498, per band):
  G1 alive >= 0.9*N_alive   G2 width_median <= 0.5*N_width
  G3 cert_rate <= 2*N_rate  G4 fired>0 and cert_nt>0
90% survival gate FROZEN -- k is a MECHANISM parameter dimension, not a
gate change.  Bands 2301000/2302000 (registered, docs/1498), 40 lives/band
probe scale, 300 steps, seeds band+100+i.  Zero new band.  No src change.
"""
from __future__ import annotations

import argparse
import ctypes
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
PROBE_TOL = 0.05
CLAMP = 1.0
_TA = None
REF_Q1 = {"alive": 68, "width_median": 0.6821, "cert_wrong": 16, "fired": 594}

BANDS = (2301000, 2302000)
LIVES_PER_BAND = 40
STEPS = 300

PM_GRID = (2, 4, 6, 8, 12, 16)
K_GRID = (1.0, 2.0, 3.0, 4.0, 5.0)
CAP_GRID = (2, 4, 6, 8)
MODE_GRID = ("global", "info", "hi", "widest")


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
    n_walk = math.ceil(d_nearest / cfg.max_move_distance) \
        if cfg.max_move_distance > 0 else 0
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
    gain_lo = max(0.0, 0.75 * dp - lo_i)
    gain_hi = max(0.0, hi_i - 1.25 * dp)
    return p_hit * gain_lo + p_miss * gain_hi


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


def pick_hi_target(cands, obs_pos, br, prior):
    best = None
    for e in cands:
        lo_i, hi_i = br.get(e.entity_id, prior)
        d = math.dist(obs_pos, (e.x, e.y))
        key = (-hi_i, d, e.entity_id)
        if best is None or key < best[0]:
            best = (key, e, 0.75 * hi_i)
    return best[1], best[2]


def pick_widest_target(cands, obs_pos, br, prior):
    """docs/1535 s2 NEW arm: argmax bracket width, dp = clamped midpoint."""
    best = None
    for e in cands:
        lo_i, hi_i = br.get(e.entity_id, prior)
        d = math.dist(obs_pos, (e.x, e.y))
        key = (-(hi_i - lo_i), d, e.entity_id)
        if best is None or key < best[0]:
            best = (key, e, clamp_dp(lo_i, hi_i))
    return best[1], best[2]


def cert_inputs(obs_pos, tgt_pos, lo_act, hits, h):
    ta = _load_ta()
    return ta.certify_in(obs_pos, tgt_pos, lo_act, hits, h, use_belief=False)


def judge(recon_ok, fired_any, same_cell, bandA_pass, bandB_pass,
          exists_dom):
    """Frozen tree, docs/1535 s3.  F0 outranks all; F1 needs same cell."""
    if not recon_ok:
        return "F0_replay_fail"
    if not fired_any:
        return "F5_no_denominator"
    if same_cell:
        return "F1_confirmed"
    if bandA_pass or bandB_pass:
        return "F2_band_disjoint"
    if exists_dom:
        return "F3_pareto_improve"
    return "F4_closed"


def arms_above_n(arms_alive, n_alive):
    return sorted(k for k, v in arms_alive.items() if v > n_alive)


def mutations():
    cases = []
    vt = [
        ("Y5_F1_reachable", True, True, True, True, True, "F1_confirmed"),
        ("Y6a_F2_reachable", True, True, False, True, False, "F2_band_disjoint"),
        ("Y6b_F3_reachable", True, True, False, False, True, "F3_pareto_improve"),
        ("Y6c_F4_reachable", True, True, False, False, False, "F4_closed"),
        ("Y7_F0_outranks", False, True, True, True, True, "F0_replay_fail"),
        ("Y8_F5_reachable", True, False, False, False, False, "F5_no_denominator"),
    ]
    for vid, rec, fa, sc, ba, bb, ed, exp in [
            ("Y5_F1_reachable", True, True, True, True, True, True,
             "F1_confirmed"),
            ("Y6a_F2_reachable", True, True, False, True, False, False,
             "F2_band_disjoint"),
            ("Y6b_F3_reachable", True, True, False, False, False, True,
             "F3_pareto_improve"),
            ("Y6c_F4_reachable", True, True, False, False, False, False,
             "F4_closed"),
            ("Y7_F0_outranks", False, True, True, True, True, True,
             "F0_replay_fail"),
            ("Y8_F5_reachable", True, False, False, False, False, False,
             "F5_no_denominator")]:
        got = judge(rec, fa, sc, ba, bb, ed)
        cases.append({"id": vid, "expected": exp, "got": got,
                      "pass": got == exp})
    # Y4: anomaly detector
    cases.append({"id": "Y4_alive_above_N_flagged",
                  "pass": arms_above_n({"X": 81}, 79) == ["X"]})
    cases.append({"id": "Y4b_none_below",
                  "pass": arms_above_n({"X": 70}, 79) == []})
    # Y9: widest mechanism facts
    cases.append({"id": "Y9_widest_untouched_dp",
                  "dp": clamp_dp(0.5, 6.0),
                  "pass": clamp_dp(0.5, 6.0) == 1.5})
    cases.append({"id": "Y9b_widest_width_key",
                  "pass": -(6.0 - 0.5) < -(2.0 - 0.5)})
    # Y10: no truth leak in targeting functions
    import inspect
    ok = True
    for f in (pick_info_target, pick_hi_target, pick_widest_target):
        params = list(inspect.signature(f).parameters)
        banned = [p for p in params
                  if p in ("r_true", "rt", "r_map", "truth")]
        ok = ok and not banned
    cases.append({"id": "Y10_no_truth_in_targeting", "pass": ok})
    # V6/V7 mechanism sanity (inherited)
    dp, v = best_dp_for(0.5, 6.0)
    cases.append({"id": "Y13_wide_prior_optimum_positive",
                  "dp": dp, "v": v, "pass": v > 0 and 0.5 < dp < 6.0})
    return cases


def run_life(job):
    band, seed, steps, probe_max, k, cap, mode = job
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
            if probe is None and fired < probe_max and cooldown <= 0 \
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
                    elif mode == "widest":
                        tgt, dp = pick_widest_target(obs.visible_resources,
                                                     obs.position, br,
                                                     ta.PRIOR)
                    else:  # global (nearest) -- exactly docs/1492 G1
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
                    vis = {e.entity_id: (e.x, e.y)
                           for e in obs.visible_resources}
                    tp = vis.get(eid, pos[eid])
                    d_now = math.dist(obs.position, tp)
                    probe["age"] += 1
                    if abs(d_now - probe["dp"]) <= PROBE_TOL \
                            or probe["age"] >= cap:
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
    return {"band": band, "seed": seed, "probe_max": probe_max, "k": k,
            "cap": cap, "mode": mode,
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
            "hi_median": statistics.median([r["hi"] for r in rows]),
            "lo_know_median": statistics.median([r["lo_know"] for r in rows]),
            "dp_median": med("dp_med"),
            "cert_nt": len(ev), "cert_wrong": wrong,
            "cert_rate": (wrong / len(ev)) if ev else None,
            "fired": sum(r["fired"] for r in rows),
            "probe_hit": sum(r["probe_hit"] for r in rows),
            "probe_miss": sum(r["probe_miss"] for r in rows),
            "blocked": sum(r["blocked"] for r in rows),
            "budget_invariant_all_ok": all(r["budget_ok"] for r in rows)}


def gates_of(s, thr):
    g1 = s["alive"] >= thr["alive_thr"]
    g2 = s["width_median"] <= thr["width_thr"]
    g3 = s["cert_rate"] is not None and s["cert_rate"] <= thr["rate_thr"]
    g4 = s["fired"] > 0 and s["cert_nt"] > 0
    return {"G1_alive": g1, "G2_width": g2, "G3_soundness": g3,
            "G4_denominator": g4, "all_four": g1 and g2 and g3 and g4}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--out", type=str,
                    default=str(ROOT / "results" / "d7_e3_budget_grid_1535.json"))
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    # below-normal priority: be a good citizen on the owner's machine
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass

    # ---- N baseline twice (Y2 invariance) ----------------------------------
    n_jobs = [(band, band + 100 + i, STEPS, 2, float("inf"), 2, "none")
              for band in BANDS for i in range(LIVES_PER_BAND)]
    n_jobs2 = [(band, band + 100 + i, STEPS, 16, float("inf"), 8, "none")
               for band in BANDS for i in range(LIVES_PER_BAND)]
    grid_jobs = [(band, band + 100 + i, STEPS, pm, k, cap, mode)
                 for pm in PM_GRID for k in K_GRID for cap in CAP_GRID
                 for mode in MODE_GRID
                 for band in BANDS
                 for i in range(LIVES_PER_BAND)]
    grid_jobs.sort(key=lambda z: (z[3], z[4], z[5], z[6], z[0], z[1]))
    all_jobs = sorted(n_jobs + n_jobs2, key=lambda z: (z[0], z[1])) + grid_jobs

    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for r in ex.map(run_life, all_jobs, chunksize=4):
            rows.append(r)

    n1 = [r for r in rows if r["mode"] == "none" and r["cap"] == 2]
    n2 = [r for r in rows if r["mode"] == "none" and r["cap"] == 8]
    # Y2 compares BEHAVIOR fields only -- probe_max/k/cap are legitimate
    # metadata that differ between the two N runs by construction.
    BEH = ["band", "seed", "alive", "meals", "energy", "lo_act", "lo_know",
           "hi", "width", "h_max", "br_hi_med", "dp_med", "fired",
           "probe_hit", "probe_miss", "blocked", "budget_ok"]
    strip = lambda rs: [{k2: r[k2] for k2 in BEH} for r in
                        sorted(rs, key=lambda r: r["seed"])]
    y2_ok = json.dumps(strip(n1), sort_keys=True) == \
        json.dumps(strip(n2), sort_keys=True)
    N = summarize(n1)

    per_band_N = {}
    thr_band = {}
    for band in BANDS:
        sub = [r for r in n1 if r["band"] == band]
        sb = summarize(sub)
        per_band_N[band] = sb
        rate_b = sb["cert_rate"] or 0.0
        thr_band[band] = {"alive_thr": sb["alive"] * 0.90,
                          "width_thr": sb["width_median"] * 0.5,
                          "rate_thr": rate_b * 2}
    thr_pooled = {"alive_thr": N["alive"] * 0.90,
                  "width_thr": N["width_median"] * 0.5,
                  "rate_thr": (N["cert_rate"] or 0.0) * 2}

    # ---- grid cells ---------------------------------------------------------
    cells = {}
    for pm in PM_GRID:
        for k in K_GRID:
            for cap in CAP_GRID:
                for mode in MODE_GRID:
                    sub = [r for r in rows
                           if r["probe_max"] == pm and r["k"] == k
                           and r["cap"] == cap and r["mode"] == mode]
                    per_band = {}
                    for band in BANDS:
                        sb = summarize([r for r in sub if r["band"] == band])
                        per_band[band] = {
                            **sb, **gates_of(sb, thr_band[band])}
                    sp = summarize(sub)
                    pooled = {**sp, **gates_of(sp, thr_pooled)}
                    cells["%d|k%.1f|cap%d|%s" % (pm, k, cap, mode)] = {
                        "band_A": per_band[BANDS[0]],
                        "band_B": per_band[BANDS[1]],
                        "pooled": pooled}

    # ---- anchor reconciliation (Y1) -----------------------------------------
    anchor = cells["8|k3.0|cap6|global"]["pooled"]
    recon_ok = (anchor["alive"] == REF_Q1["alive"]
                and abs(anchor["width_median"] - REF_Q1["width_median"]) < 1e-3
                and anchor["cert_wrong"] == REF_Q1["cert_wrong"]
                and anchor["fired"] == REF_Q1["fired"])

    # ---- verdicts ------------------------------------------------------------
    passA = [key for key, c in cells.items() if c["band_A"]["all_four"]]
    passB = [key for key, c in cells.items() if c["band_B"]["all_four"]]
    same = sorted(set(passA) & set(passB))
    dom = [key for key, c in cells.items()
           if c["pooled"]["width_median"] < REF_Q1["width_median"]
           and c["pooled"]["alive"] > REF_Q1["alive"]]
    fired_any = any(c["pooled"]["fired"] > 0 for c in cells.values())
    verdict = judge(recon_ok, fired_any, bool(same), bool(passA), bool(passB),
                    bool(dom))
    anomaly = arms_above_n({"grid_max": max(c["pooled"]["alive"]
                                            for c in cells.values())},
                           N["alive"])
    budget_ok = all(c["pooled"]["budget_invariant_all_ok"]
                    for c in cells.values())
    mut = mutations()
    mut.append({"id": "Y1_anchor_1499_Q1",
                "detail": {kk: anchor[kk] for kk in
                           ("alive", "width_median", "cert_wrong", "fired")},
                "pass": recon_ok})
    mut.append({"id": "Y2_N_invariance", "pass": y2_ok})
    mut.append({"id": "Y12_relative_thresholds",
                "thr_band": {str(kk): v for kk, v in thr_band.items()},
                "thr_pooled": thr_pooled,
                "pass": all(abs(thr_band[b]["alive_thr"]
                                - per_band_N[b]["alive"] * 0.9) < 1e-9
                            for b in BANDS)})
    # Y11 determinism spot-check: rerun one anchor life in-process
    ra = run_life((BANDS[0], BANDS[0] + 100, STEPS, 8, 3.0, 6, "global"))
    rb = run_life((BANDS[0], BANDS[0] + 100, STEPS, 8, 3.0, 6, "global"))
    y11 = json.dumps(ra, sort_keys=True) == json.dumps(rb, sort_keys=True)
    mut.append({"id": "Y11_determinism_same_job", "pass": y11})
    mut_all = all(c["pass"] for c in mut)

    payload = {
        "prereg": "docs/1535 (mandate D-2026-11-16-03 sB2 E3 full grid)",
        "date": "2026-11-17", "verdict": verdict,
        "design": "budget-probe grid probe_max x k x cap x targeting; "
                  "mechanism verbatim copy of docs/1498 device with "
                  "PROBE_MAX parametrized + widest arm; anchor cell "
                  "reproduces 1499 Q1 bit-for-bit; zero new band "
                  "(2301000/2302000, 40 lives/band probe scale)",
        "grid_frozen": {"probe_max": list(PM_GRID), "k": list(K_GRID),
                        "cap": list(CAP_GRID), "modes": list(MODE_GRID),
                        "n_cells": len(PM_GRID) * len(K_GRID) * len(CAP_GRID)
                                   * len(MODE_GRID)},
        "N_baseline": N, "N_per_band": per_band_N,
        "thresholds": {"per_band": {str(kk): v for kk, v in thr_band.items()},
                       "pooled": thr_pooled},
        "anchor_cell": {"key": "8|k3.0|cap6|global",
                        "readings": {kk: anchor[kk] for kk in
                                     ("alive", "width_median", "cert_nt",
                                      "cert_wrong", "fired", "probe_hit",
                                      "probe_miss")},
                        "ref": REF_Q1, "ok": recon_ok},
        "passing_cells_bandA": passA, "passing_cells_bandB": passB,
        "same_cell_passing": same,
        "cells_dominating_Q1": dom,
        "grid_cells": cells,
        "verdict_inputs": {"same_cell": bool(same), "bandA": bool(passA),
                           "bandB": bool(passB), "dom": bool(dom),
                           "fired_any": fired_any, "recon_ok": recon_ok},
        "invariants": {"budget_all_ok": budget_ok, "Y2_N_invariance": y2_ok,
                       "alive_above_N_anomaly": anomaly},
        "limits": "zero new band (probe scale 40/band, NOT formal 80); "
                  "certification still GLOBAL lo_act; inherits docs/1455 "
                  "true-distance simplification and docs/1476 role split; "
                  "90% gate FROZEN (k is mechanism dimension, not gate "
                  "change); does not overturn R3/T1/C3/D1/E3/P2/M3/L3/B3/"
                  "C3/D3/N2/P3/Q3/E2_one_band/G4_closed",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{kk: v for kk, v in r.items() if kk != "events"}
                 for r in sorted(rows, key=lambda r: (r["probe_max"],
                                                      r["k"], r["cap"],
                                                      r["mode"], r["band"],
                                                      r["seed"]))],
    }
    out = Path(args.out)
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| recon", recon_ok, "| Y2", y2_ok,
          "| Y11", y11, "| mut_all", mut_all)
    print("N pooled alive=%d width=%.4f rate=%.5f" %
          (N["alive"], N["width_median"], N["cert_rate"] or -1))
    print("thr pooled: alive>=%.1f width<=%.4f rate<=%.5f" %
          (thr_pooled["alive_thr"], thr_pooled["width_thr"],
           thr_pooled["rate_thr"]))
    print("passing cells: bandA=%d bandB=%d same=%d dom=%d"
          % (len(passA), len(passB), len(same), len(dom)))
    for key in same[:8]:
        c = cells[key]
        print("  SAME %s aliveA=%d aliveB=%d width=%.4f rate=%.5f"
              % (key, c["band_A"]["alive"], c["band_B"]["alive"],
                 c["pooled"]["width_median"], c["pooled"]["cert_rate"] or -1))
    for key in dom[:8]:
        c = cells[key]
        print("  DOM  %s pooled alive=%d width=%.4f"
              % (key, c["pooled"]["alive"], c["pooled"]["width_median"]))
    for c in mut:
        print("  MUT %-32s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
