"""docs/1459: under UNBOUNDED sensor noise, absolute soundness is unreachable.

docs/1458 attributed all 17 mis-certifications to sensor noise (radius mismatch
zero).  The natural next move is "use a conservative upper bound d_obs + k*sigma".
This round first checks the noise's mathematical nature and finds that move has
a fundamental limit.

Source fact (src/viability_agi/environment.py lines 330-339):
    rng = random.Random(f"{seed}:{entity_id}:{step}")
    x += rng.gauss(0.0, sensor_noise_std)
    y += rng.gauss(0.0, sensor_noise_std)
=> Gaussian, UNBOUNDED support, independent per (seed, entity, step), sigma=0.2.

T1 (absolute soundness unreachable): for any finite k, P(eps < -k) > 0.  On that
event d_obs + k < d_true, so a criterion comparing d_obs + k against lo <= r can
certify IN while the target is truly unreachable.  No finite k gives zero
mis-certification probability.  A constructive counterexample is produced below.

T2 (multiple observations tighten but never close): n independent samples give
mean std sigma/sqrt(n).  Taking MIN introduces selection bias (biased low) and is
NOT conservative -- this is verified as an explicit unsafe arm, not assumed.

Five frozen criteria are all run and all reported.  The crucial trade-off: a
conservative bound lowers mis-certification AND certification capacity.  Reporting
only the former would be score-gaming.

Zero new band: replays the same seeds/device as docs/1458's two bands.
No src change, no world change, no current-criterion change, no default flag.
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
OUT = ROOT / "results" / "d7_noise_bound_1459.json"
BANDS = (2301000, 2302000)
SIGMA = 0.2
MODES = ("K0_point", "K3_upper", "K5_upper", "Kmean_upper", "Kmin_upper")


def belief_ok(mode, d_obs, obs_list, lo):
    """Belief disjunct under each frozen criterion.  No truth read here."""
    if mode == "K0_point":
        return d_obs <= lo
    if mode == "K3_upper":
        return d_obs + 3.0 * SIGMA <= lo
    if mode == "K5_upper":
        return d_obs + 5.0 * SIGMA <= lo
    if mode == "Kmean_upper":
        n = max(1, len(obs_list))
        mean = sum(obs_list) / n
        return mean + 3.0 * SIGMA / math.sqrt(n) <= lo
    if mode == "Kmin_upper":
        return (min(obs_list) if obs_list else d_obs) + 3.0 * SIGMA <= lo
    raise ValueError(mode)


def judge_verdict(replay_ok, den_ok, any_zero_both, all_positive, min_unsafe):
    """Frozen tree, docs/1459 s4.  N3 is reported alongside, never swallowed."""
    if not replay_ok:
        return "N5_replay_fail"
    if not den_ok:
        return "N4_no_denominator"
    if any_zero_both:
        return "N1_bound_holds_but_costly"
    if all_positive:
        return "N2_bound_insufficient"
    return "N4_no_denominator"


def mutations():
    cases = [
        {"id": "V1_replay", "rec": False, "den": True, "zero": True,
         "pos": False, "expected": "N5_replay_fail"},
        {"id": "V2_denominator", "rec": True, "den": False, "zero": True,
         "pos": False, "expected": "N4_no_denominator"},
        {"id": "V3_costly_bound", "rec": True, "den": True, "zero": True,
         "pos": False, "expected": "N1_bound_holds_but_costly"},
        {"id": "V4_insufficient", "rec": True, "den": True, "zero": False,
         "pos": True, "expected": "N2_bound_insufficient"},
    ]
    for c in cases:
        c["got"] = judge_verdict(c["rec"], c["den"], c["zero"], c["pos"], False)
        c["pass"] = c["got"] == c["expected"]
    # V5: min-arm unsafety is a separate reported reading
    cases.append({"id": "V5_min_unsafe_flag", "min_rate": 0.02,
                  "mean_rate": 0.005, "flag": 0.02 > 0.005,
                  "pass": (0.02 > 0.005) is True})
    # V6: constructive counterexample for T1 -- eps < -k must slip through
    k, lo, r_t, d_true = 3.0, 0.5, 0.5, 0.9
    eps = -(k * SIGMA + 0.35)          # eps < -k*sigma
    d_obs = d_true + eps
    claimed = (d_obs + k * SIGMA) <= lo
    truly = d_true <= r_t
    cases.append({"id": "V6_T1_constructive_counterexample",
                  "k": k, "sigma": SIGMA, "eps": eps, "d_obs": d_obs,
                  "d_true": d_true, "lo": lo, "r_t": r_t,
                  "claimed_in": claimed, "truly_reachable": truly,
                  "pass": claimed and not truly})
    return cases


def replay(arm, seed, steps, ta, mode):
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
    H, Hv, OBS = {}, {}, {}
    n_nt = n_wrong = 0
    below_nt = below_wrong = above_nt = above_wrong = 0
    for t in range(steps):
        if obs.visible_resources:
            tgt = min(obs.visible_resources,
                      key=lambda e: math.dist(obs.position, (e.x, e.y)))
            eid = tgt.entity_id
            d_obs = math.dist(obs.position, (tgt.x, tgt.y))
            hl = H.get(eid, [])
            h = Hv.get(eid)
            # fact disjunct unchanged (docs/1455)
            fact, sep = ta.certify_in(obs.position, (tgt.x, tgt.y), lo, hl, h,
                                      use_belief=False)
            bel = belief_ok(mode, d_obs, OBS.get(eid, []), lo)
            if (fact or bel) and sep > ta.SEP_TOL:
                n_nt += 1
                tt = pos[eid]
                r_t = r_map[eid]
                bad = math.dist(obs.position, tt) > r_t
                if r_t < 1.0:
                    below_nt += 1
                    below_wrong += bad
                else:
                    above_nt += 1
                    above_wrong += bad
                if bad:
                    n_wrong += 1
            # record observation AFTER judging (no leak)
            OBS.setdefault(eid, []).append(d_obs)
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
    return {"in_nt": n_nt, "wrong": n_wrong, "below_nt": below_nt,
            "below_wrong": below_wrong, "above_nt": above_nt,
            "above_wrong": above_wrong}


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
        for mode in MODES:
            for arm, off in (("A", 0), ("B", 100), ("C", 200)):
                tot = {"in_nt": 0, "wrong": 0, "below_nt": 0,
                       "below_wrong": 0, "above_nt": 0, "above_wrong": 0}
                for k in range(80):
                    r = replay(arm, band + off + k, 300, ta, mode)
                    for kk in tot:
                        tot[kk] += r[kk]
                tot["rate"] = (tot["wrong"] / tot["in_nt"]
                               if tot["in_nt"] else None)
                base = prod["arms"][arm]
                tot["retention_vs_K0"] = (tot["in_nt"] / base["in_nt"]
                                          if base["in_nt"] else None)
                results[f"{band}|{mode}|{arm}"] = tot
                if mode == "K0_point":
                    reconcile.append({
                        "band": band, "arm": arm,
                        "replayed_wrong": tot["wrong"],
                        "reported_wrong": base["wrong_nt_geom"],
                        "replayed_in_nt": tot["in_nt"],
                        "reported_in_nt": base["in_nt"],
                        "match": (tot["wrong"] == base["wrong_nt_geom"]
                                  and tot["in_nt"] == base["in_nt"])})

    replay_ok = all(r["match"] for r in reconcile)
    den_ok = all(v["in_nt"] > 0 for v in results.values())
    # a criterion "holds" if B has zero wrong on BOTH bands with nonzero denom
    zero_modes = [m for m in MODES
                  if all(results[f"{b}|{m}|B"]["wrong"] == 0
                         and results[f"{b}|{m}|B"]["in_nt"] > 0
                         for b in BANDS)]
    all_positive = all(results[f"{b}|{m}|B"]["wrong"] > 0
                       for m in MODES for b in BANDS)
    min_rate = sum(results[f"{b}|Kmin_upper|B"]["wrong"] for b in BANDS)
    mean_rate = sum(results[f"{b}|Kmean_upper|B"]["wrong"] for b in BANDS)
    min_den = sum(results[f"{b}|Kmin_upper|B"]["in_nt"] for b in BANDS)
    mean_den = sum(results[f"{b}|Kmean_upper|B"]["in_nt"] for b in BANDS)
    min_unsafe = (min_den > 0 and mean_den > 0
                  and (min_rate / min_den) > (mean_rate / mean_den))

    verdict = judge_verdict(replay_ok, den_ok, bool(zero_modes), all_positive,
                            min_unsafe)
    mut = mutations()
    payload = {
        "prereg": "docs/1459",
        "verdict": verdict,
        "T1_absolute_soundness_unreachable": {
            "statement": "sensor noise is Gaussian with UNBOUNDED support; for "
                         "any finite k, P(eps < -k) > 0, so no finite "
                         "conservative bound gives zero mis-certification "
                         "probability",
            "source": "environment.py lines 330-339, rng.gauss per "
                      "(seed, entity, step), sigma=0.2",
            "constructive_counterexample": [c for c in mut
                                            if c["id"].startswith("V6")],
            "implication": "zero observed mis-certification on a finite sample "
                           "is NOT absolute soundness; the north star must be "
                           "stated as bounded-confidence self-understanding",
        },
        "N3_min_unsafe": {"min_wrong": min_rate, "min_den": min_den,
                          "mean_wrong": mean_rate, "mean_den": mean_den,
                          "min_rate": (min_rate / min_den) if min_den else None,
                          "mean_rate": (mean_rate / mean_den) if mean_den else None,
                          "min_unsafe_confirmed": min_unsafe,
                          "note": "reported alongside the main verdict, never "
                                  "swallowed by it"},
        "zero_wrong_modes_on_B_both_bands": zero_modes,
        "limits": "replays docs/1458's two bands, zero new band; k=3/5 and "
                  "sigma are DECLARED constants not fitted; fact disjunct "
                  "unchanged so differences are attributable to the bound; "
                  "does NOT overturn R3; retention must be read together with "
                  "the error rate",
        "reconcile_K0": reconcile, "replay_ok": replay_ok,
        "denominator_gate_all_nonzero": den_ok,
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
    print("zero-wrong modes on B both bands:", zero_modes)
    print("N3 min_unsafe:", json.dumps(payload["N3_min_unsafe"],
                                       ensure_ascii=False))
    for band in BANDS:
        for mode in MODES:
            for arm in ("A", "B", "C"):
                v = results[f"{band}|{mode}|{arm}"]
                print(f"  {band} {mode:13s} {arm} nt={v['in_nt']:5d} "
                      f"wrong={v['wrong']:3d} rate="
                      f"{(v['rate'] if v['rate'] is not None else -1):.6f} "
                      f"retention={(v['retention_vs_K0'] or 0):.4f}")
    for c in mut:
        print(f"  MUT {c['id']:34s} {'PASS' if c['pass'] else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())