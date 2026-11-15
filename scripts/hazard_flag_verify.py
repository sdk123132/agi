"""docs/1246: cross-implementation verification of formal HazardFlagAgent vs GLM.

Replays base/R4b/R5c with the FORMAL HazardFlagAgent (scripts/hazard_flag_agent.py)
on consumed bands 2210100/2212100, bit-compares against GLM V10 artifacts. Rollout
logic mirrors GLM run_life (same env/V015/bands); only the agent class differs.

Run: .venv/Scripts/python.exe scripts/hazard_flag_verify.py --workers 2
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "src", ROOT / "inbox"):
    sys.path.insert(0, str(p))

from viability_agi.environment import ViabilityEnv  # noqa: E402
import multitrig1039_device as D  # noqa: E402
import glm_t2_dissect_20261114 as T2D  # noqa: E402
from hazard_flag_agent import HazardFlagAgent  # noqa: E402

FAMS = D.FAMILIES
SP_PHASE = D.STEPS_PER_PHASE
TOTAL = D.TOTAL
V015 = D.V015
BANDS = (2_210_100, 2_212_100)
GLM_OUT = ROOT / "inbox" / "glm_v10_out_20261114"

ARMS = {
    "base": dict(p1_f1=False, p1_f2_snap=False, p1_f2_reject=False, p1_f3=False,
                 v3_r1=False, v3_f3=False, v3_f3_mode="hi", v3_r3=False,
                 v8_haz_snap=False, v8_chaos_rest=False, v3_r5=False, v3_r5_mode="clamp"),
    "R4b":  dict(p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, p1_f3=False,
                 v3_r1=False, v3_f3=False, v3_f3_mode="hi", v3_r3=True,
                 v8_haz_snap=True, v8_chaos_rest=False, v3_r5=False, v3_r5_mode="clamp"),
    "R5c":  dict(p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, p1_f3=False,
                 v3_r1=False, v3_f3=False, v3_f3_mode="hi", v3_r3=True,
                 v8_haz_snap=True, v8_chaos_rest=False, v3_r5=True, v3_r5_mode="rest"),
}
SUMMARY_FIELDS = ("alive", "steps", "death", "n_moves", "n_rests", "n_forage",
                  "intake", "meals", "n_bites", "phases_intake",
                  "discovered_final", "n_drift_fires", "n_snaps", "n_rejects",
                  "n_rest_relocs")


def run_life(fam, seed, band, flags):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, band, D.PHASE_STRIDE))
    assert cfg0.passive_energy_cost == T2D.PASSIVE and cfg0.move_energy_cost == T2D.MOVE, fam
    assert cfg0.max_move_distance == T2D.TRUE_STRIDE
    env = ViabilityEnv(cfg0)
    agent = HazardFlagAgent(cfg0, **flags, **V015)
    agent.reset()
    obs = env.reset()
    steps = 0
    recs = []
    steps_log = []
    phases_meals = [0, 0, 0]
    n_moves = n_rests = n_forage = 0
    intake = 0.0
    for step in range(TOTAL):
        if step > 0 and step % SP_PHASE == 0:
            D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, band, D.PHASE_STRIDE))
            obs = env._observe()
        if not obs.alive:
            break
        e0 = obs.energy
        px, py = obs.position
        a = agent.act(obs)
        sr = env.step(a)
        gained = float(sr.info.get("energy_gained", 0.0) or 0.0)
        if gained > 0.0:
            phases_meals[step // SP_PHASE] += gained
            intake += gained
        ak = a.kind.value
        if ak == "move":
            n_moves += 1
        elif ak == "rest":
            n_rests += 1
        elif ak == "forage":
            n_forage += 1
        recs.append({"t": step, "act": ak, "g": round(gained, 4)})
        steps_log.append({"step": step, "act": ak,
                          "e1": round(sr.observation.energy, 6),
                          "x": round(px, 6), "y": round(py, 6)})
        agent.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    alive = int(steps >= TOTAL and obs.alive)
    death = None
    if not alive:
        death = {"death_step": steps, "energy_final": round(obs.energy, 6),
                 "integrity_final": round(obs.integrity, 6),
                 "last_act": recs[-1]["act"] if recs else None,
                 "integrity_death": bool(obs.integrity <= 0.0)}
    n_bites = sum(1 for r in recs if r["act"] == "forage" and r["g"] > 0)
    return {
        "family": fam, "seed": seed, "band": band,
        "alive": alive, "steps": steps, "death": death,
        "n_moves": n_moves, "n_rests": n_rests, "n_forage": n_forage,
        "intake": round(intake, 4), "meals": round(intake / 25.0, 4),
        "n_bites": n_bites, "phases_intake": [round(v, 4) for v in phases_meals],
        "discovered_final": agent.discovered,
        "n_drift_fires": len(agent._trig_ledger),
        "n_snaps": len(agent.p1_snaps), "n_rejects": len(agent.p1_rejects),
        "n_rest_relocs": len(agent.v3_rest_relocs),
        "n_hzs_snaps": len(agent.v8_hzs_snaps),
        "n_r5_fires": len(agent.v3_r5_fires),
        "steps_log": steps_log,
    }


def replay_one(task):
    arm, fam, seed, band = task
    return arm, band, fam, seed, run_life(fam, seed, band, ARMS[arm])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    dst = ROOT / "results/hazard_flag_verify_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    keys = [(b, f, s) for b in BANDS for f in FAMS for s in range(40)]
    tasks = [(arm, f, s, b) for arm in ARMS for (b, f, s) in keys]
    with Pool(args.workers) as pool:
        results = pool.map(replay_one, tasks)
    mine = {arm: {} for arm in ARMS}
    for arm, band, fam, seed, life in results:
        mine[arm][(band, fam, seed)] = life
    per_arm = {}
    for arm in ARMS:
        ref = json.loads((GLM_OUT / f"arm_{arm}_20261114.json").read_text(encoding="utf-8"))
        ref_map = {(l["band"], l["family"], l["seed"]): l for l in ref["lives"]}
        drift = []
        for kk, l in mine[arm].items():
            r = ref_map.get(kk)
            if r is None:
                drift.append({"key": list(kk), "why": ["missing_in_ref"]}); continue
            diff = [f for f in SUMMARY_FIELDS if l.get(f) != r.get(f)]
            if l.get("steps_log") != r.get("steps_log"):
                diff.append("steps_log")
            if diff:
                drift.append({"key": list(kk), "why": diff})
        dead = sum(1 for l in mine[arm].values() if l["alive"] == 0)
        per_arm[arm] = {"n_lives": len(mine[arm]), "n_drift": len(drift),
                        "drift_frac": round(len(drift) / len(mine[arm]), 4),
                        "drift_sample": drift[:10], "dead": dead}
    total_drift = sum(p["n_drift"] for p in per_arm.values())
    total_lives = sum(p["n_lives"] for p in per_arm.values())
    drift_frac = total_drift / total_lives if total_lives else 1.0
    base_ok = per_arm["base"]["n_drift"] == 0 and per_arm["base"]["dead"] == 85
    if total_drift == 0:
        verdict = "A1_cross_impl_replicates"
    elif not base_ok:
        verdict = "A4_default_branch_harm"
    elif drift_frac <= 0.05:
        verdict = "A2_partial_drift"
    else:
        verdict = "A3_cross_impl_fails"
    payload = {"agent": "HazardFlagAgent", "arms": list(ARMS), "bands": list(BANDS),
               "per_arm": per_arm, "total_drift": total_drift,
               "total_lives": total_lives, "drift_frac": round(drift_frac, 4),
               "verdict": verdict, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for arm, p in per_arm.items():
        print(f"{arm}: n_drift={p['n_drift']}/{p['n_lives']} dead={p['dead']} "
              f"drift_sample={p['drift_sample'][:2]}")
    print(f"total_drift={total_drift}/{total_lives} -> {verdict} elapsed={payload['elapsed_s']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())