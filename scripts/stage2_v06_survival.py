"""docs/1058 Stage2: causal-cert v0.6 on the main-line S2 harness.

Tests (1) static survival headroom (hard rule 10), (2) whether carrying
certification beliefs across a world switch breaks soundness, and whether
resetting them repairs it.  scripts-layer only; src/ and the frozen device
(multitrig1039_device.py) are NOT modified.  v0.6 agent is causal_cert_v06.py
verbatim.  The only new code is the harness glue + a reset-on-switch wrapper.

Band 2200040-2200099 (chain axis), stride 60, 3 phases.  Refuses to overwrite.
Local only, workers <= 6.  Deterministic reduction by (arm, family, s).
"""
from __future__ import annotations

import io
import json
import math
import os
import statistics
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import multitrig1039_device as D
from viability_agi.environment import ViabilityEnv, ActionType
from causal_cert_v06 import CausalCertV06Agent

PREREG = ROOT / "docs" / ("1058_预注册_Stage2_v06接主线测存活与漂移健全性_"
                          "带2200040_n60_有空间前置.md")
OUT = ROOT / "results" / "stage2_v06_2200040_20261113.json"
BAND = 2_200_040
STRIDE = 60
N = 60
FAMS = ["sparse_8", "sparse_short6"]
STATIC_FAM = "source"
TOTAL = D.TOTAL
SP = D.STEPS_PER_PHASE


def pseed(s, phase):
    return BAND + phase * STRIDE + s


def audit(claims, truth, r):
    bad = []
    for c in claims:
        tq = truth.get(c["eid"])
        if tq is None:
            continue
        d = math.hypot(c["p"][0] - tq[0], c["p"][1] - tq[1])
        ok = (d <= r) if c["claim"] == "in" else (d > r)
        if not ok:
            bad.append({"step": c["step"], "eid": c["eid"], "claim": c["claim"],
                        "d_true": round(d, 6)})
    return bad


def run_v06(family, s, protocol, reset_on_switch):
    cfg0 = D.transfer_world(family, pseed(s, 0))
    env = ViabilityEnv(cfg0)
    ag = CausalCertV06Agent(cfg0)
    ag.reset()
    obs = env.reset()
    all_claims = []
    violations = []
    steps = meals = 0
    lens_steps = 0
    for step in range(TOTAL):
        if protocol == "S" and step > 0 and step % SP == 0:
            ph = step // SP
            D.switch_phase(env, family, pseed(s, ph))
            obs = env._observe()
            if reset_on_switch:
                # clear world-content beliefs keyed by eid; body kept.
                ag.obs.clear(); ag.regions.clear(); ag.regions_in.clear()
                ag.remaining.clear(); ag.consumed.clear(); ag.miss_points.clear()
                ag.last_visible.clear(); ag.last_invisible.clear()
                ag.known.clear(); ag.lens_budget.clear(); ag.lens_plan = None
                ag.claims = []
        if not obs.alive:
            break
        # snapshot claims before this step's act (act appends new claims)
        n_before = len(ag.claims)
        action = ag.act(obs)
        new_claims = ag.claims[n_before:]
        truth = {e.entity_id: (e.x, e.y) for e in env.config.resources}
        all_claims.extend(new_claims)
        violations.extend(audit(new_claims, truth, float(env.config.interaction_radius)))
        headroom_ok = obs.energy < env.config.max_energy
        sr = env.step(action)
        if action.kind == ActionType.FORAGE:
            eid = sr.info.get("consumed_resource_id")
            landed = eid is not None
            gain = float(sr.info.get("energy_gained", 0.0))
            if landed:
                meals += 1
            ag.bite(tuple(obs.position), landed, eid, obs.step, gain, headroom_ok)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    alive = int(steps >= TOTAL and obs.alive)
    ls = ag.lens_stats()
    return {"arm": "D6r" if reset_on_switch else "D6", "protocol": protocol,
            "family": family, "s": s, "alive": alive, "steps": steps,
            "meals": meals, "energy_end": round(float(obs.energy), 4),
            "n_cert_in": ag.n_cert_in, "n_cert_out": ag.n_cert_out,
            "n_claims": len(all_claims), "n_violations": len(violations),
            "violations_sample": violations[:10],
            "lens_attempts": ls["n_attempts"],
            "lens_separated": ls["n_separated_ge_1p4"],
            "lens_both_landed": ls["n_both_landed_separated"],
            "lens_steps": ls["n_lens_steps"]}


def run_v015(family, s, protocol):
    cfg0 = D.transfer_world(family, pseed(s, 0))
    env = ViabilityEnv(cfg0)
    ag = D.CuriosityAgent(cfg0, **D.V015)
    ag.reset()
    obs = env.reset()
    steps = meals = 0
    for step in range(TOTAL):
        if protocol == "S" and step > 0 and step % SP == 0:
            D.switch_phase(env, family, pseed(s, step // SP))
            obs = env._observe()
        if not obs.alive:
            break
        a = ag.act(obs)
        sr = env.step(a)
        ag.learn_step(a, sr.info, sr.observation)
        if float(sr.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    return {"arm": "v015", "protocol": protocol, "family": family, "s": s,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "meals": meals, "energy_end": round(float(obs.energy), 4)}


def run_oracle(family, s, protocol):
    cfg0 = D.transfer_world(family, pseed(s, 0))
    env = ViabilityEnv(cfg0)
    obs = env.reset()
    steps = meals = 0
    for step in range(TOTAL):
        if protocol == "S" and step > 0 and step % SP == 0:
            D.switch_phase(env, family, pseed(s, step // SP))
            obs = env._observe()
        if not obs.alive:
            break
        a = D._oracle_pick(env, env._state)
        sr = env.step(a)
        if float(sr.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    return {"arm": "oracle", "protocol": protocol, "family": family, "s": s,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "meals": meals, "energy_end": round(float(obs.energy), 4)}


def worker(task):
    kind, family, s, protocol = task
    if kind == "D6":
        return run_v06(family, s, protocol, False)
    if kind == "D6r":
        return run_v06(family, s, protocol, True)
    if kind == "v015":
        return run_v015(family, s, protocol)
    if kind == "oracle":
        return run_oracle(family, s, protocol)
    raise ValueError(kind)


def mcnemar(pairs):
    n = len(pairs)
    b = sum(1 for x, y in pairs if x == 1 and y == 0)
    c = sum(1 for x, y in pairs if x == 0 and y == 1)
    delta = (b - c) / n
    se = math.sqrt((b + c) / n / n)
    z = 1.959963984540054
    return {"n": n, "b": b, "c": c, "delta_pp": round(delta * 100, 4),
            "ci95_pp": [round((delta - z * se) * 100, 4),
                        round((delta + z * se) * 100, 4)]}


def mean_alive(rows, arm, fam, proto):
    g = [r["alive"] for r in rows
         if r["arm"] == arm and r["family"] == fam and r["protocol"] == proto]
    return round(sum(g) / len(g), 4) if g else None


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1058 must be on disk first"
    assert D.device_anchor_ok() if hasattr(D, "device_anchor_ok") else True
    t0 = time.time()
    tasks = []
    for fam in FAMS:
        for s in range(N):
            tasks += [("D6", fam, s, "S"), ("D6r", fam, s, "S"),
                      ("D6", fam, s, "T"), ("v015", fam, s, "S"),
                      ("v015", fam, s, "T"), ("oracle", fam, s, "S"),
                      ("oracle", fam, s, "T")]
    for s in range(N):
        tasks += [("D6", STATIC_FAM, s, "T"), ("v015", STATIC_FAM, s, "T"),
                  ("oracle", STATIC_FAM, s, "T")]
    with Pool(6) as pool:
        rows = pool.map(worker, tasks, chunksize=8)
    rows.sort(key=lambda r: (r["arm"], r["family"], r["protocol"], r["s"]))

    # ---- gates ----------------------------------------------------------------
    def viol(arm, fam, proto):
        return sum(r["n_violations"] for r in rows
                   if r["arm"] == arm and r["family"] == fam and r["protocol"] == proto)

    def claims(arm, fam, proto):
        return sum(r["n_claims"] for r in rows
                   if r["arm"] == arm and r["family"] == fam and r["protocol"] == proto)

    gates = {}
    static_sound = all(viol("D6", f, "T") == 0 for f in FAMS + [STATIC_FAM])
    gates["G_static_sound"] = {"pass": static_sound,
                               "violations": {f: viol("D6", f, "T")
                                              for f in FAMS + [STATIC_FAM]}}
    headroom = {}
    for fam in FAMS + [STATIC_FAM]:
        o = mean_alive(rows, "oracle", fam, "T")
        d = mean_alive(rows, "v015", fam, "T")
        pairs = []
        om = {r["s"]: r["alive"] for r in rows
              if r["arm"] == "oracle" and r["family"] == fam and r["protocol"] == "T"}
        dm = {r["s"]: r["alive"] for r in rows
              if r["arm"] == "v015" and r["family"] == fam and r["protocol"] == "T"}
        pairs = [(om[s], dm[s]) for s in sorted(om)]
        mc = mcnemar(pairs)
        headroom[fam] = {"oracle_T": o, "v015_T": d,
                         "gap_pp": round((o - d) * 100, 4) if o is not None and d is not None else None,
                         "oracle_minus_v015": mc,
                         "has_space": bool(mc["ci95_pp"][0] > 0 and (o - d) >= 0.05)}
    gates["G_headroom"] = headroom
    drift = {}
    for fam in FAMS:
        drift[fam] = {"D6_S_violations": viol("D6", fam, "S"),
                      "D6_S_claims": claims("D6", fam, "S"),
                      "D6r_S_violations": viol("D6r", fam, "S"),
                      "D6r_S_claims": claims("D6r", fam, "S")}
    gates["G_drift_sound"] = drift

    # zero-drift: rerun 5 D6_T worlds
    drift_bad = []
    idx = {(r["arm"], r["family"], r["protocol"], r["s"]):
           json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows}
    for s in range(5):
        again = run_v06(FAMS[0], s, "T", False)
        k = ("D6", FAMS[0], "T", s)
        if json.dumps(again, sort_keys=True, ensure_ascii=False) != idx[k]:
            drift_bad.append(s)
    gates["G_zero_drift"] = {"pass": not drift_bad, "n": 5, "mismatch": drift_bad}

    # ---- verdict tree (docs/1058 s5), first match -----------------------------
    if not static_sound:
        verdict = "static_unsound_refuted"
    elif any(drift[f]["D6_S_violations"] > 0 and drift[f]["D6r_S_violations"] == 0
             for f in FAMS):
        verdict = "drift_breaks_certification_reset_repairs"
    elif all(drift[f]["D6_S_violations"] == 0 for f in FAMS):
        verdict = "drift_certification_sound_carry"
    else:
        verdict = "underpowered_stage2"

    # survival endpoint (descriptive per family; judged only where has_space)
    survival = {}
    for fam in FAMS + [STATIC_FAM]:
        d6t = {r["s"]: r["alive"] for r in rows
               if r["arm"] == "D6" and r["family"] == fam and r["protocol"] == "T"}
        vt = {r["s"]: r["alive"] for r in rows
              if r["arm"] == "v015" and r["family"] == fam and r["protocol"] == "T"}
        mc = mcnemar([(d6t[s], vt[s]) for s in sorted(d6t)])
        survival[fam] = {"D6_T": mean_alive(rows, "D6", fam, "T"),
                         "v015_T": mean_alive(rows, "v015", fam, "T"),
                         "D6_minus_v015_T": mc,
                         "has_space": headroom[fam]["has_space"]}
        if headroom[fam]["has_space"]:
            if mc["ci95_pp"][0] > 0:
                survival[fam]["judgment"] = "certification_survival_gain_static"
            elif mc["ci95_pp"][1] < 0:
                survival[fam]["judgment"] = "certification_survival_harm_static"
            else:
                survival[fam]["judgment"] = "survival_undecided_static"
        else:
            survival[fam]["judgment"] = "no_headroom_descriptive_only"

    # carry-vs-reset survival (descriptive)
    carry_reset = {}
    for fam in FAMS:
        carry_reset[fam] = {
            "D6_S": mean_alive(rows, "D6", fam, "S"),
            "D6r_S": mean_alive(rows, "D6r", fam, "S"),
            "v015_S": mean_alive(rows, "v015", fam, "S"),
            "oracle_S": mean_alive(rows, "oracle", fam, "S")}

    payload = {
        "probe": "stage2_v06_survival", "prereg": "docs/1058",
        "verdict": verdict, "verdict_tree": "docs/1058 s5 first match frozen",
        "band": [BAND, BAND + N - 1], "stride": STRIDE, "n": N,
        "src_modified": False, "baseline_unchanged": True,
        "truth_used_for_scoring_only": True,
        "gates": gates, "survival_static": survival,
        "carry_vs_reset_drift_descriptive": carry_reset,
        "no_framework_success_claim": True,
        "per_life": rows, "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("=== gates ===")
    print("static_sound:", static_sound)
    for fam in FAMS + [STATIC_FAM]:
        h = headroom[fam]
        print(f"headroom {fam}: oracle {h['oracle_T']} v015 {h['v015_T']} "
              f"gap {h['gap_pp']}pp has_space {h['has_space']}")
    for fam in FAMS:
        print(f"drift {fam}: {drift[fam]}")
    print("zero_drift:", gates["G_zero_drift"])
    print("\n=== survival (static) ===")
    for fam in FAMS + [STATIC_FAM]:
        s = survival[fam]
        print(f"  {fam}: D6 {s['D6_T']} v015 {s['v015_T']} "
              f"Δ {s['D6_minus_v015_T']['delta_pp']}pp "
              f"CI {s['D6_minus_v015_T']['ci95_pp']} -> {s['judgment']}")
    print("\n=== carry vs reset (drift, descriptive) ===")
    print(json.dumps(carry_reset, ensure_ascii=False))
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())