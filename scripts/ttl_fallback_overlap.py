"""docs/1224: TTL fallback partial-overlap world (stale anchors USED), two bands.

Fixes docs/1221 mechanism gap: pure A/B partition made stale anchors dead knowledge.
Here HALF the eids move far (stale) each phase while HALF stay near spawn (fresh).
Agent foraging for fresh resources passes through stale eids' old certified regions
=> classify(stale_eid, p)=IN from stale anchors but resource moved => violation.
stale eids not re-observed => eid-invalidation never fires => eid_only keeps stale
anchors (violations>0); ttl3_eid expires them => region empty => amb => violations=0.

Audit: 1063 symbolic criterion on cert_claims, phase>=1 only. Zero src/ change.
Run: .venv/Scripts/python.exe scripts/ttl_fallback_overlap.py --band 2262000 --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import dataclasses
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

import multitrig1039_device as D  # noqa: E402
from viability_agi.environment import ViabilityEnv, Resource  # noqa: E402
from cert_ttl_agent import CertTTLAgent  # noqa: E402

TOTAL = D.TOTAL
SP = D.STEPS_PER_PHASE
STRIDE = 600
N_SEED = 60
SENSOR_R = 2.0
FAM = "sparse_8"


def make_world(seed, phase, band):
    cfg = D.transfer_world(FAM, D.phase_seed(seed, 0, band, STRIDE))
    res = list(cfg.resources)
    n = len(res)
    half = n // 2
    new = []
    for i, r in enumerate(res):
        if phase == 0:
            cx, cy = 4.0, 4.0       # all near spawn, get certified
        elif i < half:
            cx, cy = 16.0, 16.0     # stale: move far
        else:
            cx, cy = 4.0, 4.0       # fresh: stay near spawn
        ang = 2 * math.pi * i / n
        rad = 1.2
        new.append(Resource(entity_id=r.entity_id,
                            x=cx + rad * math.cos(ang),
                            y=cy + rad * math.sin(ang),
                            energy=r.energy))
    return dataclasses.replace(cfg, sensor_radius=SENSOR_R, resources=new)


def audit_violations(claims, truth, r, phase):
    bad = 0
    for c in claims:
        if c["step"] < SP:           # phase 0 static, no stale
            continue
        tq = truth.get(c["eid"])
        if tq is None:
            continue
        d = math.hypot(c["p"][0] - tq[0], c["p"][1] - tq[1])
        ok = (d <= r) if c["claim"] == "in" else (d > r)
        if not ok:
            bad += 1
    return bad


def run_life(arm, seed, band):
    cfg = make_world(seed, 0, band)
    ttl = 3 if arm == "ttl3_eid" else None
    ag = CertTTLAgent(cfg, certify_constraint=True, drift_invalidate=True,
                      cert_ttl=ttl, invalidate_scope="eid")
    ag.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = meals = 0
    all_claims = []
    violations = 0
    r = float(cfg.interaction_radius)
    for step in range(TOTAL):
        if step > 0 and step % SP == 0:
            ph = step // SP
            cfg2 = make_world(seed, ph, band)
            env.config = cfg2
            obs = env._observe()
        if not obs.alive:
            break
        n_before = len(ag.cert_claims)
        a = ag.act(obs)
        new_claims = ag.cert_claims[n_before:]
        truth = {e.entity_id: (e.x, e.y) for e in env.config.resources}
        all_claims.extend(new_claims)
        violations += audit_violations(new_claims, truth, r, step // SP)
        sr = env.step(a)
        ag.learn_step(a, sr.info, sr.observation)
        if float(sr.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    alive = int(steps >= TOTAL and obs.alive)
    n_claims = len(all_claims)
    return {"arm": arm, "seed": seed, "band": band, "alive": alive,
            "steps": steps, "meals": meals, "violations_phase1plus": violations,
            "n_cert_claims": n_claims,
            "n_cert_in": getattr(ag, "n_cert_in", 0),
            "n_cert_out": getattr(ag, "n_cert_out", 0),
            "n_ttl_expired": getattr(ag, "n_ttl_expired", 0),
            "n_instant_eid": getattr(ag, "n_instant_eid", 0)}


def worker(task):
    return run_life(*task)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--band", type=int, required=True)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    band = args.band
    dst = ROOT / f"results/ttl_fallback_overlap_{band}_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    tasks = [(arm, s, band) for arm in ("eid_only", "ttl3_eid") for s in range(N_SEED)]
    with Pool(args.workers) as pool:
        rows = pool.map(worker, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["arm"], r["seed"]))
    by_arm = {}
    for arm in ("eid_only", "ttl3_eid"):
        rs = [r for r in rows if r["arm"] == arm]
        by_arm[arm] = {
            "n": len(rs), "alive": sum(r["alive"] for r in rs),
            "violations": sum(r["violations_phase1plus"] for r in rs),
            "cert_claims": sum(r["n_cert_claims"] for r in rs),
            "mean_meals": round(sum(r["meals"] for r in rs) / len(rs), 2),
            "ttl_expired": sum(r["n_ttl_expired"] for r in rs),
            "instant_eid": sum(r["n_instant_eid"] for r in rs),
        }
    eo = by_arm["eid_only"]; te = by_arm["ttl3_eid"]
    g_retain = (te["cert_claims"] / eo["cert_claims"]) if eo["cert_claims"] else 0.0
    if eo["alive"] == 0 or te["alive"] == 0:
        verdict = "V4_floor_all_dead"
    elif g_retain < 0.50:
        verdict = "V4_floor_claim_collapse"
    elif eo["violations"] > 0 and te["violations"] == 0:
        verdict = "V1_ttl_fallback_shows"
    elif eo["violations"] > 0 and te["violations"] > 0:
        verdict = "V2_ttl_also_fails"
    elif eo["violations"] == 0:
        verdict = "V3_scene_not_exposed"
    else:
        verdict = "V3_scene_not_exposed"
    payload = {"band": band, "sensor_radius": SENSOR_R, "n_seed": N_SEED,
               "by_arm": by_arm, "g_retain": round(g_retain, 4),
               "verdict": verdict, "per_life": rows,
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"band={band} eid_only: alive={eo['alive']} viol={eo['violations']} claims={eo['cert_claims']}")
    print(f"band={band} ttl3_eid: alive={te['alive']} viol={te['violations']} claims={te['cert_claims']} expired={te['ttl_expired']}")
    print(f"G_retain={g_retain:.3f} VERDICT={verdict} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())