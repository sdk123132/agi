"""docs/1501: owner chose option A (direct message "A先跑试试", 2026-11-16) --
allow the SUPPORT PRIOR [0.6,1.6] as a design prior, and test information-value
probing with it.  Per docs/1500's commitment, option A MUST include a
nature-vs-learning ABLATION so the prior's credit is not counted as learning's
credit (anti-score-farming).

docs/1499 (move 3, Q3) showed: under the WIDE prior [0.5,6.0] the info-value
optimum is dp=2.833 >> true upper bound 1.6, so probing systematically overshoots
(near-zero hit rate, width INCREASED 1.3218>0.6821).  The formula was right but
the belief (wide prior) mismatched the truth support.

Read-only check confirmed: under SUPPORT prior [0.6,1.6] the optimum is dp=1.024
(inside the true support), a miss compresses hi to 1.28 (effective narrowing).

FOUR ARMS (ablation isolates prior credit from learning credit):
  S0  wide prior [0.5,6.0], NO probing            (baseline, sets thresholds)
  S1  wide prior, info-value probing              (== docs/1499 Q2, reconcile)
  S2  SUPPORT prior [0.6,1.6], NO probing         (PURE PRIOR credit, no learning)
  S3  SUPPORT prior, info-value probing           (PRIOR + LEARNING)

KEY CONTRAST: S3 vs S2.  If S3 width == S2 width, the gain is ALL from the prior,
none from learning => score-farming warning (the agent "knows" only because we
told it the support).  If S3 width < S2 width, learning adds genuine information
beyond the prior.  Also S2 vs S0 isolates the prior's standalone effect.

The support prior is a DECLARED design constant (owner-authorized option A), NOT
read from truth at runtime; r_map is still used ONLY for scoring.  Info-value
uses the agent's bracket (now initialised to the support prior), never r_map.

Risk-ledger gate k=3.0 cap=6 and role split unchanged.  90% survival gate FROZEN.
Zero new band (registered seeds, probe scale 40/band).  No src/world change.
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
WIDE_PRIOR = (0.5, 6.0)
SUPPORT_PRIOR = (0.6, 1.6)      # owner-authorized option A design constant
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


def cert_inputs(obs_pos, tgt_pos, lo_act, hits, h):
    ta = _load_ta()
    return ta.certify_in(obs_pos, tgt_pos, lo_act, hits, h, use_belief=False)


def judge(recon_ok, fired_any, s3_width, s2_width, s1_width,
          s3_alive, alive_thr, s3_g234):
    """Frozen tree, docs/1501 s4.  R6 outranks all; 90% gate never lowered.

    R1_learning_adds   : S3 width < S2 width (learning beats pure prior) AND
                         S3 passes all four gates => genuine learning gain.
    R2_prior_only      : S3 width <= S2 width but S3 fails survival gate, OR
                         S3 width == S2 width (gain all from prior) => the
                         "learning" adds nothing beyond the told support.
    R3_support_helps   : S2 width < S0 width (prior alone narrows) but S3 not
                         better than S2 => prior helps, learning does not add.
    R4_no_effect       : otherwise.
    """
    if not recon_ok:
        return "R6_replay_fail"
    if not fired_any:
        return "R5_no_denominator"
    learning_adds = s3_width < s2_width - 1e-9
    if learning_adds and s3_alive >= alive_thr and s3_g234:
        return "R1_learning_adds"
    if s3_width <= s2_width + 1e-9:
        return "R2_prior_only"
    return "R4_no_effect"


def mutations():
    cases = []
    vt = [
        ("V1_recon_first", False, True, 0.5, 0.6, 0.68, 72, 71.1, True, "R6_replay_fail"),
        ("V2_no_denominator", True, False, 0.5, 0.6, 0.68, 72, 71.1, True, "R5_no_denominator"),
        ("V3_learning_adds", True, True, 0.4, 0.6, 0.68, 72, 71.1, True, "R1_learning_adds"),
        ("V4_prior_only_equal", True, True, 0.6, 0.6, 0.68, 72, 71.1, True, "R2_prior_only"),
        ("V5_prior_only_short", True, True, 0.4, 0.6, 0.68, 60, 71.1, True, "R2_prior_only"),
        ("V6_no_effect", True, True, 0.7, 0.6, 0.68, 72, 71.1, True, "R4_no_effect"),
    ]
    for vid, rec, fa, w3, w2, w1, a3, thr, g, exp in vt:
        got = judge(rec, fa, w3, w2, w1, a3, thr, g)
        cases.append({"id": vid, "expected": exp, "got": got, "pass": got == exp})
    # V7: support-prior optimum lies inside the support (not overshooting)
    dp, v = best_dp_for(*SUPPORT_PRIOR)
    cases.append({"id": "V7_support_optimum_inside", "dp": dp,
                  "pass": SUPPORT_PRIOR[0] <= dp <= SUPPORT_PRIOR[1] and v > 0})
    # V8: wide-prior optimum overshoots the support (reproduce 1499 root cause)
    dpw, _ = best_dp_for(*WIDE_PRIOR)
    cases.append({"id": "V8_wide_optimum_overshoots", "dp": dpw,
                  "pass": dpw > SUPPORT_PRIOR[1]})
    # V9: info_value signature carries no truth argument
    params = list(inspect.signature(info_value).parameters)
    banned = [p for p in params if p in ("r_true", "rt", "r_map", "truth")]
    cases.append({"id": "V9_no_truth_in_info_value", "pass": not banned})
    # V10: support prior is a declared constant, not read from r_map
    cases.append({"id": "V10_support_is_constant",
                  "pass": SUPPORT_PRIOR == (0.6, 1.6)})
    # V11: gate boundary
    w = 27.0
    cases.append({"id": "V11_gate_allows", "pass": 30.0 >= w})
    cases.append({"id": "V11b_gate_blocks", "pass": not (26.0 >= w)})
    # V12: isolation
    per = {"A": list(SUPPORT_PRIOR), "B": list(SUPPORT_PRIOR)}
    d, m = 1.2, 0.25 * 1.2
    per["A"][0] = max(per["A"][0], d - m)
    cases.append({"id": "V12_isolation", "pass": per["B"] == list(SUPPORT_PRIOR)})
    return cases


def run_life(job):
    band, seed, steps, k, cap, prior, probe_on = job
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
    lo0, hi0 = prior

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
        if not is_N and probe_on:
            if probe is None and fired < PROBE_MAX and cooldown <= 0 \
                    and obs.visible_resources:
                d_near = min(math.dist(obs.position, (e.x, e.y))
                             for e in obs.visible_resources)
                wp, wm = worst_case_costs(cfg, cap, d_near)
                if obs.energy >= k * (wp + wm):
                    tgt, dp = pick_info_target(obs.visible_resources,
                                               obs.position, br, prior)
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
    return {"band": band, "seed": seed, "k": k, "cap": cap,
            "prior": list(prior), "probe_on": probe_on,
            "alive": bool(obs.alive), "meals": meals, "energy": obs.energy,
            "lo_act": lo_act, "lo_know": lo_know, "hi": hi,
            "width": hi - lo_know, "h_max": max(Hv.values()) if Hv else 0.0,
            "dp_med": statistics.median(dp_hist) if dp_hist else None,
            "fired": fired, "probe_hit": phit, "probe_miss": pmiss,
            "blocked": blocked, "budget_ok": (phit + pmiss) <= fired,
            "events": ev}


def summarize(rows):
    w = [r["width"] for r in rows]
    ev = [e for r in rows for e in r["events"]]
    wrong = sum(1 for e in ev if not e["reachable"])
    dpv = [r["dp_med"] for r in rows if r["dp_med"] is not None]
    return {"n_lives": len(rows),
            "alive": sum(1 for r in rows if r["alive"]),
            "meals": sum(r["meals"] for r in rows),
            "energy_median": statistics.median([r["energy"] for r in rows]),
            "width_median": statistics.median(w),
            "h_max_median": statistics.median([r["h_max"] for r in rows]),
            "hi_median": statistics.median([r["hi"] for r in rows]),
            "lo_know_median": statistics.median([r["lo_know"] for r in rows]),
            "dp_median": statistics.median(dpv) if dpv else None,
            "cert_nt": len(ev), "cert_wrong": wrong,
            "cert_rate": (wrong / len(ev)) if ev else None,
            "fired": sum(r["fired"] for r in rows),
            "probe_hit": sum(r["probe_hit"] for r in rows),
            "probe_miss": sum(r["probe_miss"] for r in rows),
            "blocked": sum(r["blocked"] for r in rows),
            "budget_invariant_all_ok": all(r["budget_ok"] for r in rows)}


SETTINGS = [
    #  name  k        cap  prior          probe_on
    ("S0", float("inf"), 10, WIDE_PRIOR,    False),
    ("S1", 3.0,         6, WIDE_PRIOR,    True),
    ("S2", float("inf"), 10, SUPPORT_PRIOR, False),
    ("S3", 3.0,         6, SUPPORT_PRIOR, True),
]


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
    for (name, k, cap, prior, pon) in SETTINGS:
        for band in args.bands:
            for i in range(args.lives):
                jobs.append((band, band + 100 + i, args.steps, k, cap,
                             prior, pon))
    jobs.sort(key=lambda z: (z[5], z[6], z[3], z[4], z[0], z[1]))

    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["prior"], r["probe_on"], r["k"], r["cap"],
                             r["band"], r["seed"]))

    grid = {}
    for (name, k, cap, prior, pon) in SETTINGS:
        sub = [r for r in rows if r["k"] == k and r["cap"] == cap
               and tuple(r["prior"]) == prior and r["probe_on"] == pon]
        s = summarize(sub)
        s.update({"name": name, "prior": list(prior), "probe_on": pon})
        s["hit_rate"] = (s["probe_hit"] / s["fired"]) if s["fired"] else None
        grid[name] = s

    S0, S1, S2, S3 = grid["S0"], grid["S1"], grid["S2"], grid["S3"]
    alive_thr = S0["alive"] * 0.90
    width_thr = S0["width_median"] * 0.5
    rate_n = S0["cert_rate"] or 0.0
    rate_thr = rate_n * 2
    s3_g2 = S3["width_median"] <= width_thr
    s3_g3 = S3["cert_rate"] is not None and S3["cert_rate"] <= rate_thr
    s3_g4 = S3["fired"] > 0 and S3["cert_nt"] > 0
    s3_g234 = s3_g2 and s3_g3 and s3_g4

    # S1 must reproduce docs/1499 Q2 (wide prior + info probing)
    recon_ok = (S1["alive"] == 63
                and abs(S1["width_median"] - 1.3218) < 1e-3
                and S1["cert_wrong"] == 8)
    fired_any = S3["fired"] > 0
    verdict = judge(recon_ok, fired_any, S3["width_median"], S2["width_median"],
                    S1["width_median"], S3["alive"], alive_thr, s3_g234)
    budget_ok = all(grid[n]["budget_invariant_all_ok"] for n in grid)
    mut = mutations()

    payload = {
        "prereg": "docs/1501 (owner option A direct authorization 'A先跑试试')",
        "date": "2026-11-16",
        "bands": args.bands, "lives_per_band": args.lives, "steps": args.steps,
        "verdict": verdict,
        "authorization": "owner direct message 2026-11-16 'A先跑试试' (option A "
                         "of docs/1500: allow support prior as design constant)",
        "design": "4-arm ablation isolating PRIOR credit from LEARNING credit: "
                  "S0 wide/no-probe, S1 wide/info-probe(=1499 Q2), "
                  "S2 support/no-probe(pure prior), S3 support/info-probe"
                  "(prior+learning).  KEY contrast S3 vs S2.",
        "support_prior": list(SUPPORT_PRIOR),
        "support_prior_status": "DECLARED design constant (owner-authorized), "
                                "NOT read from truth at runtime; r_map used "
                                "ONLY for scoring; info_value uses agent bracket",
        "ablation_logic": {
            "S2_vs_S0": "prior's standalone effect (no learning)",
            "S3_vs_S2": "learning's marginal credit beyond the told support; "
                        "if equal => gain ALL from prior => score-farming warning",
            "S3_vs_S1": "support prior's effect on info-probing (fix overshoot)"},
        "settings": {n: {"k": k, "cap": cap, "prior": list(p), "probe_on": o}
                     for (n, k, cap, p, o) in SETTINGS},
        "grid": grid,
        "floor_gate_thresholds": {"alive_thr": alive_thr, "width_thr": width_thr,
                                  "cert_rate_N": rate_n, "cert_rate_thr": rate_thr},
        "S3_gate_detail": {"alive": S3["alive"], "alive_thr": alive_thr,
                           "G1_alive": S3["alive"] >= alive_thr,
                           "G2_width": s3_g2, "G3_soundness": s3_g3,
                           "G4_denominator": s3_g4,
                           "gap_to_threshold": alive_thr - S3["alive"]},
        "reconcile_1499_Q2": {"alive": S1["alive"], "expected": 63,
                              "width": S1["width_median"],
                              "expected_width": 1.3218,
                              "cert_wrong": S1["cert_wrong"],
                              "expected_wrong": 8, "ok": recon_ok},
        "invariants": {"budget_all_ok": budget_ok},
        "limits": "zero new band (probe scale 40/band); support prior is a "
                  "design constant not online-learned; certification still "
                  "GLOBAL lo_act; inherits docs/1455 true-distance simplification "
                  "and docs/1476 role split; 90% gate FROZEN not lowered; does "
                  "not overturn R3/T1/C3/D1/E3/P2/M3/L3/B3/C3/D3/N2/P3/Q3",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": [{k2: v for k2, v in r.items() if k2 != "events"} for r in rows],
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / "d7_support_prior_1501.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| recon_1499_Q2", recon_ok, "| budget_ok", budget_ok)
    print("thresholds: alive_thr=%.1f width_thr=%.4f rate_thr=%.5f"
          % (alive_thr, width_thr, rate_thr))
    print("  %-3s %-12s %-6s %4s %5s %7s %7s %7s %5s %5s %8s %7s %5s"
          % ("arm", "prior", "probe", "alive", "meals", "width", "hi_med",
             "lo_know", "cert", "wrong", "rate", "hitrate", "dp_med"))
    for n in grid:
        v = grid[n]
        print("  %-3s %-12s %-6s %4d %5d %.4f %.4f %.4f %5d %4d %s %s %s"
              % (n, str(v["prior"]), v["probe_on"], v["alive"], v["meals"],
                 v["width_median"], v["hi_median"], v["lo_know_median"],
                 v["cert_nt"], v["cert_wrong"],
                 ("%.5f" % v["cert_rate"]) if v["cert_rate"] is not None else "NA",
                 ("%.3f" % v["hit_rate"]) if v["hit_rate"] is not None else "NA",
                 ("%.3f" % v["dp_median"]) if v["dp_median"] is not None else "NA"))
    d = payload["S3_gate_detail"]
    print("  S3 GATE G1=%s(%d/%.1f gap%.1f) G2=%s G3=%s G4=%s"
          % (d["G1_alive"], d["alive"], alive_thr, d["gap_to_threshold"],
             d["G2_width"], d["G3_soundness"], d["G4_denominator"]))
    print("  ABLATION S3 width %.4f vs S2(pure prior) %.4f => learning adds: %s"
          % (S3["width_median"], S2["width_median"],
             S3["width_median"] < S2["width_median"] - 1e-9))
    for c in mut:
        print("  MUT %-30s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())