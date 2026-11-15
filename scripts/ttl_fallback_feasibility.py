"""docs/1220: TTL fallback stale-holdover world feasibility probe (zero new band).

Verifies whether a "resources long not re-observed" world can be constructed so
that eid-invalidation fails (no re-observation => no contradiction) and TTL
fallback shows incremental value. NOT the full discriminating experiment.

World: sensor_radius=0.8; phase0 resources clustered near spawn (region A, get
certified); phase1/2 resources moved FAR (region B, same eid keys). Agent forages
in B, never re-observes A => stale A anchors persist => eid_only violations>0,
ttl3_eid expires them => violations=0.

Run: .venv/Scripts/python.exe scripts/ttl_fallback_feasibility.py
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import io
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

import multitrig1039_device as D  # noqa: E402
from viability_agi.environment import ViabilityEnv, Resource  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402

TOTAL = D.TOTAL
SP = D.STEPS_PER_PHASE
BAND = 2200000  # consumed
STRIDE = 600
N_SEED = 8
SENSOR_R = 0.8


def make_world(seed, phase):
    import dataclasses
    cfg = D.transfer_world('sparse_8', D.phase_seed(seed, 0, BAND, STRIDE))
    n = len(cfg.resources)
    if phase == 0:
        # region A: clustered near spawn (2,2), within foraging range
        cx, cy = 4.0, 4.0
    else:
        # region B: far corner, same eid keys, agent forages here not A
        cx, cy = 16.0, 16.0
    res = []
    for i, r in enumerate(cfg.resources):
        ang = 2 * math.pi * i / n
        rad = 1.2
        res.append(Resource(entity_id=r.entity_id,
                            x=cx + rad * math.cos(ang),
                            y=cy + rad * math.sin(ang),
                            energy=r.energy))
    return dataclasses.replace(cfg, sensor_radius=SENSOR_R, resources=res)


def run_life(arm, seed):
    cfg = make_world(seed, 0)
    if arm == "eid_only":
        ag = CertTTLAgent(cfg, certify_constraint=True, drift_invalidate=True,
                          cert_ttl=None, invalidate_scope="eid")
    else:  # ttl3_eid
        ag = CertTTLAgent(cfg, certify_constraint=True, drift_invalidate=True,
                          cert_ttl=3, invalidate_scope="eid")
    ag.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = meals = 0
    reobs_A = 0  # re-observation of region-A eid in phase>=1
    violations = 0
    for step in range(TOTAL):
        if step > 0 and step % SP == 0:
            ph = step // SP
            cfg2 = make_world(seed, ph)
            env.config = cfg2
            obs = env._observe()
        if not obs.alive:
            break
        # count re-observation of A-region eids (visible resources near A)
        if step >= SP:
            for e in obs.visible_resources:
                if math.hypot(e.x - 4.0, e.y - 4.0) < 3.0:
                    reobs_A += 1
        a = ag.act(obs)
        sr = env.step(a)
        ag.learn_step(a, sr.info, sr.observation)
        if float(sr.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    # count violations via audit-like check on claims
    n_viol = getattr(ag, "n_violations", None)
    if n_viol is None:
        n_viol = len(getattr(ag, "violations", []))
    alive = int(steps >= TOTAL and obs.alive)
    return {"arm": arm, "seed": seed, "alive": alive, "steps": steps,
            "meals": meals, "reobs_A_phase1plus": reobs_A,
            "n_violations": n_viol,
            "n_cert_in": getattr(ag, "n_cert_in", 0),
            "n_cert_out": getattr(ag, "n_cert_out", 0)}


def main():
    dst = ROOT / "results/ttl_fallback_feasibility_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    rows = []
    for arm in ("eid_only", "ttl3_eid"):
        for s in range(N_SEED):
            rows.append(run_life(arm, s))
    by_arm = {}
    for arm in ("eid_only", "ttl3_eid"):
        rs = [r for r in rows if r["arm"] == arm]
        by_arm[arm] = {
            "n": len(rs),
            "alive": sum(r["alive"] for r in rs),
            "total_violations": sum(r["n_violations"] for r in rs),
            "total_reobs_A": sum(r["reobs_A_phase1plus"] for r in rs),
            "mean_meals": round(sum(r["meals"] for r in rs) / len(rs), 2),
        }
    eo = by_arm["eid_only"]; te = by_arm["ttl3_eid"]
    # feasibility verdict
    if eo["alive"] == 0:
        verdict = "FLOOR_agent_all_dead_sensor_too_small"
    elif eo["total_reobs_A"] > N_SEED * 5:
        verdict = "SCENE_NOT_EXPOSED_old_eid_reobserved"
    elif eo["total_violations"] > 0 and te["total_violations"] == 0:
        verdict = "FEASIBLE_ttl_fallback_shows"
    elif eo["total_violations"] > 0 and te["total_violations"] > 0:
        verdict = "FEASIBLE_but_ttl_also_fails"
    elif eo["total_violations"] == 0:
        verdict = "SCENE_NOT_EXPOSED_no_violations"
    else:
        verdict = "INDETERMINATE"
    payload = {"sensor_radius": SENSOR_R, "n_seed": N_SEED, "band": BAND,
               "by_arm": by_arm, "feasibility_verdict": verdict,
               "per_life": rows, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"eid_only: {eo}")
    print(f"ttl3_eid: {te}")
    print(f"FEASIBILITY={verdict} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())