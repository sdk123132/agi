"""docs/1462 + docs/1463: certification that states its own failure probability.

docs/1461 proved T1: under unbounded Gaussian sensor noise, absolute soundness is
unreachable -- no finite conservative bound gives zero mis-certification.  So
claiming "zero errors" would be dishonest.

What T1 does NOT forbid: making the certification state its own risk honestly.
The claim changes from "reachable" to "reachable at declared risk alpha".  This
is the right form of "provably understanding oneself" under bounded observation:
not never being wrong, but knowing how wrong one can be -- AND that self-assessment
being true.

THE CORE TEST IS CALIBRATION.  If declared risk does not match measured error
rate, this is probability talk wrapping a black box -- exactly the DGM path the
owner rejects.

Model (declared approximation, NOT a true posterior):
    d_true | d_obs ~ N(d_obs, sigma_d^2),  sigma_d = sigma = 0.2
    conf = Phi((lo - d_obs) / sigma_d),  alpha = 1 - conf
Three approximations are declared up front:
  1. distance is a 2-D norm; the first-order projection understates the tail
     (the true law is Rice-like, not Gaussian);
  2. a flat prior is not real, so conf is an approximation not a strict posterior;
  3. sigma_d = sigma is a declared choice, not fitted.

This round does NOT claim conf is "the correct probability" -- only whether it
MATCHES the measured error rate.  If it does not, the miscalibration is reported
with direction and magnitude, which is more valuable than claiming calibration.

Reconciliation (docs/1463): K0's point criterion d_obs <= lo is exactly alpha<=0.5
(NOT alpha=1), so that set must reproduce docs/1458 bit-for-bit.

Zero new band.  No src change, no world change, no default flag change.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "results" / "d7_confidence_1463.json"
BANDS = (2301000, 2302000)
SIGMA_D = 0.2
BINS = ((0.0, 0.01), (0.01, 0.05), (0.05, 0.10), (0.10, 0.25),
        (0.25, 0.50), (0.50, 1.0000001))
ECE_MAX = 0.02
DEV_MAX = 0.05
MIN_BIN_N = 30


def phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def conf_of(d_obs, lo):
    """Declared confidence that d_true <= lo.  No truth read here."""
    return phi((lo - d_obs) / SIGMA_D)


def bin_of(alpha):
    for i, (a, b) in enumerate(BINS):
        if a <= alpha < b:
            return i
    return len(BINS) - 1


def judge_verdict(replay_ok, total_ok, ece, max_dev, all_big, over_pairs,
                  under_pairs):
    """Frozen tree, docs/1462 s4 + docs/1463.  C2 outranks C3 but BOTH
    directions must be listed in the payload."""
    if not replay_ok:
        return "C5_replay_fail"
    if not total_ok:
        return "C4_no_denominator"
    if over_pairs:
        return "C2_overconfident"
    if ece <= ECE_MAX and max_dev <= DEV_MAX and all_big:
        return "C1_calibrated"
    if under_pairs:
        return "C3_overconservative"
    return "C2_overconfident" if max_dev > DEV_MAX else "C1_calibrated"


def mutations():
    cases = [
        {"id": "V1_replay", "rec": False, "tot": True, "ece": 0.01,
         "dev": 0.01, "big": True, "over": [], "under": [],
         "expected": "C5_replay_fail"},
        {"id": "V2_no_events", "rec": True, "tot": False, "ece": 0.01,
         "dev": 0.01, "big": True, "over": [], "under": [],
         "expected": "C4_no_denominator"},
        {"id": "V3_calibrated", "rec": True, "tot": True, "ece": 0.01,
         "dev": 0.02, "big": True, "over": [], "under": [],
         "expected": "C1_calibrated"},
        {"id": "V4_overconfident", "rec": True, "tot": True, "ece": 0.10,
         "dev": 0.15, "big": True, "over": [("bin2", 0.20, 0.05)],
         "under": [], "expected": "C2_overconfident"},
        {"id": "V5_overconservative", "rec": True, "tot": True, "ece": 0.10,
         "dev": 0.10, "big": True, "over": [],
         "under": [("bin3", 0.01, 0.15)], "expected": "C3_overconservative"},
        {"id": "V6_mixed_C2_wins", "rec": True, "tot": True, "ece": 0.12,
         "dev": 0.15, "big": True, "over": [("b1", 0.2, 0.05)],
         "under": [("b4", 0.01, 0.3)], "expected": "C2_overconfident"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["rec"], c["tot"], c["ece"], c["dev"],
                                 c["big"], c["over"], c["under"])
        c["pass"] = c["got"] == c["expected"]
    # V7/V8: model self-checks
    cases.append({"id": "V7_conf_at_boundary_is_half",
                  "conf": conf_of(0.5, 0.5),
                  "pass": abs(conf_of(0.5, 0.5) - 0.5) < 1e-12})
    cases.append({"id": "V8_conf_monotone_to_one",
                  "conf": conf_of(0.0, 1.0),
                  "pass": conf_of(0.0, 1.0) > 0.999})
    # V9 (docs/1463): alpha<=0.5 must be exactly the K0 point criterion
    ok9 = True
    for d_obs, lo in ((0.3, 0.5), (0.5, 0.5), (0.7, 0.5), (0.0, 0.0)):
        a = 1.0 - conf_of(d_obs, lo)
        if (a <= 0.5 + 1e-12) != (d_obs <= lo):
            ok9 = False
    cases.append({"id": "V9_alpha05_equals_K0", "pass": ok9})
    return cases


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
    events = []          # (conf, reachable) for every nontrivial certification
    k0_nt = k0_wrong = 0
    for t in range(steps):
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            t_obs = (tgt.x, tgt.y)
            d_obs = math.dist(obs.position, t_obs)
            hl = H.get(eid, [])
            h = Hv.get(eid)
            fact, sep = ta.certify_in(obs.position, t_obs, lo, hl, h,
                                      use_belief=False)
            if sep > ta.SEP_TOL:
                reachable = math.dist(obs.position, pos[eid]) <= r_map[eid]
                if fact:
                    events.append((1.0, reachable))   # fact disjunct: conf=1
                    k0_nt += 1
                    k0_wrong += (not reachable)
                else:
                    c = conf_of(d_obs, lo)
                    if c > 0.0:
                        events.append((c, reachable))
                    if d_obs <= lo:                   # K0 point criterion
                        k0_nt += 1
                        k0_wrong += (not reachable)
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
    return events, k0_nt, k0_wrong


def main():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ta", ROOT / "scripts" / "e_h7_2_three_arm.py")
    ta = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ta)

    all_events = []
    per_arm = {}
    reconcile = []
    for band in BANDS:
        prod = json.loads((ROOT / "results" /
                           f"e_h7_2_band{band}_1456.json").read_text(
                               encoding="utf-8"))
        for arm, off in (("A", 0), ("B", 100), ("C", 200)):
            ev = []
            nt = wr = 0
            for k in range(80):
                e, n, w = replay_life(arm, band + off + k, 300, ta)
                ev.extend(e)
                nt += n
                wr += w
            base = prod["arms"][arm]
            reconcile.append({"band": band, "arm": arm,
                              "k0_nt": nt, "reported_nt": base["in_nt"],
                              "k0_wrong": wr,
                              "reported_wrong": base["wrong_nt_geom"],
                              "match": (nt == base["in_nt"]
                                        and wr == base["wrong_nt_geom"])})
            per_arm[f"{band}|{arm}"] = {"n_events": len(ev), "k0_nt": nt,
                                        "k0_wrong": wr}
            all_events.extend(ev)

    replay_ok = all(r["match"] for r in reconcile)
    total_ok = len(all_events) > 0

    bins = []
    for i, (a, b) in enumerate(BINS):
        sel = [(c, r) for c, r in all_events if bin_of(1.0 - c) == i]
        n = len(sel)
        if n == 0:
            bins.append({"bin": f"[{a},{b})", "n": 0, "skipped": True})
            continue
        wrong = sum(1 for _, r in sel if not r)
        rate = wrong / n
        abar = sum(1.0 - c for c, _ in sel) / n
        bins.append({"bin": f"[{a},{b})", "n": n, "n_wrong": wrong,
                     "measured_rate": rate, "declared_alpha_mean": abar,
                     "deviation": rate - abar, "skipped": False})
    live = [b for b in bins if not b["skipped"]]
    N = sum(b["n"] for b in live)
    ece = sum((b["n"] / N) * abs(b["deviation"]) for b in live) if N else None
    max_dev = max((abs(b["deviation"]) for b in live), default=None)
    all_big = all(b["n"] >= MIN_BIN_N for b in live)
    over = [(b["bin"], b["measured_rate"], b["declared_alpha_mean"])
            for b in live if b["deviation"] > DEV_MAX]
    under = [(b["bin"], b["measured_rate"], b["declared_alpha_mean"])
             for b in live if b["deviation"] < -DEV_MAX]
    brier = (sum((c - (1.0 if r else 0.0)) ** 2 for c, r in all_events)
             / len(all_events)) if all_events else None

    # capacity at several declared-risk thresholds (must be reported too)
    capacity = []
    for thr in (0.5, 0.25, 0.10, 0.05, 0.01):
        sel = [(c, r) for c, r in all_events if (1.0 - c) <= thr]
        n = len(sel)
        w = sum(1 for _, r in sel if not r)
        capacity.append({"alpha_threshold": thr, "n_cert": n, "n_wrong": w,
                         "rate": (w / n) if n else None,
                         "retention_vs_all": (n / len(all_events))
                         if all_events else None})

    verdict = judge_verdict(replay_ok, total_ok, ece or 1.0, max_dev or 1.0,
                            all_big, over, under)
    mut = mutations()
    payload = {
        "prereg": "docs/1462 + docs/1463",
        "verdict": verdict,
        "model": {"conf": "Phi((lo - d_obs)/sigma_d)", "sigma_d": SIGMA_D,
                  "declared_approximations": [
                      "distance is a 2-D norm; first-order projection "
                      "understates the tail (true law is Rice-like)",
                      "flat prior is not real, so conf is an approximation "
                      "not a strict posterior",
                      "sigma_d = sigma is a declared choice, not fitted"],
                  "note": "this round tests whether conf MATCHES the measured "
                          "error rate, NOT whether it is the correct probability"},
        "T1_context": "docs/1461 proved absolute soundness unreachable under "
                      "unbounded noise; stating risk honestly is the only "
                      "sound alternative to claiming zero errors",
        "bins": bins,
        "ECE": ece, "max_abs_deviation": max_dev, "brier": brier,
        "all_bins_n_ge_30": all_big,
        "overconfident_bins": over, "overconservative_bins": under,
        "both_directions_listed": True,
        "capacity_by_alpha": capacity,
        "reconcile_K0_alpha_le_05": reconcile, "replay_ok": replay_ok,
        "per_arm": per_arm, "n_events_total": len(all_events),
        "limits": "replays docs/1458's two bands, zero new band; declared "
                  "approximate model; calibration is honest self-assessment, "
                  "NOT soundness; does NOT overturn R3 or T1; capacity must be "
                  "read together with calibration",
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("VERDICT:", verdict, "| replay_ok", replay_ok,
          "| events", len(all_events))
    print("ECE", ece, "| max_dev", max_dev, "| brier", brier,
          "| all_bins>=30", all_big)
    for b in bins:
        if b["skipped"]:
            print(f"  {b['bin']:16s} n=0 SKIPPED")
        else:
            print(f"  {b['bin']:16s} n={b['n']:5d} wrong={b['n_wrong']:4d} "
                  f"measured={b['measured_rate']:.6f} "
                  f"declared={b['declared_alpha_mean']:.6f} "
                  f"dev={b['deviation']:+.6f}")
    print("overconfident:", over)
    print("overconservative:", under)
    print("CAPACITY:")
    for c in capacity:
        print(f"  alpha<={c['alpha_threshold']:.2f} n={c['n_cert']:5d} "
              f"wrong={c['n_wrong']:3d} "
              f"rate={(c['rate'] if c['rate'] is not None else -1):.6f} "
              f"retention={(c['retention_vs_all'] or 0):.4f}")
    for r in reconcile:
        print(f"  REC {r['band']} {r['arm']} nt {r['k0_nt']}/{r['reported_nt']} "
              f"wrong {r['k0_wrong']}/{r['reported_wrong']} {r['match']}")
    for c in mut:
        print(f"  MUT {c['id']:32s} {'PASS' if c['pass'] else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())