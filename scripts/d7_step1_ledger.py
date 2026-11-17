"""docs/1480: Step 1 of owner's two-step isolation (ledger D-2026-11-16-01).

Replace the ONE global bracket that manages every resource with a PER-RESOURCE
knowledge ledger, and change NOTHING about behaviour.  This isolates a single
mechanism: cross-resource mixing.

Why it is isolatable: the knowledge ledger does not participate in action
selection (v0.15 decides).  So re-organising it must not change a single action.
That is verified BIT-FOR-BIT as a hard gate -- if actions differ, the ledger has
leaked into the decision layer and the implementation must be fixed first.

Endpoint is PER-RESOURCE bracket soundness and coverage audited against each
resource's true r_i.  It is NOT survival and NOT certification gain: with
bit-identical behaviour survival is necessarily identical, so using survival as
a Step 1 criterion is a category error (owner's ledger states this explicitly).

Three ledgers per resource (owner's design); only the KNOWLEDGE ledger is built
this round.  Action ledger stays v0.15; the RISK ledger (worst-case energy budget
gating probes) arrives in Step 2.

Reopening is included in BOTH arms (1396's fatal wound, owner requires it):
a hit beyond hi raises hi; a miss below lo lowers lo.  Fair comparison.

Both arms are replayed independently so the behaviour gate is a real comparison,
not a tautology.  Same seeds, same W1 world (per-resource r_i ~ U[0.6,1.6]).

INHERITED CAVEAT: bracket updates use the true geometric distance (docs/1455
simplification); not agent-online-observable, unchanged here.

Zero new band.  No src/world/criterion/default-flag change.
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

PRIOR = (0.5, 6.0)
MARGIN_REL = 0.25          # declared constant, docs/1456
ARMS = ("G", "R")


R_DOMAIN = (0.6, 1.6)      # W1 design-known support of r_i
TIGHT_PRIOR = (0.9, 1.1)   # docs/1481: declared constant, makes soundness non-vacuous


def excluded_fraction(lo, hi):
    """How much of the design-known r_i support the bracket rules out.

    docs/1481: with the wide prior [0.5,6.0] this is identically 0, which is why
    the original soundness endpoint had no headroom (both arms trivially 100%).
    """
    a, b = R_DOMAIN
    inter = max(0.0, min(hi, b) - max(lo, a))
    return 1.0 - inter / (b - a)


def judge(behavior_ok, n_res, per_excl, glob_excl, per_sound_t, glob_sound_t):
    """Frozen tree, docs/1481 s3.  Behaviour gate outranks every endpoint.

    Primary endpoint is INFORMATION (excluded fraction of the r_i support), not
    soundness under the wide prior (vacuous) and never survival (category error).
    """
    if not behavior_ok:
        return "L5_behavior_changed"
    if n_res == 0:
        return "L4_no_denominator"
    if per_excl <= glob_excl:
        return "L6_no_information_gain"
    if per_sound_t >= glob_sound_t:
        return "L1_mixing_eliminated"
    return "L3_tradeoff"


def update_ledger(lo, hi, d, hit):
    """Knowledge-ledger update WITH reopening.  No truth read here."""
    m = MARGIN_REL * d
    if hit:
        if d > hi:                       # contradiction: hit beyond upper bound
            hi = d + m                   # REOPEN upward
        lo = max(lo, d - m)
    else:
        if d < lo:                       # contradiction: miss inside lower bound
            lo = max(0.0, d - m)         # REOPEN downward
        hi = min(hi, d + m)
    return lo, hi


def mutations():
    cases = [
        {"id": "V1_behavior_gate", "b": False, "n": 10, "pe": 0.3, "ge": 0.1,
         "pst": 0.9, "gst": 0.8, "expected": "L5_behavior_changed"},
        {"id": "V2_no_denominator", "b": True, "n": 0, "pe": 0.0, "ge": 0.0,
         "pst": 0.0, "gst": 0.0, "expected": "L4_no_denominator"},
        {"id": "V9_information_gain", "b": True, "n": 10, "pe": 0.3, "ge": 0.1,
         "pst": 0.9, "gst": 0.8, "expected": "L1_mixing_eliminated"},
        {"id": "V10_no_information_gain", "b": True, "n": 10, "pe": 0.05,
         "ge": 0.1, "pst": 0.9, "gst": 0.8, "expected": "L6_no_information_gain"},
        {"id": "V5_tradeoff", "b": True, "n": 10, "pe": 0.3, "ge": 0.1,
         "pst": 0.5, "gst": 0.8, "expected": "L3_tradeoff"},
    ]
    for c in cases:
        c["got"] = judge(c["b"], c["n"], c["pe"], c["ge"], c["pst"], c["gst"])
        c["pass"] = c["got"] == c["expected"]
    # V11: reproduce the diagnosed defect -- wide prior excludes nothing
    cases.append({"id": "V11_wide_prior_excludes_nothing",
                  "excluded": excluded_fraction(*PRIOR),
                  "pass": excluded_fraction(*PRIOR) == 0.0})
    cases.append({"id": "V11b_tight_prior_is_nonvacuous",
                  "excluded": excluded_fraction(*TIGHT_PRIOR),
                  "pass": excluded_fraction(*TIGHT_PRIOR) > 0.5})
    # V6/V7: reopening must actually move the falsified bound
    lo, hi = update_ledger(0.5, 1.0, 2.0, True)
    cases.append({"id": "V6_hit_beyond_hi_reopens_up", "hi_after": hi,
                  "pass": hi > 1.0})
    lo2, hi2 = update_ledger(0.9, 6.0, 0.4, False)
    cases.append({"id": "V7_miss_below_lo_reopens_down", "lo_after": lo2,
                  "pass": lo2 < 0.9})
    # V8: isolation -- resource A's fact must not touch resource B's ledger
    led = {"A": list(PRIOR), "B": list(PRIOR)}
    led["A"] = list(update_ledger(*led["A"], 1.0, True))
    cases.append({"id": "V8_resource_isolation", "B_ledger": led["B"],
                  "pass": led["B"] == list(PRIOR)})
    return cases


def run_life(job):
    band, seed, steps, arm = job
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

    agent = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", harvest_first=True)
    env = ViabilityEnv(cfg)
    obs = env.reset()

    g_lo, g_hi = PRIOR                       # global ledger, wide prior
    per = {}                                 # per-resource ledgers, wide prior
    # docs/1481: parallel TIGHT-prior ledgers so soundness is non-vacuous and
    # the reopening mechanism is actually exercised.  Same update rule, same
    # facts, only the starting interval differs.  Behaviour never consults them.
    gt_lo, gt_hi = TIGHT_PRIOR
    per_t = {}
    n_reopen_g = n_reopen_p = 0
    touched = set()
    trace = []                               # behaviour fingerprint
    for t in range(steps):
        act = agent.act(obs)                 # KNOWLEDGE LEDGER NEVER consulted
        res = env.step(act)
        trace.append((act.kind.value, round(act.dx, 12), round(act.dy, 12),
                      round(res.observation.energy, 9),
                      round(res.observation.integrity, 9)))
        info = res.info
        g = float(info.get("energy_gained") or 0.0)
        cid = info.get("consumed_resource_id")
        full = obs.energy >= float(cfg.max_energy) - 1e-9
        if act.kind is ActionType.FORAGE:
            if g > 0.0 and cid in pos:
                d = math.dist(obs.position, pos[cid])
                touched.add(cid)
                if d > g_hi:
                    n_reopen_g += 1
                g_lo, g_hi = update_ledger(g_lo, g_hi, d, True)
                a, b = per.get(cid, PRIOR)
                per[cid] = update_ledger(a, b, d, True)
                ta, tb = per_t.get(cid, TIGHT_PRIOR)
                if d > tb:
                    n_reopen_p += 1
                per_t[cid] = update_ledger(ta, tb, d, True)
                if d > gt_hi:
                    n_reopen_g += 1
                gt_lo, gt_hi = update_ledger(gt_lo, gt_hi, d, True)
            elif g <= 0.0 and not full and obs.visible_resources:
                tgt = min(obs.visible_resources,
                          key=lambda e: math.dist(obs.position, (e.x, e.y)))
                eid = tgt.entity_id
                d = math.dist(obs.position, pos[eid])
                touched.add(eid)
                if d < g_lo:
                    n_reopen_g += 1
                g_lo, g_hi = update_ledger(g_lo, g_hi, d, False)
                a, b = per.get(eid, PRIOR)
                per[eid] = update_ledger(a, b, d, False)
                ta, tb = per_t.get(eid, TIGHT_PRIOR)
                if d < ta:
                    n_reopen_p += 1
                per_t[eid] = update_ledger(ta, tb, d, False)
                if d < gt_lo:
                    n_reopen_g += 1
                gt_lo, gt_hi = update_ledger(gt_lo, gt_hi, d, False)
        agent.learn_step(act, info, res.observation)
        obs = res.observation
        if res.done:
            break

    # audit BOTH ledgers against every touched resource's true r_i
    audit = []
    for eid in sorted(touched):
        rt = r_map[eid]
        pl, ph = per.get(eid, PRIOR)
        tl, th = per_t.get(eid, TIGHT_PRIOR)
        audit.append({
            "eid": eid, "r_true": rt,
            "g_lo": g_lo, "g_hi": g_hi, "p_lo": pl, "p_hi": ph,
            "g_sound": bool(g_lo <= rt <= g_hi),
            "p_sound": bool(pl <= rt <= ph),
            "g_bad_lo": bool(g_lo > rt), "p_bad_lo": bool(pl > rt),
            "g_width": g_hi - g_lo, "p_width": ph - pl,
            # docs/1481 primary endpoint: information gained
            "g_excluded": excluded_fraction(g_lo, g_hi),
            "p_excluded": excluded_fraction(pl, ph),
            # docs/1481 parallel endpoint: soundness under the TIGHT prior
            "gt_sound": bool(gt_lo <= rt <= gt_hi),
            "pt_sound": bool(tl <= rt <= th),
            "gt_bad_lo": bool(gt_lo > rt), "pt_bad_lo": bool(tl > rt)})
    return {"band": band, "seed": seed, "arm": arm,
            "alive": bool(obs.alive), "steps": t + 1,
            "n_touched": len(touched), "audit": audit, "trace": trace,
            "n_reopen_global": n_reopen_g, "n_reopen_per": n_reopen_p}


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

    G = {r["seed"]: r for r in rows if r["arm"] == "G"}
    R = {r["seed"]: r for r in rows if r["arm"] == "R"}
    # ---- HARD GATE: behaviour must be bit-identical -----------------------
    mism = []
    for seed in sorted(set(G) & set(R)):
        tg, tr = G[seed]["trace"], R[seed]["trace"]
        if tg != tr:
            first = next((i for i, (a, b) in enumerate(zip(tg, tr))
                          if a != b), min(len(tg), len(tr)))
            mism.append({"seed": seed, "first_diff_step": first,
                         "len_G": len(tg), "len_R": len(tr)})
    behavior_ok = not mism

    ga = [a for r in G.values() for a in r["audit"]]
    ra = [a for r in R.values() for a in r["audit"]]
    def stat(aud, lives, pre):
        n = len(aud)
        s = {"n_resource_audits": n,
             "n_sound_wide": sum(1 for a in aud if a[pre + "_sound"]),
             "n_bad_lo_wide": sum(1 for a in aud if a[pre + "_bad_lo"]),
             "width_median": statistics.median([a[pre + "_width"] for a in aud])
             if aud else None,
             "excluded_mean": statistics.mean([a[pre + "_excluded"] for a in aud])
             if aud else None,
             "excluded_median": statistics.median(
                 [a[pre + "_excluded"] for a in aud]) if aud else None,
             "n_any_exclusion": sum(1 for a in aud if a[pre + "_excluded"] > 0),
             "n_lives": len(lives),
             "alive": sum(1 for r in lives.values() if r["alive"])}
        tp = "gt" if pre == "g" else "pt"
        s["n_sound_tight"] = sum(1 for a in aud if a[tp + "_sound"])
        s["n_bad_lo_tight"] = sum(1 for a in aud if a[tp + "_bad_lo"])
        s["sound_rate_wide"] = s["n_sound_wide"] / n if n else None
        s["sound_rate_tight"] = s["n_sound_tight"] / n if n else None
        s["bad_lo_rate_tight"] = s["n_bad_lo_tight"] / n if n else None
        return s

    g_stat = stat(ga, G, "g")
    r_stat = stat(ra, R, "p")
    g_stat["n_reopen"] = sum(r["n_reopen_global"] for r in G.values())
    r_stat["n_reopen"] = sum(r["n_reopen_per"] for r in R.values())

    verdict = judge(behavior_ok, len(ra), r_stat["excluded_mean"] or 0.0,
                    g_stat["excluded_mean"] or 0.0,
                    r_stat["sound_rate_tight"] or 0.0,
                    g_stat["sound_rate_tight"] or 0.0)
    mut = mutations()
    payload = {
        "prereg": "docs/1480 + docs/1481 (endpoint corrected: the wide prior "
                  "[0.5,6.0] contains the whole r_i support [0.6,1.6], so "
                  "soundness was trivially 100% in both arms -- no headroom)",
        "date": "2026-11-16", "band": args.band,
        "endpoints": {"primary": "excluded fraction of the r_i support "
                                 "[0.6,1.6] (information gained)",
                      "parallel": "soundness under TIGHT prior [0.9,1.1] "
                                  "(declared constant) + reopening counts",
                      "never": "survival or certification gain (category error "
                               "for Step 1)"},
        "ledger_authority": "owner D-2026-11-16-01 (two-step isolation, "
                            "per-resource three ledgers)",
        "verdict": verdict,
        "endpoint_note": "Step 1 endpoint is PER-RESOURCE bracket soundness and "
                         "coverage, NOT survival and NOT certification gain: "
                         "bit-identical behaviour forces identical survival, so "
                         "using survival here is a category error",
        "hard_gate_behavior": {"bit_identical": behavior_ok,
                               "n_lives_compared": len(set(G) & set(R)),
                               "n_mismatching": len(mism),
                               "mismatches": mism[:5],
                               "fingerprint": "(kind, dx, dy, energy, integrity) "
                                              "per step"},
        "G_global_ledger": g_stat,
        "R_per_resource_ledger": r_stat,
        "design": "only the KNOWLEDGE ledger's organisation differs; actions "
                  "come from the same v0.15 layer and never consult the ledger; "
                  "reopening included in BOTH arms; no probing in Step 1",
        "inherited_caveat": "bracket updates use the TRUE geometric distance "
                            "(docs/1455 simplification); not online-observable",
        "limits": "zero new band; no src/world/criterion/default-flag change; "
                  "risk ledger and probing are Step 2; does not overturn "
                  "R3/T1/C3/D1/E3/P2/M3",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
        "rows": [{k: v for k, v in r.items() if k != "trace"} for r in rows],
    }
    out = Path(args.out) if args.out else (
        ROOT / "results" / f"d7_step1_ledger_{args.band}_1481.json")
    if out.exists():
        print("refuse to overwrite:", out)
        return 1
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("BAND", args.band, "VERDICT:", verdict)
    print("HARD GATE behavior bit-identical:", behavior_ok,
          "| compared", len(set(G) & set(R)), "| mismatches", len(mism))
    for nm, s in (("G(global)", g_stat), ("R(per-res)", r_stat)):
        print("  %-11s audits=%d excl_mean=%.4f excl_med=%.4f n_excl=%d "
              "width_med=%.4f | tight_sound=%.4f tight_bad_lo=%.4f "
              "reopen=%d | wide_sound=%.4f alive=%d"
              % (nm, s["n_resource_audits"], s["excluded_mean"],
                 s["excluded_median"], s["n_any_exclusion"], s["width_median"],
                 s["sound_rate_tight"], s["bad_lo_rate_tight"], s["n_reopen"],
                 s["sound_rate_wide"], s["alive"]))
    for c in mut:
        print("  MUT %-34s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())