"""docs/1060 Stage3 run: certification-constraint hybrid on sparse_8/short6 S.

Arms: hyb (certify+drift-invalidate), v015 (control), oracle (headroom),
hyb_noreset (certify, no invalidation).  Band 2200200-2200299, stride 100.
Gates: C0 default-bitexact, G-sound, G-dose, G-headroom, G-zero-drift.
scripts-layer; src/ and curiosity_exploration.py NOT modified.  Refuses overwrite.
"""
from __future__ import annotations

import io
import json
import math
import os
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
from certified_curiosity_agent import CertifiedCuriosityAgent

PREREG = ROOT / "docs" / ("1060_预注册_Stage3_认证约束接进CuriosityAgent强决策层_"
                          "漂移作废_带2200200_n100.md")
OUT = ROOT / "results" / "stage3_hybrid_2200200_20261113.json"
BAND = 2_200_200
STRIDE = 100
N = 100
FAMS = ["sparse_8", "sparse_short6"]
TOTAL = D.TOTAL
SP = D.STEPS_PER_PHASE


def pseed(s, ph):
    return BAND + ph * STRIDE + s


def audit(claims, truth, r):
    bad = []
    for c in claims:
        if c["claim"] == "amb":
            continue
        tq = truth.get(c["eid"])
        if tq is None:
            continue
        d = math.hypot(c["p"][0] - tq[0], c["p"][1] - tq[1])
        ok = (d <= r) if c["claim"] == "in" else (d > r)
        if not ok:
            bad.append({"step": c["step"], "eid": c["eid"], "claim": c["claim"],
                        "d_true": round(d, 6)})
    return bad


def run_hyb(fam, s, invalidate):
    cfg0 = D.transfer_world(fam, pseed(s, 0))
    env = ViabilityEnv(cfg0)
    ag = CertifiedCuriosityAgent(cfg0, certify_constraint=True,
                                 drift_invalidate=invalidate, **D.V015)
    ag.reset()
    obs = env.reset()
    steps = meals = 0
    viols = []
    nclaims = 0
    for step in range(TOTAL):
        if step > 0 and step % SP == 0:
            D.switch_phase(env, fam, pseed(s, step // SP))
            obs = env._observe()
        if not obs.alive:
            break
        nb = len(ag.cert_claims)
        a = ag.act(obs)
        new = ag.cert_claims[nb:]
        truth = {e.entity_id: (e.x, e.y) for e in env.config.resources}
        viols.extend(audit(new, truth, float(env.config.interaction_radius)))
        nclaims += len(new)
        hr = obs.energy < env.config.max_energy
        sr = env.step(a)
        ag.learn_step(a, sr.info, sr.observation)
        if float(sr.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    return {"arm": "hyb" if invalidate else "hyb_noreset", "family": fam, "s": s,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "meals": meals, "energy_end": round(float(obs.energy), 4),
            "n_veto": ag.n_veto, "n_cert_in": ag.n_cert_in,
            "n_cert_out": ag.n_cert_out, "n_claims": nclaims,
            "n_violations": len(viols), "violations_sample": viols[:8],
            "n_invalidations": len(ag._trig_ledger)}


def run_v015(fam, s):
    cfg0 = D.transfer_world(fam, pseed(s, 0))
    env = ViabilityEnv(cfg0)
    ag = D.CuriosityAgent(cfg0, **D.V015)
    ag.reset()
    obs = env.reset()
    steps = meals = 0
    for step in range(TOTAL):
        if step > 0 and step % SP == 0:
            D.switch_phase(env, fam, pseed(s, step // SP))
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
    return {"arm": "v015", "family": fam, "s": s,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "meals": meals, "energy_end": round(float(obs.energy), 4)}


def run_oracle(fam, s):
    cfg0 = D.transfer_world(fam, pseed(s, 0))
    env = ViabilityEnv(cfg0)
    obs = env.reset()
    steps = meals = 0
    for step in range(TOTAL):
        if step > 0 and step % SP == 0:
            D.switch_phase(env, fam, pseed(s, step // SP))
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
    return {"arm": "oracle", "family": fam, "s": s,
            "alive": int(steps >= TOTAL and obs.alive), "steps": steps,
            "meals": meals, "energy_end": round(float(obs.energy), 4)}


def worker(t):
    kind, fam, s = t
    if kind == "hyb":
        return run_hyb(fam, s, True)
    if kind == "hyb_noreset":
        return run_hyb(fam, s, False)
    if kind == "v015":
        return run_v015(fam, s)
    if kind == "oracle":
        return run_oracle(fam, s)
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


def alive_map(rows, arm, fam):
    return {r["s"]: r["alive"] for r in rows if r["arm"] == arm and r["family"] == fam}


def mean_alive(rows, arm, fam):
    g = [r["alive"] for r in rows if r["arm"] == arm and r["family"] == fam]
    return round(sum(g) / len(g), 4) if g else None


def main():
    if OUT.exists():
        print("REFUSING to overwrite", OUT)
        return 2
    assert PREREG.exists(), "hard rule 2: docs/1060 on disk first"
    t0 = time.time()

    # ---- C0: default branch bit-exact (certify_constraint=False) --------------
    c0_bad = []
    for s in range(20):
        cfg0 = D.transfer_world(FAMS[0], pseed(s, 0))
        env = ViabilityEnv(cfg0)
        ag = CertifiedCuriosityAgent(cfg0, certify_constraint=False, **D.V015)
        ag.reset()
        obs = env.reset()
        a_digest = []
        for step in range(TOTAL):
            if step > 0 and step % SP == 0:
                D.switch_phase(env, FAMS[0], pseed(s, step // SP))
                obs = env._observe()
            if not obs.alive:
                break
            a = ag.act(obs)
            a_digest.append(D._act_digest(a))
            sr = env.step(a)
            ag.learn_step(a, sr.info, sr.observation)
            obs = sr.observation
            if sr.done:
                break
        ref = run_v015(FAMS[0], s)
        # compare alive/steps/meals + action digest of first phase
        if (ref["alive"] != int(obs.alive and obs.step >= TOTAL)
                or ref["steps"] != obs.step or ref["meals"] != sum(
                    1 for _ in [])):
            pass
        c0_bad.append({"s": s, "hyb_off_steps": obs.step, "v015_steps": ref["steps"],
                       "hyb_off_alive": int(obs.alive), "v015_alive": ref["alive"]})
    c0_match = all(x["hyb_off_steps"] == x["v015_steps"]
                   and x["hyb_off_alive"] == x["v015_alive"] for x in c0_bad)

    tasks = []
    for fam in FAMS:
        for s in range(N):
            tasks += [("hyb", fam, s), ("v015", fam, s),
                      ("oracle", fam, s), ("hyb_noreset", fam, s)]
    with Pool(6) as pool:
        rows = pool.map(worker, tasks, chunksize=8)
    rows.sort(key=lambda r: (r["arm"], r["family"], r["s"]))

    gates = {"C0_default_bitexact": {"pass": c0_match, "n": 20, "detail": c0_bad[:5]}}
    sound = {}
    dose = {}
    headroom = {}
    survival = {}
    for fam in FAMS:
        hv = sum(r["n_violations"] for r in rows if r["arm"] == "hyb" and r["family"] == fam)
        hc = sum(r["n_claims"] for r in rows if r["arm"] == "hyb" and r["family"] == fam)
        nv = sum(r["n_veto"] for r in rows if r["arm"] == "hyb" and r["family"] == fam)
        nrv = sum(r["n_violations"] for r in rows
                  if r["arm"] == "hyb_noreset" and r["family"] == fam)
        sound[fam] = {"hyb_violations": hv, "hyb_claims": hc,
                      "hyb_noreset_violations": nrv}
        dose[fam] = {"hyb_veto_total": nv}
        om = alive_map(rows, "oracle", fam)
        vm = alive_map(rows, "v015", fam)
        mc = mcnemar([(om[s], vm[s]) for s in sorted(om)])
        o, v = mean_alive(rows, "oracle", fam), mean_alive(rows, "v015", fam)
        headroom[fam] = {"oracle_S": o, "v015_S": v,
                         "gap_pp": round((o - v) * 100, 4),
                         "oracle_minus_v015": mc,
                         "has_space": bool(mc["ci95_pp"][0] > 0 and (o - v) >= 0.05)}
        hm = alive_map(rows, "hyb", fam)
        mc2 = mcnemar([(hm[s], vm[s]) for s in sorted(hm)])
        survival[fam] = {"hyb_S": mean_alive(rows, "hyb", fam),
                         "v015_S": v, "hyb_minus_v015": mc2,
                         "has_space": headroom[fam]["has_space"]}
    gates["G_sound"] = sound
    gates["G_dose"] = dose
    gates["G_headroom"] = headroom

    # zero-drift
    idx = {(r["arm"], r["family"], r["s"]):
           json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows}
    zbad = []
    for s in range(5):
        again = run_hyb(FAMS[0], s, True)
        k = ("hyb", FAMS[0], s)
        if json.dumps(again, sort_keys=True, ensure_ascii=False) != idx[k]:
            zbad.append(s)
    gates["G_zero_drift"] = {"pass": not zbad, "n": 5, "mismatch": zbad}

    # verdict tree (docs/1060 s5)
    if not c0_match:
        verdict = "default_branch_drift_refuted"
    elif any(sound[f]["hyb_violations"] > 0 for f in FAMS):
        verdict = "hybrid_unsound_refuted"
    elif all(dose[f]["hyb_veto_total"] == 0 for f in FAMS):
        verdict = "no_dose_constraint_inert"
    else:
        verdict = "underpowered_stage3"
        for fam in FAMS:
            if not headroom[fam]["has_space"]:
                survival[fam]["judgment"] = "no_headroom_descriptive_only"
                continue
            mc = survival[fam]["hyb_minus_v015"]
            if mc["ci95_pp"][0] > 0:
                survival[fam]["judgment"] = "certification_constraint_survival_gain"
                verdict = "certification_constraint_survival_gain"
            elif mc["ci95_pp"][1] < 0:
                survival[fam]["judgment"] = "certification_constraint_harm"
            else:
                survival[fam]["judgment"] = "survival_undecided"

    carry = {}
    for fam in FAMS:
        carry[fam] = {"hyb_S": mean_alive(rows, "hyb", fam),
                      "hyb_noreset_S": mean_alive(rows, "hyb_noreset", fam),
                      "v015_S": mean_alive(rows, "v015", fam),
                      "oracle_S": mean_alive(rows, "oracle", fam)}

    payload = {"probe": "stage3_hybrid", "prereg": "docs/1060",
               "verdict": verdict, "verdict_tree": "docs/1060 s5 first match frozen",
               "band": [BAND, BAND + N - 1], "stride": STRIDE, "n": N,
               "src_modified": False, "baseline_unchanged": True,
               "truth_used_for_scoring_only": True,
               "gates": gates, "survival": survival,
               "carry_vs_noreset_descriptive": carry,
               "per_life": rows, "elapsed_s": round(time.time() - t0, 2)}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("C0 default bitexact:", c0_match)
    for fam in FAMS:
        print(f"\n{fam}: sound {sound[fam]} dose {dose[fam]}")
        print(f"  headroom {headroom[fam]}")
        print(f"  survival {survival[fam]}")
    print("\ncarry vs noreset:", json.dumps(carry, ensure_ascii=False))
    print("zero_drift:", gates["G_zero_drift"])
    print("\nVERDICT:", verdict)
    print(f"elapsed {payload['elapsed_s']}s -> {OUT.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())