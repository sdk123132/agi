"""docs/1539: W2 prototype (GLM overnight continuation, mandate D-2026-11-16-03 s4).

First signal for the time-varying-radius world upgrade W2 (default-off flag
`per_resource_radius_timevarying` added to EnvironmentConfig in
src/viability_agi/environment.py, contract-tested in
tests/test_timevarying_radius.py).

DESIGN (docs/1539 s4, frozen): six arms x 40 lives on band 2351000
(seeds 2351100-2351139), 300 steps:
  N  (k=inf, mode none)      -- static learning baseline
  P1 (probe_max=2,k=5,cap=2, mode hi)   -- docs/1536-confirmed cheap-peek cell
  P2 (probe_max=8,k=3,cap=6, mode global) -- incumbent Q1
each in TWO worlds: static (W2 off) and W2 (regime=100 steps, domain
[0.6,1.6], regime seed = world seed).  Same seeds both worlds.

SCORING: certification events are scored against the CURRENT authoritative
radius `env.current_radii()` at the event's step (docs/1539 s2 point 5:
never recompute r(t) outside the env).  Regime-phase curve: unsound split
by early (t%100 < 20) vs late (>= 20) phases of each window -- descriptive
staleness signal, NOT a verdict.

GATES: G0 (in-script zero-drift anchor rerun on the old bands must equal
docs/1535 v2 anchor pooled: alive 68 / width 0.6821 / cert_wrong 16 /
fired 594; contract tests recorded separately in the results doc from the
pytest run), then G5/G1/G2/G4 frozen tree (predicates, mutually exclusive
per docs/1539 s4; H8-checked 3/3 including G1-G2 mutual exclusion).

Prototype scale only: single band, 40 lives -- NOT adoption evidence.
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

BAND = 2351000
LIVES = 40
STEPS = 300
REGIME_STEPS = 100
DOMAIN = (0.6, 1.6)

ARMS = [
    ("N", float("inf"), 10, 0, "none"),       # (name, k, cap, probe_max, mode)
    ("P1", 5.0, 2, 2, "hi"),
    ("P2", 3.0, 6, 8, "global"),
]
WORLDS = ("s", "w")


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


def pick_hi_target(cands, obs_pos, br, prior):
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


def worst_case_costs(cfg, cap, d_nearest):
    step = cfg.passive_energy_cost + cfg.move_energy_cost
    w_probe = cap * step + cfg.passive_energy_cost
    n_walk = math.ceil(d_nearest / cfg.max_move_distance) \
        if cfg.max_move_distance > 0 else 0
    w_meal = n_walk * step + cfg.passive_energy_cost
    return w_probe, w_meal


def run_life(job):
    arm, world, band, seed, steps, k, cap, probe_max, mode = job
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
    is_w2 = world == "w"
    if is_w2:
        cfg = dataclasses.replace(
            cfg, per_resource_radius_timevarying=True,
            radius_regime_steps=REGIME_STEPS,
            radius_regime_seed=seed,
            radius_regime_domain=DOMAIN)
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
                r_now = env.current_radii().get(eid)
                ev.append({"t": t,
                           "phase": "early" if (t % REGIME_STEPS) < 20 else "late",
                           "lo_know": lo_know, "hi": hi, "d_obs": d_obs,
                           "fact": fact,
                           "reachable": (r_now is not None
                                         and math.dist(obs.position, pos[eid])
                                         <= r_now)})
        act = None
        is_probe_forage = False
        if not is_N:
            if probe is None and fired < probe_max and cooldown <= 0 \
                    and obs.visible_resources:
                d_near = min(math.dist(obs.position, (e.x, e.y))
                             for e in obs.visible_resources)
                wp, wm = worst_case_costs(cfg, cap, d_near)
                if obs.energy >= k * (wp + wm):
                    if mode == "hi":
                        tgt, dp = pick_hi_target(obs.visible_resources,
                                                 obs.position, br, ta.PRIOR)
                    else:  # global (incumbent Q1)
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
    return {"arm": arm, "world": world, "band": band, "seed": seed,
            "alive": bool(obs.alive), "meals": meals, "energy": obs.energy,
            "lo_know": lo_know, "hi": hi, "width": hi - lo_know,
            "dp_med": statistics.median(dp_hist) if dp_hist else None,
            "fired": fired, "probe_hit": phit, "probe_miss": pmiss,
            "blocked": blocked,
            "budget_ok": (phit + pmiss) <= fired,
            "events": ev}


def summarize(rows):
    ev = [e for r in rows for e in r["events"]]
    wrong = sum(1 for e in ev if not e["reachable"])
    early = [e for e in ev if e["phase"] == "early"]
    late = [e for e in ev if e["phase"] == "late"]

    def rate(sub):
        return (sum(1 for e in sub if not e["reachable"]) / len(sub)) \
            if sub else None

    return {"n_lives": len(rows),
            "alive": sum(1 for r in rows if r["alive"]),
            "meals": sum(r["meals"] for r in rows),
            "width_median": statistics.median([r["width"] for r in rows]),
            "cert_nt": len(ev), "cert_wrong": wrong,
            "cert_rate": (wrong / len(ev)) if ev else None,
            "unsound_early": rate(early), "unsound_late": rate(late),
            "n_early": len(early), "n_late": len(late),
            "fired": sum(r["fired"] for r in rows),
            "probe_hit": sum(r["probe_hit"] for r in rows),
            "probe_miss": sum(r["probe_miss"] for r in rows),
            "blocked": sum(r["blocked"] for r in rows),
            "budget_invariant_all_ok": all(r["budget_ok"] for r in rows)}


def judge(anchor_ok, contract_ok, fired_any, s):
    """Frozen tree docs/1539 s4: G0 -> G5 -> G1 -> G2 -> G4 (predicates)."""
    if not anchor_ok or not contract_ok:
        return "G0_impl_fail"
    arms_w = {a: s.get((a, "w")) for a in ("N", "P1", "P2")}
    if all(v["cert_nt"] == 0 for v in arms_w.values()):
        return "G5_no_denominator"
    n, p1 = arms_w["N"], arms_w["P1"]
    if (p1["cert_rate"] is not None and n["cert_rate"] is not None
            and p1["cert_rate"] <= n["cert_rate"]
            and p1["width_median"] <= n["width_median"]
            and p1["alive"] >= 0.9 * n["alive"]):
        return "G1_tracker_wins"
    if ((p1["cert_rate"] is not None and n["cert_rate"] is not None
         and p1["cert_rate"] <= n["cert_rate"])
            or p1["width_median"] <= n["width_median"]):
        return "G2_partial_gain"
    return "G4_no_effect"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--contract-pass", type=int, default=0,
                    help="1 if the full pytest suite (incl. W2 contracts) "
                         "passed; recorded verbatim in the product")
    ap.add_argument("--out", type=str,
                    default=str(ROOT / "results" / "d7_w2_prototype_1539.json"))
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        ctypes.windll.kernel32.SetPriorityClass(
            ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass

    # ---- G0 in-script gate: anchor rerun on old bands (static world) -------
    anchor_jobs = []
    for band in (2301000, 2302000):
        for i in range(40):
            anchor_jobs.append(("Z", "s", band, band + 100 + i, STEPS,
                                3.0, 6, 8, "global"))
    anchor_rows = [run_life(j) for j in anchor_jobs]
    a = summarize(anchor_rows)
    anchor_ok = (a["alive"] == REF_Q1["alive"]
                 and abs(a["width_median"] - REF_Q1["width_median"]) < 1e-3
                 and a["cert_wrong"] == REF_Q1["cert_wrong"]
                 and a["fired"] == REF_Q1["fired"])

    # ---- prototype jobs -----------------------------------------------------
    jobs = []
    for (name, k, cap, pm, mode) in ARMS:
        for world in WORLDS:
            for i in range(LIVES):
                jobs.append((name, world, BAND, BAND + 100 + i, STEPS,
                             k, cap, pm, mode))
    jobs.sort(key=lambda z: (z[1], z[0], z[3]))

    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for r in ex.map(run_life, jobs, chunksize=2):
            rows.append(r)

    s = {}
    for (name, k, cap, pm, mode) in ARMS:
        for world in WORLDS:
            sub = [r for r in rows if r["arm"] == name and r["world"] == world]
            s[(name, world)] = summarize(sub)
    verdict = judge(anchor_ok, args.contract_pass == 1, True, s)
    mut = [
        {"id": "M7_determinism",
         "pass": json.dumps(run_life(jobs[0]), sort_keys=True)
                 == json.dumps(run_life(jobs[0]), sort_keys=True)},
        {"id": "M8_no_truth_recompute",
         "pass": ("* 1000003" not in __import__("inspect").getsource(run_life)
                  and "_maybe_shift"
                  not in __import__("inspect").getsource(run_life)
                  and "current_radii()" in __import__("inspect")
                  .getsource(run_life))},
        {"id": "M9_phase_denominators",
         "pass": all(s[key]["n_early"] > 0 or s[key]["n_late"] > 0
                     for key in s if key[1] == "w")},
        {"id": "M10_budget_invariant",
         "pass": all(s[key]["budget_invariant_all_ok"] for key in s)},
    ]
    mut_all = all(m["pass"] for m in mut)

    payload = {
        "prereg": "docs/1539 (W2 prototype, mandate D-2026-11-16-03 s4)",
        "date": "2026-11-17", "verdict": verdict,
        "design": "six arms (N/P1/P2 x static/W2) x 40 lives on band "
                  "2351000; scoring truth = env.current_radii() at event "
                  "time; regime=100 steps, domain (0.6,1.6), regime seed = "
                  "world seed",
        "contract_tests_pass": args.contract_pass == 1,
        "anchor_gate": {"readings": {kk: a[kk] for kk in
                                     ("alive", "width_median", "cert_wrong",
                                      "fired")},
                        "ref": REF_Q1, "ok": anchor_ok},
        "arms": {"%s|%s" % key: s[key] for key in sorted(s)},
        "limits": "prototype scale (single band, 40 lives, first signal "
                  "only); NOT adoption evidence; W2 is regime-switch radii "
                  "only (not layout switching / mechanism drift -- that is "
                  "the S2 line, docs/871/1028); wide-prior confound "
                  "declared in docs/1539 s7",
        "mutations": mut, "mutations_all_pass": mut_all,
        "rows": [{kk: v for kk, v in r.items() if kk != "events"}
                 for r in sorted(rows, key=lambda r: (r["world"], r["arm"],
                                                      r["seed"]))],
    }
    out = Path(args.out)
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")

    print("VERDICT:", verdict, "| anchor_ok", anchor_ok, "| contract_pass",
          args.contract_pass == 1, "| mut_all", mut_all)
    print("  %-6s %4s %5s %8s %8s %8s %8s %8s"
          % ("arm", "wrld", "alive", "width", "cert_nt", "wrong", "rate",
             "early/late"))
    for key in sorted(s):
        v = s[key]
        u_e = ("%.3f" % v["unsound_early"]) if v["unsound_early"] is not None else "NA"
        u_l = ("%.3f" % v["unsound_late"]) if v["unsound_late"] is not None else "NA"
        print("  %-6s %4s %5d %8.4f %8d %8d %s %s/%s"
              % (key[0], key[1], v["alive"], v["width_median"], v["cert_nt"],
                 v["cert_wrong"],
                 ("%.5f" % v["cert_rate"]) if v["cert_rate"] is not None else "NA",
                 u_e, u_l))
    for m in mut:
        print("  MUT %-26s %s" % (m["id"], "PASS" if m["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
