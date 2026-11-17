"""docs/1468: declare risk against an estimate of r, not against the bound lo.

docs/1467 proved (D1) that the 72.7x over-conservatism comes from a semantic
mix-up: declared risk was P(d_true > lo) while actual failure is P(d_true > r_t),
and mean lo = 0.458 vs mean r_t = 1.059.  Conservatism was counted twice.

Fix: keep lo as the ACTION threshold (so behaviour stays safe) but declare risk
against an agent-observable estimate r_hat:
    alpha = 1 - Phi((r_hat - d_obs) / sigma)

Measured hi distribution (both bands): arm B has hi pinned at the prior 6.0 in
78/80 and 75/80 lives.  So E_hi is expected to be OVER-confident -- more dangerous
than over-conservative -- and that failure must be measured, not assumed away.

Five agent-observable candidates plus one oracle ceiling:
  E_lo  = lo                        (docs/1465 baseline, known over-conservative)
  E_hi  = hi                        (expected over-confident)
  E_mid = (lo+hi)/2
  E_h   = max historical hit distance for that resource (fallback lo)
  E_mix = max(h, lo)
  E_rt  = r_t   ORACLE CEILING, diagnostic only, never a usable criterion

E_h is a PROVEN LOWER BOUND on r (a hit at distance d implies r >= d), so it is
still conservative -- it must not be expected to reach the oracle level.

The certified set is FIXED (alpha_lo <= 0.5, n=6184) because the action threshold
does not change.  So this compares honesty of self-assessment only; capacity is
unchanged and no capacity gain may be claimed.

Zero new band.  No src/world/criterion/default-flag change.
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
OUT = ROOT / "results" / "d7_risk_estimator_1468.json"
BANDS = (2301000, 2302000)
SIGMA = 0.2
BINS = ((0.0, 0.01), (0.01, 0.05), (0.05, 0.10), (0.10, 0.25),
        (0.25, 0.50), (0.50, 1.0000001))
DEV = 0.05
GAP_OK = 0.02
ECE_OK = 0.02
MIN_N = 30
CANDS = ("E_lo", "E_hi", "E_mid", "E_h", "E_mix")


def phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def r_hat(kind, lo, hi, h):
    if kind == "E_lo":
        return lo
    if kind == "E_hi":
        return hi
    if kind == "E_mid":
        return (lo + hi) / 2.0
    if kind == "E_h":
        return h if h is not None else lo
    if kind == "E_mix":
        return max(h if h is not None else lo, lo)
    raise ValueError(kind)


def judge(replay_ok, den_ok, stats, gap_lo):
    """Frozen tree, docs/1468 s5.  An over-confident bin disqualifies E1 even if
    its ECE is smallest."""
    if not replay_ok:
        return "E5_replay_fail"
    if not den_ok:
        return "E4_no_denominator"
    for s in stats:
        if (abs(s["gap"]) <= GAP_OK and s["ece"] <= ECE_OK
                and not s["overconfident_bins"]):
            return "E1_best_calibrated"
    if all(s["overconfident_bins"] or abs(s["gap"]) > abs(gap_lo)
           for s in stats):
        return "E2_all_overconfident_or_worse"
    if any(abs(s["gap"]) < abs(gap_lo) and not s["overconfident_bins"]
           for s in stats):
        return "E3_improved_but_still_off"
    return "E2_all_overconfident_or_worse"


def mutations():
    def st(gap, ece, over):
        return {"gap": gap, "ece": ece, "overconfident_bins": over}
    cases = [
        {"id": "V1_replay", "rec": False, "den": True,
         "s": [st(0.005, 0.01, [])], "gl": 0.197,
         "expected": "E5_replay_fail"},
        {"id": "V2_denominator", "rec": True, "den": False,
         "s": [st(0.005, 0.01, [])], "gl": 0.197,
         "expected": "E4_no_denominator"},
        {"id": "V3_calibrated", "rec": True, "den": True,
         "s": [st(0.005, 0.01, [])], "gl": 0.197,
         "expected": "E1_best_calibrated"},
        {"id": "V4_all_worse", "rec": True, "den": True,
         "s": [st(-0.3, 0.3, ["b"]), st(0.25, 0.25, [])], "gl": 0.197,
         "expected": "E2_all_overconfident_or_worse"},
        {"id": "V5_improved_not_there", "rec": True, "den": True,
         "s": [st(0.05, 0.05, [])], "gl": 0.197,
         "expected": "E3_improved_but_still_off"},
        {"id": "V6_overconfident_blocks_E1", "rec": True, "den": True,
         "s": [st(0.001, 0.001, ["b"])], "gl": 0.197,
         "expected": "E2_all_overconfident_or_worse"},
    ]
    for c in cases:
        c["got"] = judge(c["rec"], c["den"], c["s"], c["gl"])
        c["pass"] = c["got"] == c["expected"]
    # V7: E_h with no hits must fall back to lo
    cases.append({"id": "V7_Eh_fallback_equals_lo",
                  "pass": r_hat("E_h", 0.5, 6.0, None) == 0.5})
    # V8: hi pinned at 6.0 makes alpha vanish ->必然 over-confident
    a = 1.0 - phi((6.0 - 0.4) / SIGMA)
    cases.append({"id": "V8_hi_pinned_alpha_vanishes", "alpha": a,
                  "pass": a < 1e-6})
    return cases


def score(ev, kind):
    n = len(ev)
    alphas = []
    for e in ev:
        if e["fact"]:
            alphas.append(0.0)
        else:
            rh = (e["r_t"] if kind == "E_rt"
                  else r_hat(kind, e["lo"], e["hi"], e["h"]))
            alphas.append(1.0 - phi((rh - e["d_obs"]) / SIGMA))
    measured = sum(1 for e in ev if not e["reachable"]) / n
    abar = sum(alphas) / n
    brier = sum((1.0 - a - (1.0 if e["reachable"] else 0.0)) ** 2
                for a, e in zip(alphas, ev)) / n
    rows = []
    for i, (lo_b, hi_b) in enumerate(BINS):
        sel = [(a, e) for a, e in zip(alphas, ev) if lo_b <= a < hi_b]
        if not sel:
            continue
        nn = len(sel)
        wr = sum(1 for _, e in sel if not e["reachable"])
        rate = wr / nn
        am = sum(a for a, _ in sel) / nn
        rows.append({"bin": f"[{lo_b},{hi_b})", "n": nn, "n_wrong": wr,
                     "measured_rate": rate, "declared_mean": am,
                     "deviation": rate - am})
    ece = sum((r["n"] / n) * abs(r["deviation"]) for r in rows)
    over = [r["bin"] for r in rows if r["deviation"] > DEV]
    under = [r["bin"] for r in rows if r["deviation"] < -DEV]
    return {"candidate": kind, "n": n, "measured_rate": measured,
            "mean_declared_alpha": abar, "gap": abar - measured,
            "ece": ece, "brier": brier, "bins": rows,
            "overconfident_bins": over, "overconservative_bins": under,
            "all_bins_ge_30": all(r["n"] >= MIN_N for r in rows)}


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
                ev.append({"lo": lo, "hi": hi, "h": h, "d_obs": d_obs,
                           "r_t": r_map[eid], "fact": fact,
                           "reachable": math.dist(obs.position, pos[eid])
                                        <= r_map[eid]})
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
                ev.extend(replay(arm, band + off + k, 300, ta))
    n = len(ev)
    wrong = sum(1 for e in ev if not e["reachable"])

    stats = [score(ev, c) for c in CANDS]
    oracle = score(ev, "E_rt")
    base = stats[0]
    replay_ok = (n == 6184 and wrong == 17
                 and abs(base["mean_declared_alpha"] - 0.199982) < 1e-5)
    den_ok = n > 0 and all(s["all_bins_ge_30"] for s in stats)
    verdict = judge(replay_ok, den_ok, stats, base["gap"])
    best = min((s for s in stats if not s["overconfident_bins"]),
               key=lambda s: abs(s["gap"]), default=None)
    mut = mutations()
    payload = {
        "prereg": "docs/1468",
        "date": "2026-11-16",
        "verdict": verdict,
        "design": "ACTION threshold stays lo, so the certified set is FIXED "
                  "(n=6184); only the object that risk is declared against "
                  "changes.  Capacity is therefore UNCHANGED and no capacity "
                  "gain may be claimed.",
        "n_certified": n, "n_wrong": wrong,
        "measured_rate": (wrong / n) if n else None,
        "candidates": stats,
        "oracle_ceiling_diagnostic_only": oracle,
        "best_usable_candidate": best,
        "hi_pinned_evidence": "arm B hi == prior 6.0 in 78/80 (band 2301000) "
                              "and 75/80 (band 2302000) lives; E_hi is "
                              "therefore expected over-confident",
        "limits": "E_rt reads truth and is an ORACLE CEILING for diagnosis "
                  "only, never usable; E_h is a PROVEN LOWER BOUND on r so it "
                  "remains conservative and must not be expected to reach the "
                  "oracle; zero new band; does not overturn R3/T1/C3/D1; "
                  "calibration is honest self-assessment, NOT soundness",
        "replay_ok": replay_ok, "denominator_ok": den_ok,
        "mutations": mut, "mutations_all_pass": all(c["pass"] for c in mut),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    print("VERDICT:", verdict, "| replay_ok", replay_ok, "| den_ok", den_ok)
    print("certified n=%d wrong=%d measured=%.6f" % (n, wrong, wrong / n))
    for s in stats + [oracle]:
        tag = " (ORACLE)" if s["candidate"] == "E_rt" else ""
        print("  %-7s declared=%.6f gap=%+.6f ECE=%.6f brier=%.6f over=%s%s"
              % (s["candidate"], s["mean_declared_alpha"], s["gap"],
                 s["ece"], s["brier"], s["overconfident_bins"], tag))
    if best:
        print("BEST USABLE:", best["candidate"], "gap", best["gap"])
    for c in mut:
        print("  MUT %-32s %s" % (c["id"], "PASS" if c["pass"] else "FAIL"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())