"""docs/1256: regs_Z regression-life diagnosis (new Z channel vs chaos-inherent).

Replays base/R5c/R4x on bands 2260100/2261100 with per-step recs, locates regs_Z
lives (base alive -> arm dead by integrity), and attributes each integrity hit:
act / ihz / fallback-step / guard-fire / snap-step / first-divergence-from-base.
Provides evidence for the owner's regs_Z hard-gate decision (does NOT change it).

Run: .venv/Scripts/python.exe scripts/regsz_diag.py --workers 4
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
BANDS = (2_260_100, 2_261_100)
N_SEED = 80

_OFF = dict(p1_f1=False, p1_f2_snap=False, p1_f2_reject=False, p1_f3=False,
            v3_r1=False, v3_f3=False, v3_f3_mode="hi", v3_r3=False,
            v8_haz_snap=False, v8_chaos_rest=False, v3_r5=False, v3_r5_mode="clamp")
ARMS = {
    "base": dict(_OFF),
    "R5c": dict(_OFF, p1_f1=True, p1_f2_snap=True, p1_f2_reject=True, v3_r3=True,
                v8_haz_snap=True, v3_r5=True, v3_r5_mode="rest"),
    "R4x": dict(_OFF, v8_chaos_rest=True),
}


def run_life(fam, seed, band, flags):
    cfg0 = D.transfer_world(fam, D.phase_seed(seed, 0, band, D.PHASE_STRIDE))
    env = ViabilityEnv(cfg0)
    agent = HazardFlagAgent(cfg0, **flags, **V015)
    agent.reset()
    obs = env.reset()
    steps = 0
    recs = []
    steps_log = []
    for step in range(TOTAL):
        if step > 0 and step % SP_PHASE == 0:
            D.switch_phase(env, fam, D.phase_seed(seed, step // SP_PHASE, band, D.PHASE_STRIDE))
            obs = env._observe()
        if not obs.alive:
            break
        px, py = obs.position
        ihz = min((math.hypot(h.x - px, h.y - py) for h in obs.visible_hazards), default=None)
        a = agent.act(obs)
        sr = env.step(a)
        recs.append({"t": step, "act": a.kind.value,
                     "intg": round(obs.integrity, 3),
                     "intg_post": round(sr.observation.integrity, 3),
                     "ihz": None if ihz is None else round(ihz, 3)})
        steps_log.append({"step": step, "act": a.kind.value,
                          "x": round(px, 4), "y": round(py, 4)})
        agent.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    alive = int(steps >= TOTAL and obs.alive)
    integrity_death = bool((not alive) and obs.integrity <= 0.0)
    return {"family": fam, "seed": seed, "band": band, "alive": alive,
            "steps": steps, "integrity_death": integrity_death, "recs": recs,
            "steps_log": steps_log,
            "snap_steps": sorted({e["t"] for e in agent.p1_snaps} | {e["t"] for e in agent.v8_hzs_snaps}),
            "guard_steps": sorted({e["t"] for e in agent.v3_r5_fires}),
            "fallback_steps": sorted({e["t"] for e in agent.v10_mt_logs}),
            "reloc_steps": sorted({e["t"] for e in agent.v3_rest_relocs})}


def replay_one(task):
    arm, fam, seed, band = task
    return arm, band, fam, seed, run_life(fam, seed, band, ARMS[arm])


def attribute(life, base_life):
    hits = []
    recs = life["recs"]
    snap = set(life["snap_steps"]); guard = set(life["guard_steps"])
    fb = set(life["fallback_steps"]); reloc = set(life["reloc_steps"])
    for r in recs:
        if r["intg_post"] < r["intg"] - 1e-9:
            t = r["t"]
            hits.append({"t": t, "act": r["act"], "ihz": r["ihz"],
                         "intg_drop": round(r["intg"] - r["intg_post"], 3),
                         "is_snap": t in snap, "is_guard": t in guard,
                         "is_fallback": t in fb, "is_reloc": t in reloc})
    # first divergence from base trajectory
    div = None
    bl = base_life["steps_log"]; al = life["steps_log"]
    for i in range(min(len(bl), len(al))):
        if bl[i] != al[i]:
            div = i; break
    if div is None and len(bl) != len(al):
        div = min(len(bl), len(al))
    direct = any(h["is_snap"] or h["is_guard"] or h["is_fallback"] or h["is_reloc"] for h in hits)
    return {"family": life["family"], "seed": life["seed"], "band": life["band"],
            "death_step": life["steps"], "n_hits": len(hits), "hits": hits,
            "first_divergence_step": div, "hit_directly_flag_triggered": direct,
            "snap_steps": life["snap_steps"][:20], "guard_steps": life["guard_steps"][:20]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/regsz_diag_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    keys = [(b, f, s) for b in BANDS for f in FAMS for s in range(N_SEED)]
    tasks = [(arm, f, s, b) for arm in ARMS for (b, f, s) in keys]
    with Pool(args.workers) as pool:
        results = pool.map(replay_one, tasks)
    mine = {arm: {} for arm in ARMS}
    for arm, band, fam, seed, life in results:
        mine[arm][(band, fam, seed)] = life
    per_band = {}
    for band in BANDS:
        bk = [kk for kk in keys if kk[0] == band]
        base = mine["base"]
        regs_z = {}
        for arm in ("R5c", "R4x"):
            rz = [kk for kk in bk if base[kk]["alive"] == 1 and mine[arm][kk]["alive"] == 0
                  and mine[arm][kk]["integrity_death"]]
            regs_z[arm] = [attribute(mine[arm][kk], base[kk]) for kk in rz]
        per_band[str(band)] = {"regs_z_R5c": regs_z["R5c"], "regs_z_R4x": regs_z["R4x"],
                               "n_regs_z_R5c": len(regs_z["R5c"]), "n_regs_z_R4x": len(regs_z["R4x"])}
    # verdict: classify R5c regs_Z lives
    all_r5c = [r for p in per_band.values() for r in p["regs_z_R5c"]]
    if not all_r5c:
        verdict = "D4_insufficient"
    else:
        direct = [r for r in all_r5c if r["hit_directly_flag_triggered"]]
        chaos = [r for r in all_r5c if not r["hit_directly_flag_triggered"]]
        if not direct:
            verdict = "D1_chaos_inherent"
        elif not chaos:
            verdict = "D2_new_z_channel"
        else:
            verdict = "D3_mixed"
    payload = {"bands": list(BANDS), "per_band": per_band, "verdict": verdict,
               "n_r5c_regs_z_total": len(all_r5c),
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for band, p in per_band.items():
        print("band %s: R5c regs_z=%s R4x regs_z=%s" % (band, p["n_regs_z_R5c"], p["n_regs_z_R4x"]))
        for r in p["regs_z_R5c"]:
            print("  R5c %s/%s death@%s div@%s hits=%s direct=%s" % (
                r["family"], r["seed"], r["death_step"], r["first_divergence_step"],
                r["n_hits"], r["hit_directly_flag_triggered"]))
            for h in r["hits"][:4]:
                print("    hit@%s act=%s ihz=%s snap=%s guard=%s fb=%s reloc=%s" % (
                    h["t"], h["act"], h["ihz"], h["is_snap"], h["is_guard"], h["is_fallback"], h["is_reloc"]))
    print("VERDICT=%s elapsed=%ss -> %s" % (verdict, payload["elapsed_s"], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())