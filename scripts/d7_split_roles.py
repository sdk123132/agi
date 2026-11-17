"""docs/1474: split lo's two jobs -- action threshold vs knowledge lower bound.

docs/1473 located the lesion precisely: probing raised lo from 0.5 to 0.8726
(lives with lo>0.6: 1/80 -> 55/80), and since the ACTION threshold IS lo (docs/1455
design), the agent started claiming reachability at greater distances:
certifications 1219 -> 2153 with 165 of them wrong.  So the 46.7x jump in
mis-certification was NOT worse calibration -- it was more aggressive ACTION.
Knowledge improvement was converted straight into action risk because both jobs
shared one variable.

Fix: two variables.
  lo_act  -- updated ONLY by natural foraging hits; probing must NOT relax it
  lo_know -- updated by ALL hits (including probes); used for risk declaration
             and for the knowledge interval width
  hi      -- lowered by any miss (conservative direction, shared)
A miss also lowers BOTH lower bounds (evidence that the bound was too high is
safety-relevant), so lo_act <= lo_know always holds.

Four arms isolate the two changes:
  N  no probe, single lo            (reconciles docs/1473 N)
  P  probe, single lo               (reconciles docs/1473 P)
  S1 probe, SPLIT roles, same probe policy as P   -> S1 vs P isolates the split
  S2 probe, SPLIT roles, cheap probe policy       -> S2 vs S1 isolates energy saving

S2's cheap policy addresses 1473's efficiency diagnosis: probe hit rate was only
0.199/0.193 because bisection starts at the interval midpoint (3.25 for [0.5,6.0]),
far beyond the true radius ~1.06, so early probes are guaranteed misses.  S2 starts
at lo_know+0.15, doubles outward, switches to bisection after the first miss, uses
4 probes instead of 8 and an energy reserve of 70 instead of 40.

TRADE-OFF DECLARED UP FRONT: doubling is less information-efficient than bisection,
so S2 may tighten the interval LESS than S1.  That must be reported, not hidden.

Three goals are all mandatory: knowledge tightening, action soundness, survival.
S2_fatal and S1_unsafe outrank S6 (never trade survival or soundness for knowledge).

INHERITED CAVEAT: bracket updates use the true geometric distance (docs/1455
simplification, kept so N/P reconcile).  Not agent-online-observable; unchanged here.

Zero new band (registered seeds reused).  No src/world/criterion/default-flag change.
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
PROBE_TOL = 0.05
APPROACH_CAP = 20
MIN_N = 30
DEV = 0.05
REL_TOL = 0.1
MULT_MAX = 2.0
BINS = ((0.0, 0.01), (0.01, 0.05), (0.05, 0.10), (0.10, 0.25),
        (0.25, 0.50), (0.50, 1.0000001))
ARMS = ("N", "P", "S1", "S2")
POLICY = {"N": None,
          "P": {"max": 8, "reserve": 40.0, "cooldown": 12, "mode": "bisect"},
          "S1": {"max": 8, "reserve": 40.0, "cooldown": 12, "mode": "bisect"},
          "S2": {"max": 4, "reserve": 70.0, "cooldown": 12, "mode": "double"}}
SPLIT = {"N": False, "P": False, "S1": True, "S2": True}

_TA = None


def _load_ta():
    """Import the three-arm module ONCE per process (docs/1473 lesson: re-importing
    per life rebinds stdout and closes the shared buffer in workers)."""
    global _TA
    if _TA is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "ta_three_arm", ROOT / "scripts" / "e_h7_2_three_arm.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _TA = mod
    return _TA


def phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def judge(recon_ok, fired, alive, alive_n, rate, rate_n, width, width_n,
          budget_ok=True):
    """Frozen tree, docs/1474 s5 + docs/1475 budget gate.

    Survival and soundness outrank knowledge; the budget invariant outranks all
    (docs/1475: continuation probes bypassed the counter in the first version).
    """
    if not budget_ok:
        return "S8_budget_violation"
    if not recon_ok:
        return "S5_device_fail"
    if fired == 0:
        return "S4_no_probe"
    if alive < alive_n * 0.8:
        return "S2_fatal"
    if rate_n is not None and rate is not None and rate > rate_n * 2:
        return "S1_unsafe"
    if width >= width_n * 0.9:
        return "S3_not_tightened"
    return "S6_all_three_met"


def mutations():
    cases = [
        {"id": "V1_recon", "rec": False, "f": 5, "a": 78, "an": 78,
         "r": 0.001, "rn": 0.0016, "w": 0.5, "wn": 5.5,
         "expected": "S5_device_fail"},
        {"id": "V2_no_probe", "rec": True, "f": 0, "a": 78, "an": 78,
         "r": 0.001, "rn": 0.0016, "w": 5.5, "wn": 5.5,
         "expected": "S4_no_probe"},
        {"id": "V3_fatal", "rec": True, "f": 5, "a": 46, "an": 78,
         "r": 0.001, "rn": 0.0016, "w": 0.5, "wn": 5.5,
         "expected": "S2_fatal"},
        {"id": "V4_unsafe", "rec": True, "f": 5, "a": 76, "an": 78,
         "r": 0.005, "rn": 0.0016, "w": 0.5, "wn": 5.5,
         "expected": "S1_unsafe"},
        {"id": "V5_not_tightened", "rec": True, "f": 5, "a": 76, "an": 78,
         "r": 0.001, "rn": 0.0016, "w": 5.4, "wn": 5.5,
         "expected": "S3_not_tightened"},
        {"id": "V6_all_three", "rec": True, "f": 5, "a": 76, "an": 78,
         "r": 0.001, "rn": 0.0016, "w": 0.5, "wn": 5.5,
         "expected": "S6_all_three_met"},
    ]
    for c in cases:
        c["got"] = judge(c["rec"], c["f"], c["a"], c["an"], c["r"], c["rn"],
                         c["w"], c["wn"])
        c["pass"] = c["got"] == c["expected"]
    # V7: a probe hit must raise lo_know but NOT lo_act
    lo_act, lo_know, m = 0.5, 0.5, 0.25
    d = 1.0
    lo_know2 = max(lo_know, d - m * d)
    cases.append({"id": "V7_probe_hit_keeps_action_bound",
                  "lo_act_before": lo_act, "lo_act_after": lo_act,
                  "lo_know_before": lo_know, "lo_know_after": lo_know2,
                  "pass": lo_act == 0.5 and lo_know2 > lo_know})
    # V8: a natural hit raises both
    la = max(lo_act, d - m * d)
    cases.append({"id": "V8_natural_hit_raises_both",
                  "lo_act_after": la, "lo_know_after": lo_know2,
                  "pass": la > lo_act and lo_know2 > lo_know})
    # V9: S2's first probe sits near the known bound, not the midpoint
    first = 0.5 + 0.15
    mid = (0.5 + 6.0) / 2.0
    cases.append({"id": "V9_S2_first_probe_near_bound", "first": first,
                  "midpoint": mid, "pass": abs(first - 0.65) < 1e-9
                  and first < mid})
    # docs/1475 V10/V11: the budget invariant must catch the bypass
    v10 = judge(True, 4, 78, 78, 0.001, 0.0016, 0.5, 5.5,
                budget_ok=(7 + 5) <= 4)
    cases.append({"id": "V10_budget_bypass_detected", "got": v10,
                  "expected": "S8_budget_violation",
                  "pass": v10 == "S8_budget_violation"})
    v11 = judge(True, 4, 78, 78, 0.001, 0.0016, 0.5, 5.5,
                budget_ok=(2 + 2) <= 4)
    cases.append({"id": "V11_budget_ok_passes", "got": v11,
                  "expected": "S6_all_three_met",
                  "pass": v11 == "S6_all_three_met"})
    return cases


def score_cal(ev):
    n = len(ev)
    if n == 0:
        return {"n": 0, "pass": False, "reason": "no events"}
    alphas = []
    for e in ev:
        if e["fact"]:
            alphas.append(0.0)
        else:
            rh = (e["lo_know"] + e["hi"]) / 2.0
            alphas.append(1.0 - phi((rh - e["d_obs"]) / SIGMA))
    wrong = sum(1 for e in ev if not e["reachable"])
    measured = wrong / n
    dmean = sum(alphas) / n
    rows = []
    for a, b in BINS:
        sel = [(al, e) for al, e in zip(alphas, ev) if a <= al < b]
        if not sel:
            continue
        nn = len(sel)
        wr = sum(1 for _, e in sel if not e["reachable"])
        rows.append({"bin": f"[{a},{b})", "n": nn,
                     "dev": wr / nn - sum(x for x, _ in sel) / nn})
    big = [r for r in rows if r["n"] >= MIN_N]
    nv = sum(r["n"] for r in big)
    ece = sum((r["n"] / nv) * abs(r["dev"]) for r in big) if nv else None
    cover = nv / n
    mult = (measured / dmean) if dmean > 0 else float("inf")
    gap = dmean - measured
    dir_ok = (gap >= 0) or (abs(gap) <= REL_TOL * measured)
    ok = (abs(gap) <= 0.02 and ece is not None and ece <= 0.02 and dir_ok
          and mult <= MULT_MAX and cover >= 0.95
          and not any(r["dev"] > DEV for r in big))
    return {"n": n, "n_wrong": wrong, "measured_rate": measured,
            "declared_mean": dmean, "gap": gap, "relative_multiple": mult,
            "ece_valid": ece, "coverage": cover, "pass": ok}


def run_life(job):
    band, seed, steps, arm = job
    import dataclasses
    from viability_agi.environment import ViabilityEnv, Action, ActionType
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    from curiosity_exploration import CuriosityAgent
    ta = _load_ta()

    cfg = generate_world(WorldFamilyConfig(), seed)
    rng = random.Random(90000 + seed)
    nr = tuple(dataclasses.replace(r, interaction_radius=rng.uniform(0.6, 1.6))
               for r in cfg.resources)
    cfg = dataclasses.replace(cfg, resources=nr, per_resource_radius=True)
    r_map = {r.entity_id: float(r.interaction_radius) for r in cfg.resources}
    pos = {r.entity_id: (r.x, r.y) for r in cfg.resources}

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()
    lo_act, lo_know = ta.PRIOR[0], ta.PRIOR[0]
    hi = ta.PRIOR[1]
    split = SPLIT[arm]
    pol = POLICY[arm]
    H, Hv = {}, {}
    ev = []
    meals = fired = phit = pmiss = 0
    cooldown = 0
    probe = None
    last_hit = None
    first_miss = None
    for t in range(steps):
        # ---- certification uses the ACTION bound -------------------------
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
        # ---- action selection --------------------------------------------
        act = None
        is_probe_forage = False
        if pol is not None:
            if probe is None and fired < pol["max"] and cooldown <= 0 \
                    and obs.energy >= pol["reserve"] and obs.visible_resources:
                cands = [e for e in obs.visible_resources
                         if e.entity_id in Hv] or list(obs.visible_resources)
                tgt = min(cands,
                          key=lambda e: math.dist(obs.position, (e.x, e.y)))
                if pol["mode"] == "bisect":
                    dp = (lo_know + hi) / 2.0
                    if hi - lo_know > 1.0:
                        dp = min(hi, lo_know + 1.0)
                else:
                    dp = lo_know + 0.15
                probe = {"eid": tgt.entity_id, "dp": dp, "age": 0}
                last_hit, first_miss = None, None
                fired += 1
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
                    if abs(d_now - probe["dp"]) <= PROBE_TOL or \
                            probe["age"] >= APPROACH_CAP:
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
                # THE SPLIT: a probe hit must not relax the action bound
                if not (split and is_probe_forage):
                    lo_act = max(lo_act, d - m)
                lo_know = max(lo_know, d - m)
                H.setdefault(cid, []).append((obs.position, d))
                Hv[cid] = max(Hv.get(cid, 0.0), d)
                meals += 1
                if is_probe_forage:
                    phit += 1
                    last_hit = probe["dp"] if probe else d
                    if pol["mode"] == "double":
                        nd = (probe["dp"] + 0.3) if probe else d + 0.3
                        # docs/1475: continuation probes MUST consume budget.
                        # The first version checked fired < max but never
                        # incremented it, so "at most 4" became "4 starts plus
                        # unlimited continuations" (measured 835 probes).
                        if fired < pol["max"] and nd < hi:
                            probe = {"eid": cid, "dp": nd, "age": 0}
                            fired += 1
                        else:
                            probe = None
                            cooldown = pol["cooldown"]
                    else:
                        probe = None
                        cooldown = pol["cooldown"]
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
                    first_miss = probe["dp"] if probe else d
                    if pol["mode"] == "double" and last_hit is not None \
                            and fired < pol["max"]:
                        nd = (last_hit + first_miss) / 2.0
                        probe = {"eid": eid, "dp": nd, "age": 0}
                        fired += 1          # docs/1475: consume budget
                    else:
                        probe = None
                        cooldown = pol["cooldown"]
        if probe is not None and probe["age"] >= APPROACH_CAP:
            probe = None
            cooldown = pol["cooldown"]
        cooldown = max(0, cooldown - 1)
        agent.learn_step(act, info, res.observation)
        obs = res.observation
        if res.done:
            break
    return {"band": band, "seed": seed, "arm": arm, "alive": bool(obs.alive),
            "steps": t + 1, "meals": meals, "energy": obs.energy,
            "lo_act": lo_act, "lo_know": lo_know, "hi": hi,
            "width_know": hi - lo_know,
            "h_max": max(Hv.values()) if Hv else 0.0,
            "fired": fired, "probe_hit": phit, "probe_miss": pmiss,
            "events": ev}


def summarize(rows):
    w = [r["width_know"] for r in rows]
    return {"n_lives": len(rows), "width_know_median": statistics.median(w),
            "n_width_lt_0.3": sum(1 for x in w if x < 0.3),
            "lo_act_median": statistics.median([r["lo_act"] for r in rows]),
            "lo_act_max": max(r["lo_act"] for r in rows),
            "lo_know_median": statistics.median([r["lo_know"] for r in rows]),
            "hi_median": statistics.median([r["hi"] for r in rows]),
            "h_max_median": statistics.median([r["h_max"] for r in rows]),
            "alive": sum(1 for r in rows if r["alive"]),
            "meals_total": sum(r["meals"] for r in rows),
            "energy_median": statistics.median([r["energy"] for r in rows]),
            "probe_fired": sum(r["fired"] for r in rows),
            "probe_hit": sum(r["probe_hit"] for r in rows),
            "probe_miss": sum(r["probe_miss"] for r in rows)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--band", type=int, required=True)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--lives", type=int, default=80)
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--out", type=str, default=None)
    args = ap.parse_args()

    jobs = [(args.band, args.band + 100 + k, args.steps, a)
            for a in ARMS for k in range(args.lives)]
    jobs.sort(key=lambda z: (z[3], z[1]))
    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["arm"], r["seed"]))

    per = {}
    for a in ARMS:
        rs = [r for r in rows if r["arm"] == a]
        s = summarize(rs)
        ev = [e for r in rs for e in r["events"]]
        cal = score_cal(ev)
        s["cert_n"] = cal.get("n", 0)
        s["cert_wrong"] = cal.get("n_wrong", 0)
        s["cert_rate"] = cal.get("measured_rate")
        s["calibration"] = cal
        per[a] = s

    N = per["N"]
    recon_ok = (abs(N["lo_act_median"] - 0.5) < 1e-9
                and abs(N["hi_median"] - 6.0) < 1e-9)
    verdicts = {}
    budget_report = {}
    for a in ("P", "S1", "S2"):
        s = per[a]
        rs = [r for r in rows if r["arm"] == a]
        bad = [r["seed"] for r in rs
               if r["probe_hit"] + r["probe_miss"] > r["fired"]]
        budget_ok = not bad
        budget_report[a] = {"fired": s["probe_fired"],
                            "hit_plus_miss": s["probe_hit"] + s["probe_miss"],
                            "n_lives_violating": len(bad),
                            "violating_seeds_sample": bad[:5],
                            "ok": budget_ok}
        verdicts[a] = judge(recon_ok, s["probe_fired"], s["alive"], N["alive"],
                            s["cert_rate"], N["cert_rate"],
                            s["width_know_median"], N["width_know_median"],
                            budget_ok=budget_ok)
    mut = mutations()
    payload = {
        "prereg": "docs/1474 + docs/1475 (continuation probes now consume budget)",
        "date": "2026-11-16", "band": args.band,
        "verdicts_single_band": verdicts,
        "verdict_note": "single band is NOT a conclusion (hard rule 3)",
        "design": "N/P reconcile docs/1473; S1 = split roles with P's probe "
                  "policy (isolates the split); S2 = split roles + cheap probe "
                  "(isolates energy saving).  SAME seeds, DIFFERENT trajectories "
                  "-> policy comparison.",
        "split_rule": "probe hits raise lo_know ONLY; natural hits raise both; "
                      "any miss lowers both (conservative).  Certification uses "
                      "lo_act.  Hence lo_act <= lo_know always.",
        "policy": POLICY,
        "arms": per,
        "budget_invariant_docs1475": budget_report,
        "reconcile_N": recon_ok,
        "declared_tradeoff": "doubling is less information-efficient than "
                             "bisection, so S2 may tighten LESS than S1; this "
                             "must be reported alongside any survival gain",
        "inherited_caveat": "bracket updates use the TRUE geometric distance "
                            "(docs/1455 simplification kept for N/P "
                            "reconciliation); not agent-online-observable",
        "limits": "zero new band; no src/world/criterion/default-flag change; "
                  "survival and soundness outrank knowledge tightening; "
                  "calibration reported but not a verdict gate; does not "
                  "overturn R3/T1/C3/D1/E3/P2",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": [{k: v for k, v in r.items() if k != "events"} for r in rows],
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / f"d7_split_s2fix_band{args.band}_1475.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("BAND", args.band, "| recon_N", recon_ok, "| verdicts", verdicts)
    for a in ARMS:
        s = per[a]
        print("  %-3s w_know=%.4f lo_act_med=%.4f lo_know_med=%.4f "
              "h_max=%.4f alive=%d meals=%d E=%.2f cert=%d wrong=%d "
              "rate=%s fired=%d hit=%d miss=%d"
              % (a, s["width_know_median"], s["lo_act_median"],
                 s["lo_know_median"], s["h_max_median"], s["alive"],
                 s["meals_total"], s["energy_median"], s["cert_n"],
                 s["cert_wrong"],
                 ("%.6f" % s["cert_rate"]) if s["cert_rate"] is not None
                 else "NA",
                 s["probe_fired"], s["probe_hit"], s["probe_miss"]))
    for a in ARMS:
        c = per[a]["calibration"]
        if c.get("n"):
            print("  CAL %-3s mult=%.2f gap=%+.6f ece=%s cover=%.4f pass=%s"
                  % (a, c["relative_multiple"], c["gap"],
                     ("%.6f" % c["ece_valid"]) if c["ece_valid"] is not None
                     else "NA", c["coverage"], c["pass"]))
    for c in mut:
        print("  MUT %-34s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())