"""docs/1459 + docs/1460: the soundness/capacity trade-off under unbounded noise.

Three first-version defects are fixed here (docs/1460):

1. V6 counterexample was mis-constructed (negative distance, and d_obs+k*sigma
   still exceeded lo) so T1 was not actually demonstrated.  Correct construction
   needs lo < d_true <= lo + k*sigma AND d_obs >= 0:
   lo = r_t = 1.0, d_true = 1.05, d_obs = 0.35, k=3, sigma=0.2
   -> 0.35 + 0.6 = 0.95 <= 1.0 (claims IN) while 1.05 > 1.0 (truly unreachable).

2. Kmean/Kmin averaged distances observed from DIFFERENT agent positions, which
   is geometrically meaningless -- they are not repeated measurements of one
   quantity.  Fixed: normalise each historical observation to the CURRENT query
   position via the triangle inequality, d_obs_i + dist(p*, a_i), then average.
   The first version's bad reading is an INVALID CRITERION, not a failed method.

3. Only k=3/5 were tried, both giving k*sigma=0.6/1.0 > lo~0.5, so the belief
   disjunct was mathematically shut off (retention 0.08%, i.e. near-total
   abstention).  Added a k sweep and a relative-scaling arm to draw the actual
   trade-off curve instead of reporting a fake success.

KEY EFFICIENCY + CORRECTNESS POINT: certification never feeds back into the
agent's actions or the bracket update, so the trajectory is IDENTICAL across all
criteria.  Each life is therefore replayed ONCE and all criteria are scored on
that same trajectory -- which also guarantees the comparison is apples-to-apples.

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
OUT = ROOT / "results" / "d7_noise_bound_1460.json"
BANDS = (2301000, 2302000)
SIGMA = 0.2
K_SWEEP = (0.5, 1.0, 1.5, 2.0, 3.0)
REL_FACTOR = 0.25
MODES = (["K0_point", "Krel"] + [f"K{k}_upper" for k in K_SWEEP]
         + ["Kmean_fixed", "Kmin_fixed", "Kmean_raw_INVALID"])


def belief_all(p_star, d_obs, hist, lo):
    """Evaluate every frozen criterion at once.  No truth is read here.

    hist: list of (a_i, d_obs_i) -- agent position and observed distance at each
    prior sighting of this entity.  Normalised estimate for the current query
    point is d_obs_i + dist(p*, a_i) (triangle-inequality upper bound).
    """
    out = {}
    out["K0_point"] = d_obs <= lo
    out["Krel"] = d_obs * (1.0 + REL_FACTOR) <= lo
    for k in K_SWEEP:
        out[f"K{k}_upper"] = d_obs + k * SIGMA <= lo
    norm = [d + math.dist(p_star, a) for a, d in hist]
    if norm:
        n = len(norm)
        mean = sum(norm) / n
        out["Kmean_fixed"] = mean + 3.0 * SIGMA / math.sqrt(n) <= lo
        out["Kmin_fixed"] = min(norm) + 3.0 * SIGMA <= lo
    else:
        out["Kmean_fixed"] = d_obs + 3.0 * SIGMA <= lo
        out["Kmin_fixed"] = d_obs + 3.0 * SIGMA <= lo
    # deliberately INVALID: average raw distances from different positions
    raw = [d for _, d in hist] or [d_obs]
    out["Kmean_raw_INVALID"] = (sum(raw) / len(raw)
                                + 3.0 * SIGMA / math.sqrt(len(raw))) <= lo
    return out


def judge_verdict(replay_ok, den_ok, no_free_lunch, any_zero_both,
                  all_positive):
    """Frozen tree, docs/1460 s5.  N6 outranks N1 so near-total abstention can
    never be reported as a successful conservative fix."""
    if not replay_ok:
        return "N5_replay_fail"
    if not den_ok:
        return "N4_no_denominator"
    if no_free_lunch:
        return "N6_tradeoff_no_free_lunch"
    if any_zero_both:
        return "N1_bound_holds_but_costly"
    if all_positive:
        return "N2_bound_insufficient"
    return "N4_no_denominator"


def mutations():
    cases = [
        {"id": "V1_replay", "rec": False, "den": True, "nfl": True,
         "zero": True, "pos": False, "expected": "N5_replay_fail"},
        {"id": "V2_denominator", "rec": True, "den": False, "nfl": True,
         "zero": True, "pos": False, "expected": "N4_no_denominator"},
        {"id": "V3_no_free_lunch_beats_N1", "rec": True, "den": True,
         "nfl": True, "zero": True, "pos": False,
         "expected": "N6_tradeoff_no_free_lunch"},
        {"id": "V4_costly_bound", "rec": True, "den": True, "nfl": False,
         "zero": True, "pos": False, "expected": "N1_bound_holds_but_costly"},
        {"id": "V5_insufficient", "rec": True, "den": True, "nfl": False,
         "zero": False, "pos": True, "expected": "N2_bound_insufficient"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["rec"], c["den"], c["nfl"], c["zero"],
                                 c["pos"])
        c["pass"] = c["got"] == c["expected"]
    # V6_fixed: T1 constructive counterexample, all four constraints satisfied
    lo = r_t = 1.0
    d_true, d_obs, k = 1.05, 0.35, 3.0
    claimed = (d_obs + k * SIGMA) <= lo
    truly = d_true <= r_t
    cases.append({"id": "V6_T1_counterexample_fixed",
                  "lo": lo, "r_t": r_t, "d_true": d_true, "d_obs": d_obs,
                  "eps": d_obs - d_true, "k": k, "sigma": SIGMA,
                  "eps_in_sigma": (d_obs - d_true) / SIGMA,
                  "claimed_in": claimed, "truly_reachable": truly,
                  "physically_valid": d_obs >= 0.0,
                  "bound_itself_sound": lo <= r_t,
                  "pass": claimed and not truly and d_obs >= 0.0
                          and lo <= r_t})
    # V7: zero error with 0.08% retention must be N6, not N1
    cases.append({"id": "V7_abstention_is_not_success",
                  "got": judge_verdict(True, True, True, True, False),
                  "expected": "N6_tradeoff_no_free_lunch",
                  "pass": judge_verdict(True, True, True, True, False)
                          == "N6_tradeoff_no_free_lunch"})
    # V8: normalised vs raw averaging must differ (position mismatch is real)
    p = (3.0, 0.0)
    hist = [((0.0, 0.0), 0.4), ((2.0, 0.0), 0.3)]
    b = belief_all(p, 0.5, hist, 1.0)
    cases.append({"id": "V8_normalisation_changes_result",
                  "Kmean_fixed": b["Kmean_fixed"],
                  "Kmean_raw_INVALID": b["Kmean_raw_INVALID"],
                  "pass": b["Kmean_fixed"] != b["Kmean_raw_INVALID"]})
    return cases


def replay_life(arm, seed, steps, ta):
    """One trajectory, all criteria scored on it (trajectories are identical)."""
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
    H, Hv, HIST = {}, {}, {}
    acc = {m: {"in_nt": 0, "wrong": 0, "below_nt": 0, "below_wrong": 0,
               "above_nt": 0, "above_wrong": 0} for m in MODES}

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
                bels = belief_all(obs.position, d_obs, HIST.get(eid, []), lo)
                tt = pos[eid]
                r_t = r_map[eid]
                bad = math.dist(obs.position, tt) > r_t
                for m in MODES:
                    if fact or bels[m]:
                        a = acc[m]
                        a["in_nt"] += 1
                        a["wrong"] += bad
                        if r_t < 1.0:
                            a["below_nt"] += 1
                            a["below_wrong"] += bad
                        else:
                            a["above_nt"] += 1
                            a["above_wrong"] += bad
            HIST.setdefault(eid, []).append((obs.position, d_obs))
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
    return acc


def main():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ta", ROOT / "scripts" / "e_h7_2_three_arm.py")
    ta = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ta)

    results = {}
    reconcile = []
    for band in BANDS:
        prod = json.loads((ROOT / "results" /
                           f"e_h7_2_band{band}_1456.json").read_text(
                               encoding="utf-8"))
        for arm, off in (("A", 0), ("B", 100), ("C", 200)):
            tot = {m: {k: 0 for k in ("in_nt", "wrong", "below_nt",
                                      "below_wrong", "above_nt",
                                      "above_wrong")} for m in MODES}
            for k in range(80):
                acc = replay_life(arm, band + off + k, 300, ta)
                for m in MODES:
                    for kk in tot[m]:
                        tot[m][kk] += acc[m][kk]
            base = prod["arms"][arm]
            for m in MODES:
                v = tot[m]
                v["rate"] = v["wrong"] / v["in_nt"] if v["in_nt"] else None
                v["retention_vs_K0"] = (v["in_nt"] / base["in_nt"]
                                        if base["in_nt"] else None)
                results[f"{band}|{m}|{arm}"] = v
            k0 = tot["K0_point"]
            reconcile.append({"band": band, "arm": arm,
                              "replayed_wrong": k0["wrong"],
                              "reported_wrong": base["wrong_nt_geom"],
                              "replayed_in_nt": k0["in_nt"],
                              "reported_in_nt": base["in_nt"],
                              "match": (k0["wrong"] == base["wrong_nt_geom"]
                                        and k0["in_nt"] == base["in_nt"])})

    replay_ok = all(r["match"] for r in reconcile)
    scored = [m for m in MODES if m != "Kmean_raw_INVALID"]
    den_ok = all(results[f"{b}|{m}|{a}"]["in_nt"] > 0
                 for b in BANDS for m in scored for a in ("A", "B", "C"))
    # trade-off: any criterion that lowers B's error must keep >=50% capacity
    improving = []
    for m in scored:
        if m == "K0_point":
            continue
        err = sum(results[f"{b}|{m}|B"]["wrong"] for b in BANDS)
        base_err = sum(results[f"{b}|K0_point|B"]["wrong"] for b in BANDS)
        if err < base_err:
            ret = min(results[f"{b}|{m}|B"]["retention_vs_K0"] or 0.0
                      for b in BANDS)
            improving.append({"mode": m, "B_wrong_total": err,
                              "min_retention": ret})
    no_free_lunch = bool(improving) and all(x["min_retention"] < 0.5
                                            for x in improving)
    zero_modes = [m for m in scored
                  if all(results[f"{b}|{m}|B"]["wrong"] == 0
                         and results[f"{b}|{m}|B"]["in_nt"] > 0
                         for b in BANDS)]
    all_positive = all(results[f"{b}|{m}|B"]["wrong"] > 0
                       for m in scored for b in BANDS)

    def rate_of(m):
        w = sum(results[f"{b}|{m}|B"]["wrong"] for b in BANDS)
        d = sum(results[f"{b}|{m}|B"]["in_nt"] for b in BANDS)
        return (w / d) if d else None
    min_unsafe = (rate_of("Kmin_fixed") is not None
                  and rate_of("Kmean_fixed") is not None
                  and rate_of("Kmin_fixed") > rate_of("Kmean_fixed"))

    verdict = judge_verdict(replay_ok, den_ok, no_free_lunch, bool(zero_modes),
                            all_positive)
    mut = mutations()
    payload = {
        "prereg": "docs/1459 + docs/1460",
        "verdict": verdict,
        "T1_absolute_soundness_unreachable": {
            "statement": "Gaussian sensor noise has UNBOUNDED support; for any "
                         "finite k, P(eps < -k) > 0, so no finite conservative "
                         "bound yields zero mis-certification probability",
            "source": "environment.py lines 330-339, rng.gauss per "
                      "(seed, entity, step), sigma=0.2",
            "counterexample": [c for c in mut if c["id"].startswith("V6")],
            "implication": "zero observed errors on a finite sample is NOT "
                           "absolute soundness; the north star must be stated "
                           "as bounded-confidence self-understanding",
        },
        "tradeoff_curve_B": [
            {"mode": m,
             "B_wrong_total": sum(results[f"{b}|{m}|B"]["wrong"] for b in BANDS),
             "B_nt_total": sum(results[f"{b}|{m}|B"]["in_nt"] for b in BANDS),
             "B_rate": rate_of(m),
             "min_retention": min(results[f"{b}|{m}|B"]["retention_vs_K0"] or 0.0
                                  for b in BANDS)} for m in MODES],
        "improving_modes": improving,
        "no_free_lunch": no_free_lunch,
        "zero_wrong_modes_B_both_bands": zero_modes,
        "N3_min_unsafe_fixed": {"min_rate": rate_of("Kmin_fixed"),
                                "mean_rate": rate_of("Kmean_fixed"),
                                "confirmed": min_unsafe},
        "invalid_criterion_note": "Kmean_raw_INVALID averages distances taken "
                                  "from DIFFERENT agent positions; kept only "
                                  "to document the first-version defect, NOT "
                                  "scored as a method",
        "limits": "replays docs/1458's two bands, zero new band; k, sigma and "
                  "the 0.25 relative factor are DECLARED constants; fact "
                  "disjunct unchanged; trajectories identical across criteria "
                  "because certification never feeds back into actions; does "
                  "NOT overturn R3; retention must be read with the error rate",
        "reconcile_K0": reconcile, "replay_ok": replay_ok,
        "denominator_gate_scored_modes": den_ok,
        "results": results,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("VERDICT:", verdict, "| replay_ok", replay_ok, "| den_ok", den_ok)
    print("no_free_lunch:", no_free_lunch, "| zero-wrong modes:", zero_modes)
    print("TRADE-OFF CURVE (B, both bands):")
    for row in payload["tradeoff_curve_B"]:
        print(f"  {row['mode']:20s} nt={row['B_nt_total']:5d} "
              f"wrong={row['B_wrong_total']:3d} "
              f"rate={(row['B_rate'] if row['B_rate'] is not None else -1):.6f} "
              f"min_retention={row['min_retention']:.4f}")
    print("N3 min_unsafe:", json.dumps(payload["N3_min_unsafe_fixed"],
                                       ensure_ascii=False))
    for c in mut:
        print(f"  MUT {c['id']:34s} {'PASS' if c['pass'] else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())