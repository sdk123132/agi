"""Falsify docs/958's claim that an active miss gives tau an UPPER bound.

docs/958 §2 asserts: "miss at known distance d > r proves tau <= d - r".
The device's own pre-existing docstring (mechlearn.py:246) says the opposite:
"a miss forces r - tau <= d", i.e. tau >= r - d -- a LOWER bound.

This probe settles it with a real environment, not algebra alone:
  A. algebraic counterexample to the exact scenario in docs/958 §4 test 2
  B. a real world with large sensor noise: at every deliberate miss, compare the
     claimed upper bound (d_obs - r_true) against the ACTUAL observation
     deviation |d_obs - d_true|. If the deviation exceeds the claim, the world
     itself is a counterexample and the bracket excludes the truth.
  C. did the in-place src edit at 16:04-16:07 change the certified v0.4 numbers?
     Offline rejudge of both bands against the recorded artifacts.

No src is modified. Part B runs new worlds in a PROBE band (2195000-2195019),
which is a feasibility probe, not a certification.
"""

from __future__ import annotations

import dataclasses
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechLearner, transitions_from_log  # noqa: E402
from viability_agi.chain.mechanism import holds, width  # noqa: E402
from viability_agi.environment import Action, ViabilityEnv  # noqa: E402
from viability_agi.perturbations import make_world  # noqa: E402

TOL = 1e-9
PROBE_BAND = 2195000
N_PROBE = 20


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def part_a():
    """docs/958 §4 test 2: hit at 3.0, active miss at 6.0 -> claims tau in [0,3]."""
    hit_d, miss_d = 3.0, 6.0
    feasible = []
    for r in (3.0, 3.5, 4.0):
        for tau in (0.0, 3.0, 10.0, 100.0, 1e6):
            # the device's own implication rules, mechlearn.py:246
            ok_hit = r + tau >= hit_d - TOL
            ok_miss = r - tau <= miss_d + TOL
            if ok_hit and ok_miss:
                feasible.append({"r": r, "tau": tau})
    claimed_hi = miss_d - hit_d  # what docs/958 computes: d - r_lo, r_lo = max_hit
    excluded = [f for f in feasible if f["tau"] > claimed_hi + TOL]
    return {
        "scenario": "docs/958 §4 test 2: hit at d_obs=3.0, active miss at d_obs=6.0",
        "claimed_tau_bracket": [0.0, claimed_hi],
        "implication_rules_used": "hit at d: r+tau>=d ; miss at d: r-tau<=d (mechlearn.py:246)",
        "feasible_pairs": feasible,
        "feasible_pairs_excluded_by_claim": excluded,
        "claim_refuted": bool(excluded),
        "explicit_counterexample": {"r": 3.0, "tau": 100.0,
                                    "why": "true distance 6.5>r=3 so the bite misses; observed "
                                           "distance 6.0 needs deviation 0.5<=tau=100. The hit at "
                                           "d_obs=3.0 needs true distance<=3, e.g. 2.5, deviation "
                                           "0.5<=100. Both events hold with tau=100."},
    }


def nearest_observed(obs):
    if not obs.visible_resources:
        return None
    return min(obs.visible_resources, key=lambda e: dist(obs.position, (e.x, e.y)))


def nearest_true(env, pos):
    best = None
    for res in env.config.resources:
        if env.resource_remaining(res.entity_id) <= 0:
            continue
        d = dist(pos, (res.x, res.y))
        if best is None or d < best[0]:
            best = (d, res.entity_id)
    return best


def part_b():
    """Real worlds driven by the certified ChainAgent; deliberate approach-and-test.

    Run at the project's OWN noise level (0.2) as well as a stress level, because a
    counterexample at sigma=0.2 falsifies the claim in the world the device is
    actually certified on, not just in an exotic one.
    """
    from viability_agi.chain import ChainAgent, ChainLearner

    rows = []
    for sigma in (0.2, 1.0):
        for seed in range(PROBE_BAND, PROBE_BAND + N_PROBE):
            cfg = dataclasses.replace(make_world(seed), sensor_noise_std=sigma)
            env = ViabilityEnv(cfg)
            agent = ChainAgent(ChainLearner(vocabulary="full"), mode="probe", seed=seed)
            agent.reset()
            obs = env.reset()
            r_true = cfg.interaction_radius
            events = []
            for _ in range(300):
                if not obs.alive:
                    break
                act = agent.act(obs)
                pre_pos = obs.position
                tgt = nearest_observed(obs)
                d_obs = dist(pre_pos, (tgt.x, tgt.y)) if tgt is not None else None
                truth = nearest_true(env, pre_pos)
                d_true = truth[0] if truth else None
                res = env.step(act)
                if act.kind.value == "forage" and d_obs is not None and d_true is not None:
                    events.append({
                        "seed": seed, "sigma": sigma, "step": obs.step,
                        "d_obs": d_obs, "d_true": d_true,
                        "landed": res.info.get("consumed_resource_id") is not None,
                        "deviation": abs(d_obs - d_true), "r_true": r_true,
                    })
                obs = res.observation

            hits = [e for e in events if e["landed"]]
            misses = [e for e in events if not e["landed"]]
            active = [e for e in misses if e["d_obs"] > r_true + TOL]
            if not hits or not active:
                rows.append({"seed": seed, "sigma": sigma, "n_forage": len(events),
                             "n_hits": len(hits), "n_active_misses_beyond_r": len(active),
                             "skipped": "need both a hit and a miss beyond r_true"})
                continue

            learner = MechLearner()
            for e in hits:
                learner.record_active_exploration(e["d_obs"], miss=False)
            for e in active:
                learner.record_active_exploration(e["d_obs"], miss=True)
            tau = learner.params.get("sensor_tolerance")

            max_dev = max(e["deviation"] for e in events)
            violations = [e for e in active
                          if e["deviation"] > (e["d_obs"] - r_true) + TOL]
            worst = max(violations,
                        key=lambda e: e["deviation"] - (e["d_obs"] - r_true)) if violations else None
            rows.append({
                "seed": seed, "sigma": sigma, "n_forage": len(events),
                "n_hits": len(hits), "n_misses": len(misses),
                "n_active_misses_beyond_r": len(active), "r_true": r_true,
                "reported_tau": [tau.lo, tau.hi if math.isfinite(tau.hi) else "inf"],
                "reported_tau_finite_hi": math.isfinite(tau.hi),
                "max_actual_deviation": max_dev,
                "truth_outside_reported_bracket": (math.isfinite(tau.hi)
                                                   and max_dev > tau.hi + TOL),
                "n_claim_violations": len(violations),
                "worst_violation": worst,
            })

    scored = [r for r in rows if "reported_tau" in r]
    n_finite = sum(r["reported_tau_finite_hi"] for r in scored)
    n_unsound = sum(r["truth_outside_reported_bracket"] for r in scored)
    inverted = [r for r in scored
                if r["reported_tau_finite_hi"]
                and r["reported_tau"][0] > r["reported_tau"][1] + TOL]
    by_sigma = {}
    for s in (0.2, 1.0):
        sr = [r for r in scored if r["sigma"] == s]
        by_sigma[str(s)] = {
            "n_worlds_scored": len(sr),
            "n_reporting_finite_tau_hi": sum(r["reported_tau_finite_hi"] for r in sr),
            "n_truth_outside_bracket": sum(r["truth_outside_reported_bracket"] for r in sr),
            "n_claim_violations": sum(r["n_claim_violations"] for r in sr),
            "n_inverted_bracket": sum(
                1 for r in sr if r["reported_tau_finite_hi"]
                and r["reported_tau"][0] > r["reported_tau"][1] + TOL),
        }
    return {
        "probe_band": [PROBE_BAND, PROBE_BAND + N_PROBE - 1],
        "agent": "ChainAgent(mode=probe) — the certified v0.3 device",
        "n_worlds_scored": len(scored),
        "n_worlds_skipped": len(rows) - len(scored),
        "n_worlds_reporting_finite_tau_hi": n_finite,
        "n_worlds_where_truth_lies_outside_reported_bracket": n_unsound,
        "n_worlds_with_inverted_bracket": len(inverted),
        "inverted_bracket_seeds": [(r["sigma"], r["seed"], r["reported_tau"]) for r in inverted],
        "total_claim_violations": sum(r["n_claim_violations"] for r in scored),
        "by_sigma": by_sigma,
        "verdict": ("active_miss_upper_bound_REFUTED" if n_unsound > 0
                    else "no_counterexample_found_in_this_probe"),
        "worlds": rows,
    }


def part_c():
    """Rejudge the certified bands with the CURRENT src; compare to the artifact."""
    out = {}
    for band, logdir in ((2193000, "logs/chain_mech_2193000"),
                         (2194000, "logs/chain_mech_2194000")):
        art = None
        for name in (f"chain_mech_{band}_v040_20261112.json",
                     f"chain_mech_{band}_v040_20261112_backup.json"):
            p = ROOT / "results" / name
            if p.exists():
                art = json.loads(p.read_text(encoding="utf-8"))
                src = name
                break
        if art is None:
            out[band] = {"error": "no artifact"}
            continue
        learner = MechLearner.from_dict(art["learner"])
        cov = correct = pts = 0
        wsum = 0.0
        for seed in range(band + 60, band + 100):
            p = ROOT / logdir / f"life_{seed}.jsonl"
            if not p.exists():
                continue
            for t in transitions_from_log(p):
                b = learner.predict(t.pre, t.action)
                if b is None:
                    continue
                cov += 1
                w = width(b)
                wsum += w
                pts += (w <= TOL)
                correct += holds(b, t.post)
        rec = art["validation"]
        now = {"coverage": cov, "correct": correct, "errors": cov - correct,
               "width_sum": round(wsum, 6),
               "point_fraction": round(pts / max(1, cov), 6)}
        keys = ("coverage", "correct", "errors", "width_sum", "point_fraction")
        diff = {}
        for k in keys:
            rv = rec.get(k)
            if rv is None:
                continue
            if isinstance(rv, float) or isinstance(now[k], float):
                same = abs(float(rv) - float(now[k])) <= 1e-6
            else:
                same = rv == now[k]
            if not same:
                diff[k] = {"recorded": rv, "recomputed_now": now[k]}
        out[band] = {"source_artifact": src, "recorded": {k: rec.get(k) for k in keys},
                     "recomputed_with_current_src": now, "differences": diff,
                     "unchanged": not diff}
    return out


def main():
    a = part_a()
    print("=== A. algebraic counterexample to docs/958 §4 test 2")
    print("   claimed tau bracket:", a["claimed_tau_bracket"])
    print("   feasible (r,tau) pairs excluded by the claim:",
          len(a["feasible_pairs_excluded_by_claim"]))
    print("   claim_refuted:", a["claim_refuted"])

    b = part_b()
    print("\n=== B. real worlds driven by ChainAgent(probe), band", b["probe_band"])
    print("   worlds scored:", b["n_worlds_scored"], " skipped:", b["n_worlds_skipped"])
    print("   worlds reporting a FINITE tau upper bound:", b["n_worlds_reporting_finite_tau_hi"])
    print("   worlds where the truth lies OUTSIDE that bracket:",
          b["n_worlds_where_truth_lies_outside_reported_bracket"])
    print("   total claim violations:", b["total_claim_violations"])
    print("   worlds with an INVERTED (empty) tau bracket:", b["n_worlds_with_inverted_bracket"])
    for s, seed, br in b["inverted_bracket_seeds"]:
        print(f"      sigma={s} seed {seed}: lo={br[0]:.6f} > hi={br[1]:.6f}")
    print("   by sigma:", json.dumps(b["by_sigma"], ensure_ascii=False))
    for r in b["worlds"]:
        if "reported_tau" not in r:
            continue
        print(f"   sigma={r['sigma']} seed {r['seed']}: tau={r['reported_tau']} "
              f"max_dev={r['max_actual_deviation']:.4f} "
              f"violations={r['n_claim_violations']}")
        if r["worst_violation"]:
            w = r["worst_violation"]
            print(f"      worst: step {w['step']} d_obs={w['d_obs']:.4f} "
                  f"d_true={w['d_true']:.4f} dev={w['deviation']:.4f} "
                  f"claimed_hi={w['d_obs'] - w['r_true']:.4f}")
    print("   verdict:", b["verdict"])

    c = part_c()
    print("\n=== C. certified bands rejudged with CURRENT src")
    for band, d in c.items():
        if "error" in d:
            print("  ", band, d["error"])
            continue
        print(f"   {band}: unchanged={d['unchanged']} "
              f"correct={d['recomputed_with_current_src']['correct']}"
              f"/{d['recomputed_with_current_src']['coverage']} "
              f"width_sum={d['recomputed_with_current_src']['width_sum']}")
        if d["differences"]:
            print("      DIFF:", json.dumps(d["differences"], ensure_ascii=False))

    out = ROOT / "results/chain_tau_upperbound_falsify_20261112.json"
    out.write_text(json.dumps({"A_algebraic": a, "B_real_worlds": b,
                               "C_certified_rejudge": c}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print("\nwrote", out.name)


if __name__ == "__main__":
    main()