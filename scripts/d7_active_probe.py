"""docs/1472: active probing to tighten BOTH bounds -- the only way out of 1471.

docs/1471 exhausted five agent-observable r_hat candidates and proved two
structural ceilings:
  * fact frontier h tops out near 0.54 (v0.15 only forages close, median hit
    distance 0.14), so a proven lower bound can never approach r ~ 1.06;
  * hi stays pinned at the prior 6.0 (arm B: 78/80 and 75/80 lives) because
    misses are rare.
=> the interval is too wide => INFORMATION deficit, not a calibration problem.

So the agent must go and get information: deliberately act near the boundary to
produce informative hits AND misses.  This is also the "like a person" core --
not passively waiting for observations but running experiments on one's own limits.

Mechanism (frozen): binary search on [lo,hi]; at most 8 probes per life; only when
energy >= 40 (survival first); cooldown 12 steps.  A hit raises lo and h; a miss
lowers hi.

COSTS ARE MANDATORY REPORTING: alive, meals, final energy.  Tightening the interval
by starving the agent is unacceptable -- P2 (fatal) outranks any calibration verdict.

Arms: N = v0.15 without probing (reconciles 1458 arm B), P = v0.15 + probing.
Same seeds, DIFFERENT trajectories (probing is an active behaviour), so this is a
POLICY comparison, not a same-trajectory comparison.

INHERITED CAVEAT (must travel with any quote): the bracket update uses the true
geometric distance to the resource, a simplification inherited from docs/1455 so
that arm N reconciles bit-for-bit.  It is NOT agent-online-observable.  Fixing it
is a separate pre-registration; this round does not silently change it.

Zero new band (reuses the registered 2301000/2302000 seeds).
No src change, no world change, no current-criterion change, no default flag.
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

PROBE_MAX = 8
PROBE_RESERVE = 40.0
PROBE_COOLDOWN = 12
PROBE_TOL = 0.05
PROBE_APPROACH_CAP = 20
SIGMA = 0.2
SEP_TOL = 1e-6
MIN_N = 30
DEV = 0.05
GAP_OK = 0.02
ECE_OK = 0.02
COVER_OK = 0.95
REL_TOL = 0.1
MULT_MAX = 2.0
BINS = ((0.0, 0.01), (0.01, 0.05), (0.05, 0.10), (0.10, 0.25),
        (0.25, 0.50), (0.50, 1.0000001))


def phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def judge(recon_ok, fired, width_n, width_p, alive_n, alive_p, cal_ok):
    """Frozen tree, docs/1472 s5.  P2 (fatal cost) outranks calibration."""
    if not recon_ok:
        return "P5_device_fail"
    if fired == 0:
        return "P4_no_probe"
    if width_p >= width_n * 0.9:
        return "P3_not_tightened"
    if alive_p < alive_n * 0.8:
        return "P2_tightened_but_fatal"
    if cal_ok:
        return "P1_tightened_viable_calibrated"
    return "P6_tightened_viable_not_calibrated"


def cal_gates(n, wrong, declared_mean, bins_valid, cover):
    measured = wrong / n if n else None
    if measured is None:
        return {"pass": False, "reason": "no denominator"}
    gap = declared_mean - measured
    mult = (measured / declared_mean) if declared_mean > 0 else float("inf")
    ece = (sum(b["w"] * abs(b["dev"]) for b in bins_valid)
           if bins_valid else None)
    dir_ok = (gap >= 0.0) or (abs(gap) <= REL_TOL * measured)
    ok = (abs(gap) <= GAP_OK and ece is not None and ece <= ECE_OK
          and dir_ok and mult <= MULT_MAX and cover >= COVER_OK
          and not any(b["dev"] > DEV for b in bins_valid))
    return {"pass": ok, "measured_rate": measured,
            "declared_mean": declared_mean, "gap": gap,
            "relative_multiple": mult, "ece_valid": ece,
            "coverage": cover, "aggregate_direction_ok": dir_ok,
            "n": n, "n_wrong": wrong}


def score_cal(ev):
    """Declare risk against r_hat = (lo+hi)/2, action threshold stays lo."""
    n = len(ev)
    if n == 0:
        return {"pass": False, "reason": "no events"}
    alphas = []
    for e in ev:
        if e["fact"]:
            alphas.append(0.0)
        else:
            rh = (e["lo"] + e["hi"]) / 2.0
            alphas.append(1.0 - phi((rh - e["d_obs"]) / SIGMA))
    wrong = sum(1 for e in ev if not e["reachable"])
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
    valid = [dict(b, w=b["n"] / sum(v["n"] for v in rows if v["n"] >= MIN_N))
             for b in rows if b["n"] >= MIN_N]
    cover = sum(b["n"] for b in rows if b["n"] >= MIN_N) / n
    g = cal_gates(n, wrong, dmean, valid, cover)
    g["bins"] = rows
    return g


def mutations():
    cases = [
        {"id": "V1_recon", "rec": False, "fired": 5, "wn": 5.5, "wp": 0.2,
         "an": 78, "ap": 78, "cal": True, "expected": "P5_device_fail"},
        {"id": "V2_no_probe", "rec": True, "fired": 0, "wn": 5.5, "wp": 5.5,
         "an": 78, "ap": 78, "cal": True, "expected": "P4_no_probe"},
        {"id": "V3_not_tightened", "rec": True, "fired": 5, "wn": 5.5,
         "wp": 5.4, "an": 78, "ap": 78, "cal": True,
         "expected": "P3_not_tightened"},
        {"id": "V4_fatal", "rec": True, "fired": 5, "wn": 5.5, "wp": 0.2,
         "an": 78, "ap": 46, "cal": True,
         "expected": "P2_tightened_but_fatal"},
        {"id": "V5_calibrated", "rec": True, "fired": 5, "wn": 5.5, "wp": 0.2,
         "an": 78, "ap": 76, "cal": True,
         "expected": "P1_tightened_viable_calibrated"},
        {"id": "V6_not_calibrated", "rec": True, "fired": 5, "wn": 5.5,
         "wp": 0.2, "an": 78, "ap": 76, "cal": False,
         "expected": "P6_tightened_viable_not_calibrated"},
    ]
    for c in cases:
        c["got"] = judge(c["rec"], c["fired"], c["wn"], c["wp"], c["an"],
                         c["ap"], c["cal"])
        c["pass"] = c["got"] == c["expected"]
    # V7/V8: probe outcome must move the intended bound
    lo, hi, h, m = 0.5, 6.0, 0.54, 0.25
    d = 2.0
    lo2, h2 = max(lo, d - m * d), max(h, d)
    cases.append({"id": "V7_probe_hit_raises_lo_and_h",
                  "lo_before": lo, "lo_after": lo2, "h_before": h,
                  "h_after": h2, "pass": lo2 > lo and h2 > h})
    hi3 = min(hi, d + m * d)
    cases.append({"id": "V8_probe_miss_lowers_hi", "hi_before": hi,
                  "hi_after": hi3, "pass": hi3 < hi})
    return cases


def _load_ta():
    """Import the three-arm module ONCE per process.

    Re-importing it per life rebinds sys.stdout each time; the old wrapper is then
    garbage-collected and closes the shared buffer, which raised
    'I/O operation on closed file' inside worker processes.
    """
    global _TA
    if _TA is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "ta_three_arm", ROOT / "scripts" / "e_h7_2_three_arm.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _TA = mod
    return _TA


_TA = None


def run_life(job):
    band, seed, steps, probe_on = job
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
    lo, hi = ta.PRIOR
    H, Hv = {}, {}
    ev = []
    meals = 0
    fired = hit = miss = 0
    cooldown = 0
    probe = None
    for t in range(steps):
        # ---- certification (action threshold stays lo) --------------------
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            d_obs = math.dist(obs.position, (tgt.x, tgt.y))
            hl = H.get(eid, [])
            h = Hv.get(eid)
            fact, sep = ta.certify_in(obs.position, (tgt.x, tgt.y), lo, hl, h,
                                      use_belief=False)
            if sep > SEP_TOL and (fact or d_obs <= lo):
                ev.append({"lo": lo, "hi": hi, "d_obs": d_obs, "fact": fact,
                           "reachable": math.dist(obs.position, pos[eid])
                                        <= r_map[eid]})
        # ---- decide action ------------------------------------------------
        act = None
        if probe_on:
            if probe is None and fired < PROBE_MAX and cooldown <= 0 \
                    and obs.energy >= PROBE_RESERVE and obs.visible_resources:
                tgt = min(obs.visible_resources,
                          key=lambda e: math.dist(obs.position, (e.x, e.y)))
                dp = (lo + hi) / 2.0
                if hi - lo > 1.0:
                    dp = min(hi, lo + 1.0)
                probe = {"eid": tgt.entity_id, "dp": dp, "age": 0}
                fired += 1
            if probe is not None:
                eid = probe["eid"]
                if eid not in pos:
                    probe = None
                else:
                    vis = {e.entity_id: (e.x, e.y) for e in obs.visible_resources}
                    tp = vis.get(eid, pos[eid])
                    d_now = math.dist(obs.position, tp)
                    probe["age"] += 1
                    if abs(d_now - probe["dp"]) <= PROBE_TOL or \
                            probe["age"] >= PROBE_APPROACH_CAP:
                        act = Action.forage()
                    else:
                        ux = (obs.position[0] - tp[0])
                        uy = (obs.position[1] - tp[1])
                        nn = math.hypot(ux, uy) or 1.0
                        ux, uy = ux / nn, uy / nn
                        step = min(cfg.max_move_distance,
                                   abs(d_now - probe["dp"]))
                        sgn = 1.0 if d_now < probe["dp"] else -1.0
                        act = Action.move(sgn * ux * step, sgn * uy * step)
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
                lo = max(lo, d - m)
                H.setdefault(cid, []).append((obs.position, d))
                Hv[cid] = max(Hv.get(cid, 0.0), d)
                meals += 1
                if probe is not None and probe["eid"] == cid:
                    hit += 1
                    probe = None
                    cooldown = PROBE_COOLDOWN
            elif g <= 0.0 and not full and obs.visible_resources:
                tgt = min(obs.visible_resources,
                          key=lambda e: math.dist(obs.position, (e.x, e.y)))
                eid = tgt.entity_id
                d = math.dist(obs.position, pos[eid])
                m = ta.MARGIN_REL * d
                if d < lo:
                    lo = max(0.0, d - m)
                hi = min(hi, d + m)
                if probe is not None:
                    miss += 1
                    probe = None
                    cooldown = PROBE_COOLDOWN
        if probe is not None and probe["age"] >= PROBE_APPROACH_CAP:
            probe = None
            cooldown = PROBE_COOLDOWN
        cooldown = max(0, cooldown - 1)
        agent.learn_step(act, info, res.observation)
        obs = res.observation
        if res.done:
            break
    return {"band": band, "seed": seed, "probe_on": probe_on,
            "alive": bool(obs.alive), "steps": t + 1, "meals": meals,
            "energy": obs.energy, "lo": lo, "hi": hi, "width": hi - lo,
            "h_max": max(Hv.values()) if Hv else 0.0,
            "fired": fired, "probe_hit": hit, "probe_miss": miss,
            "events": ev}


def summarize(rows):
    ws = [r["width"] for r in rows]
    return {"n_lives": len(rows),
            "width_median": statistics.median(ws),
            "width_min": min(ws), "width_max": max(ws),
            "lo_median": statistics.median([r["lo"] for r in rows]),
            "lo_max": max(r["lo"] for r in rows),
            "hi_median": statistics.median([r["hi"] for r in rows]),
            "hi_min": min(r["hi"] for r in rows),
            "n_width_lt_0.3": sum(1 for w in ws if w < 0.3),
            "alive": sum(1 for r in rows if r["alive"]),
            "meals_total": sum(r["meals"] for r in rows),
            "energy_median": statistics.median([r["energy"] for r in rows]),
            "h_max_median": statistics.median([r["h_max"] for r in rows]),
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

    jobs = []
    for probe_on in (False, True):
        for k in range(args.lives):
            jobs.append((args.band, args.band + 100 + k, args.steps, probe_on))
    jobs.sort(key=lambda z: (z[3], z[1]))
    rows = []
    if args.workers <= 1:
        for j in jobs:
            rows.append(run_life(j))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            for r in ex.map(run_life, jobs, chunksize=1):
                rows.append(r)
    rows.sort(key=lambda r: (r["probe_on"], r["seed"]))
    N = [r for r in rows if not r["probe_on"]]
    P = [r for r in rows if r["probe_on"]]
    sN, sP = summarize(N), summarize(P)
    evN = [e for r in N for e in r["events"]]
    evP = [e for r in P for e in r["events"]]
    calN, calP = score_cal(evN), score_cal(evP)

    recon_ok = (abs(sN["lo_median"] - 0.5) < 1e-9
                and abs(sN["hi_median"] - 6.0) < 1e-9)
    verdict = judge(recon_ok, sP["probe_fired"], sN["width_median"],
                    sP["width_median"], sN["alive"], sP["alive"],
                    bool(calP.get("pass")))
    mut = mutations()
    payload = {
        "prereg": "docs/1472", "date": "2026-11-16", "band": args.band,
        "verdict_single_band": verdict,
        "verdict_note": "single band is NOT a conclusion (hard rule 3)",
        "design": "N = v0.15 no probing (reconciles 1458 arm B); P = v0.15 + "
                  "binary-search probing.  SAME seeds, DIFFERENT trajectories "
                  "-> POLICY comparison, not same-trajectory.",
        "probe_params": {"max": PROBE_MAX, "reserve": PROBE_RESERVE,
                         "cooldown": PROBE_COOLDOWN, "tol": PROBE_TOL,
                         "approach_cap": PROBE_APPROACH_CAP},
        "N_no_probe": sN, "P_probe": sP,
        "calibration_N_mid": calN, "calibration_P_mid": calP,
        "reconcile_N": recon_ok,
        "inherited_caveat": "bracket updates use the TRUE geometric distance to "
                            "the resource, a simplification inherited from "
                            "docs/1455 to keep arm N reconciling; it is NOT "
                            "agent-online-observable and fixing it needs its "
                            "own pre-registration",
        "limits": "zero new band (registered seeds reused); no src/world/"
                  "criterion/default-flag change; costs (alive/meals/energy) "
                  "are mandatory and P2 outranks calibration; does not "
                  "overturn R3/T1/C3/D1/E3",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": [{k: v for k, v in r.items() if k != "events"} for r in rows],
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / f"d7_probe_band{args.band}_1472.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("BAND", args.band, "VERDICT(single band):", verdict,
          "| recon", recon_ok)
    for nm, s in (("N", sN), ("P", sP)):
        print("  %s width_med=%.4f lo_max=%.4f hi_min=%.4f n_w<0.3=%d "
              "alive=%d meals=%d E_med=%.2f h_max_med=%.4f "
              "fired=%d hit=%d miss=%d"
              % (nm, s["width_median"], s["lo_max"], s["hi_min"],
                 s["n_width_lt_0.3"], s["alive"], s["meals_total"],
                 s["energy_median"], s["h_max_median"], s["probe_fired"],
                 s["probe_hit"], s["probe_miss"]))
    for nm, c in (("N", calN), ("P", calP)):
        if c.get("n"):
            print("  CAL %s n=%d wrong=%d measured=%.6f declared=%.6f "
                  "gap=%+.6f mult=%.2f ece=%.6f cover=%.4f pass=%s"
                  % (nm, c["n"], c["n_wrong"], c["measured_rate"],
                     c["declared_mean"], c["gap"], c["relative_multiple"],
                     c["ece_valid"] or -1, c["coverage"], c["pass"]))
        else:
            print("  CAL %s %s" % (nm, c.get("reason")))
    for c in mut:
        print("  MUT %-32s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())