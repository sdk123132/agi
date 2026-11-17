"""docs/1466: the over-conservatism comes from the THRESHOLD, not from sigma_d.

docs/1465 s5 claimed the radial component of a 2-D Gaussian has spread SMALLER
than sigma.  That is wrong.  For eps ~ N(0, sigma^2 I2) and any unit vector u,
the projection u.eps has standard deviation EXACTLY sigma.  So sigma_d = sigma is
correct to first order, and a Monte-Carlo check below verifies it.

The real cause: declared risk is P(d_true > lo), while actual failure is
P(d_true > r_t).  The bracket lower bound lo (~0.5-0.64) is far below the true
per-resource radius r_t (in [0.6,1.6], mean ~1.1), so "exceeds lo" is much easier
than "exceeds r_t" => declared risk systematically exceeds the measured rate.

Three accountings, all diagnostic, criterion unchanged:
  A_lo : 1 - Phi((lo   - d_obs)/sigma)   agent-observable (docs/1465 original)
  A_rt : 1 - Phi((r_t  - d_obs)/sigma)   ORACLE -- reads truth, NOT usable
  measured: frequency of not-reachable

A_rt is an oracle diagnostic only.  It must never be presented as a capability.

If confirmed, the fix is NOT to change sigma_d but to declare risk against an
estimate of r rather than against the conservative lower bound lo -- otherwise
conservatism is counted twice.

Zero new band.  No src/world/criterion/flag change.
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
OUT = ROOT / "results" / "d7_threshold_diag_1466.json"
BANDS = (2301000, 2302000)
SIGMA = 0.2
MC_N = 100000


def phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def judge(replay_ok, n_ok, gap_lo, gap_rt, lo_ge_share):
    if not replay_ok:
        return "D5_replay_fail"
    if not n_ok:
        return "D4_no_denominator"
    if lo_ge_share > 0.5:
        return "D3_lo_ge_rt_dominant"
    if gap_rt <= 0.02 and gap_lo > 0.10:
        return "D1_threshold_is_the_cause"
    if gap_rt > 0.02:
        return "D2_threshold_not_sufficient"
    return "D2_threshold_not_sufficient"


def mc_projection_check():
    """V6: the projection of an isotropic 2-D Gaussian onto ANY unit vector has
    standard deviation exactly sigma.  Verifies docs/1465 s5 was wrong."""
    rng = random.Random(20261116)
    vals = []
    for _ in range(MC_N):
        ex = rng.gauss(0.0, SIGMA)
        ey = rng.gauss(0.0, SIGMA)
        th = rng.uniform(0.0, 2.0 * math.pi)
        vals.append(ex * math.cos(th) + ey * math.sin(th))
    m = sum(vals) / len(vals)
    sd = math.sqrt(sum((v - m) ** 2 for v in vals) / (len(vals) - 1))
    rel = abs(sd - SIGMA) / SIGMA
    return {"n": MC_N, "sample_sd": sd, "sigma": SIGMA,
            "relative_error": rel, "pass": rel < 0.02,
            "conclusion": "radial projection sd == sigma; sigma_d = sigma is "
                          "correct to first order; docs/1465 s5 was WRONG"}


def mutations(gap_lo, gap_rt, lo_ge_share):
    cases = [
        {"id": "V1_replay", "rec": False, "n": True, "gl": 0.197, "gr": 0.005,
         "sh": 0.0, "expected": "D5_replay_fail"},
        {"id": "V2_no_events", "rec": True, "n": False, "gl": 0.197,
         "gr": 0.005, "sh": 0.0, "expected": "D4_no_denominator"},
        {"id": "V3_threshold_cause", "rec": True, "n": True, "gl": 0.197,
         "gr": 0.005, "sh": 0.0, "expected": "D1_threshold_is_the_cause"},
        {"id": "V4_not_sufficient", "rec": True, "n": True, "gl": 0.197,
         "gr": 0.08, "sh": 0.0, "expected": "D2_threshold_not_sufficient"},
        {"id": "V5_lo_ge_dominant", "rec": True, "n": True, "gl": 0.197,
         "gr": 0.005, "sh": 0.7, "expected": "D3_lo_ge_rt_dominant"},
    ]
    for c in cases:
        c["got"] = judge(c["rec"], c["n"], c["gl"], c["gr"], c["sh"])
        c["pass"] = c["got"] == c["expected"]
    mc = mc_projection_check()
    cases.append({"id": "V6_projection_sd_equals_sigma", **mc})
    return cases


def replay(arm, seed, steps, ta):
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
    ev = []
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
            if sep > ta.SEP_TOL and (fact or d_obs <= lo):
                r_t = r_map[eid]
                reach = math.dist(obs.position, pos[eid]) <= r_t
                ev.append({"lo": lo, "d_obs": d_obs, "r_t": r_t,
                           "reachable": reach, "fact": fact})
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
    return ev


def main():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "ta", ROOT / "scripts" / "e_h7_2_three_arm.py")
    ta = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ta)

    ev = []
    for band in BANDS:
        for arm, off in (("A", 0), ("B", 100), ("C", 200)):
            for k in range(80):
                for e in replay(arm, band + off + k, 300, ta):
                    e["band"] = band
                    e["arm"] = arm
                    ev.append(e)
    n = len(ev)
    wrong = sum(1 for e in ev if not e["reachable"])
    measured = wrong / n if n else None
    # fact-disjunct events carry conf=1 (alpha=0) in both accountings
    a_lo = sum(0.0 if e["fact"] else 1.0 - phi((e["lo"] - e["d_obs"]) / SIGMA)
               for e in ev) / n if n else None
    a_rt = sum(0.0 if e["fact"] else 1.0 - phi((e["r_t"] - e["d_obs"]) / SIGMA)
               for e in ev) / n if n else None
    lo_ge = sum(1 for e in ev if e["lo"] >= e["r_t"]) / n if n else None
    gap_lo = (a_lo - measured) if n else None
    gap_rt = (a_rt - measured) if n else None
    mean_lo = sum(e["lo"] for e in ev) / n if n else None
    mean_rt = sum(e["r_t"] for e in ev) / n if n else None

    replay_ok = (n == 6184 and wrong == 17
                 and a_lo is not None and abs(a_lo - 0.199982) < 1e-5)
    verdict = judge(replay_ok, n > 0, gap_lo or 1.0, gap_rt or 1.0, lo_ge or 0.0)
    mut = mutations(gap_lo or 0.0, gap_rt or 0.0, lo_ge or 0.0)
    payload = {
        "prereg": "docs/1466",
        "date": "2026-11-16",
        "verdict": verdict,
        "correction": "docs/1465 s5 was WRONG: the radial projection of an "
                      "isotropic 2-D Gaussian has sd EXACTLY sigma, so "
                      "sigma_d = sigma is correct to first order (Monte-Carlo "
                      "verified).  The over-conservatism comes from the "
                      "THRESHOLD: declared risk is P(d_true > lo) while actual "
                      "failure is P(d_true > r_t), and lo << r_t.",
        "n_certified": n, "n_wrong": wrong, "measured_rate": measured,
        "mean_lo": mean_lo, "mean_r_t": mean_rt,
        "A_lo_declared_mean": a_lo, "A_lo_gap": gap_lo,
        "A_rt_declared_mean_ORACLE": a_rt, "A_rt_gap": gap_rt,
        "A_rt_is_oracle_not_usable": True,
        "lo_ge_rt_share": lo_ge,
        "limits": "A_rt reads the true radius and is an ORACLE DIAGNOSTIC only, "
                  "never a usable criterion; this round attributes the cause, "
                  "it does NOT fix calibration; zero new band; does not "
                  "overturn R3 or T1",
        "implication_if_D1": "the fix is to declare risk against an estimate of "
                             "r, not against the conservative lower bound lo; "
                             "using lo double-counts conservatism",
        "replay_ok": replay_ok,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("VERDICT:", verdict, "| replay_ok", replay_ok)
    print("n=%d wrong=%d measured=%.6f" % (n, wrong, measured or -1))
    print("mean_lo=%.6f mean_r_t=%.6f lo>=r_t share=%.4f"
          % (mean_lo or -1, mean_rt or -1, lo_ge or -1))
    print("A_lo declared=%.6f gap=%+.6f" % (a_lo or -1, gap_lo or 0))
    print("A_rt declared=%.6f gap=%+.6f  (ORACLE diagnostic)"
          % (a_rt or -1, gap_rt or 0))
    for c in mut:
        print("  MUT %-34s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    mc = [c for c in mut if c["id"].startswith("V6")][0]
    print("  MC projection sd=%.6f vs sigma=%.3f rel_err=%.4f"
          % (mc["sample_sd"], mc["sigma"], mc["relative_error"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())