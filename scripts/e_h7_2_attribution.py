"""docs/1457: decompose every mis-certification into NOISE vs RADIUS mismatch.

Both bands returned R3_unsound (mis-certification rate > 0).  But arm A lives in
a CONSTANT r=1.0 world and its final lo never exceeds 0.6034 -- so A cannot be
wrong because its lower bound exceeded the true radius, yet it IS wrong.

Two sampled events showed the cause: sensor noise (sensor_noise_std=0.2) reports
the target CLOSER than it is (observed 0.469 vs true 1.028), so the agent compares
a noise-corrupted distance against lo and certifies something unreachable.

Life-level decomposition is NOT enough: lo_final is the TERMINAL value while the
error happened MID-LIFE, when lo could have been higher.  This script therefore
replays every life and classifies EACH offending event using the lo AT THAT
MOMENT.  All 16 events across both bands are enumerated, none sampled.

Categories (frozen, mutually exclusive, exhaustive):
  N noise-dominant : lo_t <= r_t and d_obs <= lo_t < d_true
  R radius mismatch: lo_t > r_t   (also_noise flag recorded if noise too)
  X other          : neither  (counted honestly, never force-fitted)

The R3 verdict is NOT overturned here -- a positive mis-certification rate is a
fact.  This only attributes its cause.
"""
from __future__ import annotations

import io
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
# NOTE: the imported three-arm module also rebinds sys.stdout; doing it here too
# closes the earlier wrapper and makes later prints raise.  Rebind only at the
# end of main(), after all imports are done.
OUT = ROOT / "results" / "e_h7_2_attribution_1457.json"
BANDS = (2301000, 2302000)


def classify(lo_t, d_obs, d_true, r_t):
    if lo_t > r_t:
        return "R", (d_obs <= lo_t < d_true)
    if d_obs <= lo_t < d_true:
        return "N", False
    return "X", False


def judge_verdict(accounting_ok, n_noise, n_radius):
    """Frozen tree, docs/1457 s3."""
    if not accounting_ok:
        return "A4_accounting_fail"
    if n_noise > 0 and n_radius > 0:
        return "A3_mixed"
    if n_radius == 0 and n_noise > 0:
        return "A1_noise_dominant"
    if n_noise == 0 and n_radius > 0:
        return "A2_radius_dominant"
    return "A4_accounting_fail"


def mutations():
    cases = [
        {"id": "V1_accounting", "acc": False, "n": 3, "r": 2,
         "expected": "A4_accounting_fail"},
        {"id": "V2_mixed", "acc": True, "n": 3, "r": 2, "expected": "A3_mixed"},
        {"id": "V3_noise", "acc": True, "n": 5, "r": 0,
         "expected": "A1_noise_dominant"},
        {"id": "V4_radius", "acc": True, "n": 0, "r": 4,
         "expected": "A2_radius_dominant"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["acc"], c["n"], c["r"])
        c["pass"] = c["got"] == c["expected"]
    # category self-checks
    checks = [
        {"id": "C_noise_case", "got": classify(0.5, 0.469, 1.028, 1.0)[0],
         "expected": "N"},
        {"id": "C_radius_case", "got": classify(0.9, 0.8, 0.85, 0.6)[0],
         "expected": "R"},
        {"id": "C_other_case", "got": classify(0.5, 0.9, 1.2, 1.0)[0],
         "expected": "X"},
    ]
    for c in checks:
        c["pass"] = c["got"] == c["expected"]
    return cases + checks


def replay_life(arm, seed, steps, ta):
    import dataclasses
    from viability_agi.environment import ViabilityEnv, ActionType
    from viability_agi.world_families import WorldFamilyConfig, generate_world
    from curiosity_exploration import CuriosityAgent

    cfg = generate_world(WorldFamilyConfig(), seed)
    r_map = {r.entity_id: float(cfg.interaction_radius) for r in cfg.resources}
    if arm in ("B", "C"):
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
    learn = arm in ("A", "B")
    lo, hi = (ta.PRIOR if learn else (ta.C_LO, ta.C_HI))
    H, Hv = {}, {}
    events = []
    n_nt = 0
    for t in range(steps):
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            t_obs = (tgt.x, tgt.y)
            hl = H.get(eid, [])
            h = Hv.get(eid)
            is_in, sep = ta.certify_in(obs.position, t_obs, lo, hl, h)
            if is_in and sep > ta.SEP_TOL:
                n_nt += 1
                tt = pos[eid]
                r_t = r_map[eid]
                d_true = math.dist(obs.position, tt)
                d_obs = math.dist(obs.position, t_obs)
                if d_true > r_t:
                    cat, also = classify(lo, d_obs, d_true, r_t)
                    events.append({"arm": arm, "seed": seed, "step": t,
                                   "eid": eid, "lo_at_event": lo,
                                   "d_obs": d_obs, "d_true": d_true,
                                   "r_t": r_t, "category": cat,
                                   "also_noise": also})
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
                if learn:
                    if d > hi:
                        hi = d + m
                    lo = max(lo, d - m)
                H.setdefault(cid, []).append((obs.position, d))
                Hv[cid] = max(Hv.get(cid, 0.0), d)
            elif g <= 0.0 and not full and obs.visible_resources:
                tgt = min(obs.visible_resources,
                          key=lambda e: math.dist(obs.position, (e.x, e.y)))
                d = math.dist(obs.position, pos[tgt.entity_id])
                m = ta.MARGIN_REL * d
                if learn:
                    if d < lo:
                        lo = max(0.0, d - m)
                    hi = min(hi, d + m)
        agent.learn_step(act, info, res.observation)
        obs = res.observation
        if res.done:
            break
    return events, n_nt


def main():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ta", ROOT / "scripts" / "e_h7_2_three_arm.py")
    ta = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ta)

    all_events = []
    reconcile = []
    for band in BANDS:
        prod = json.loads((ROOT / "results" /
                           f"e_h7_2_band{band}_1456.json").read_text(
                               encoding="utf-8"))
        for arm, off in (("A", 0), ("B", 100), ("C", 200)):
            ev_all = []
            nt = 0
            for k in range(80):
                ev, n = replay_life(arm, band + off + k, 300, ta)
                ev_all.extend(ev)
                nt += n
            reported = prod["arms"][arm]["wrong_nt_geom"]
            reported_nt = prod["arms"][arm]["in_nt"]
            reconcile.append({"band": band, "arm": arm,
                              "replayed_wrong": len(ev_all),
                              "reported_wrong": reported,
                              "match": len(ev_all) == reported,
                              "replayed_in_nt": nt,
                              "reported_in_nt": reported_nt,
                              "nt_match": nt == reported_nt})
            for e in ev_all:
                e["band"] = band
            all_events.extend(ev_all)

    all_events.sort(key=lambda e: (e["band"], e["arm"], e["seed"], e["step"]))
    n_N = sum(1 for e in all_events if e["category"] == "N")
    n_R = sum(1 for e in all_events if e["category"] == "R")
    n_X = sum(1 for e in all_events if e["category"] == "X")
    acc = (n_N + n_R + n_X == len(all_events)
           and all(r["match"] and r["nt_match"] for r in reconcile))
    verdict = judge_verdict(acc, n_N, n_R)
    mut = mutations()
    payload = {
        "prereg": "docs/1457",
        "verdict": verdict,
        "limits": "attributes the CAUSE of mis-certification; does NOT overturn "
                  "the R3 verdict (a positive rate is a fact); does NOT prove "
                  "the bracket sound; replay uses the same seeds and device as "
                  "the two bands, zero new band",
        "n_events_total": len(all_events),
        "categories": {"N_noise_dominant": n_N, "R_radius_mismatch": n_R,
                       "X_other": n_X},
        "category_definitions": {
            "N": "lo_t <= r_t and d_obs <= lo_t < d_true (bound itself sound; "
                 "sensor reported the target closer than it is)",
            "R": "lo_t > r_t (learned lower bound exceeds the true radius)",
            "X": "neither; counted honestly",
        },
        "reconcile": reconcile,
        "accounting_ok": acc,
        "events": all_events,
        "sensor_noise_std": 0.2,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    # Reconfigure in place: wrapping sys.stdout.buffer again would let the old
    # wrapper be garbage-collected and close the shared buffer.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("VERDICT:", verdict)
    print("events", len(all_events), "| N", n_N, "R", n_R, "X", n_X)
    print("accounting_ok", acc)
    for r in reconcile:
        print(f"  {r['band']} {r['arm']} wrong {r['replayed_wrong']}/"
              f"{r['reported_wrong']} match={r['match']} "
              f"in_nt {r['replayed_in_nt']}/{r['reported_in_nt']} "
              f"match={r['nt_match']}")
    for e in all_events:
        print(f"  {e['band']} {e['arm']} seed={e['seed']} step={e['step']} "
              f"lo={e['lo_at_event']:.6f} d_obs={e['d_obs']:.6f} "
              f"d_true={e['d_true']:.6f} r_t={e['r_t']:.6f} -> {e['category']}")
    for c in mut:
        print(f"  MUT {c['id']:22s} {'PASS' if c['pass'] else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())