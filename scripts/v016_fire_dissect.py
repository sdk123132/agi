"""docs/1226: phase-boundary firing type dissection (chase_miss/hard_miss/contra).

Offline diagnosis, zero new band (reuses consumed 5404500). Reruns S-protocol
v016 lives capturing the full _trig_ledger (a_satisfied/b_satisfied) plus an
event stream (hard_miss/chase_miss/contra steps) via a thin recording subclass.
Classifies firings by dominant signal: A-only (miss), B-only (contra), both.

Run: .venv/Scripts/python.exe scripts/v016_fire_dissect.py --workers 4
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
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))

import multitrig1039_device as D  # noqa: E402
import kb1052_device as K  # noqa: E402  (static band constants + KBTriggerAgent)
from viability_agi.environment import ViabilityEnv  # noqa: E402

V015 = K.V015
BAND = K.STATIC_BAND
STRIDE = K.STATIC_STRIDE
TOTAL = K.TOTAL
SP = K.STEPS_PER_PHASE
FAMS = ["source", "same_density"]
N_SEED = 60
CONTRA_CLIP = K.CONTRA_CLIP


class RecordingAgent(K.KBTriggerAgent):
    """KBTriggerAgent + event stream recording (no behavior change)."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.ev_hard = []
        self.ev_chase = []
        self.ev_contra = []

    def _perceive(self, obs):
        if self.memory_reset_trigger != "none":
            for e in obs.visible_resources:
                m = self.ents.get(e.entity_id)
                if m is not None and math.hypot(e.x - m["x"], e.y - m["y"]) > CONTRA_CLIP:
                    self.ev_contra.append(obs.step)
        super()._perceive(obs)

    def learn_step(self, action, info, obs):
        miss_before = sum(m["misses"] for m in self.ents.values())
        # replicate signal A detection BEFORE super clears window
        kind = action.kind.value
        if kind == "forage" and float(info.get("energy_gained", 0.0) or 0.0) <= 0.0:
            self.ev_hard.append(self.t)
        super().learn_step(action, info, obs)
        miss_after = sum(m["misses"] for m in self.ents.values())
        if kind == "move" and miss_after > miss_before:
            self.ev_chase.append(self.t)


def run_life(fam, seed):
    cfg = K.transfer_world(fam, K.phase_seed(seed, 0, BAND, STRIDE))
    env = ViabilityEnv(cfg)
    ag = RecordingAgent(cfg, memory_reset_trigger=K.TRIGGER_NAME, k_b=3, **V015)
    ag.reset()
    obs = env.reset()
    steps = 0
    for step in range(TOTAL):
        if step > 0 and step % SP == 0:
            K.switch_phase(env, fam, K.phase_seed(seed, step // SP, BAND, STRIDE))
            obs = env._observe()
        if not obs.alive:
            break
        a = ag.act(obs)
        sr = env.step(a)
        ag.learn_step(a, sr.info, sr.observation)
        obs = sr.observation
        steps += 1
        if sr.done:
            break
    ledger = []
    for row in ag._trig_ledger:
        ledger.append({"step": row["step"], "A": row["window_miss_events"],
                       "B": row["window_contra_events"],
                       "a_sat": row["a_satisfied"], "b_sat": row["b_satisfied"]})
    return {"family": fam, "seed": seed, "alive": int(steps >= TOTAL and obs.alive),
            "steps": steps, "ledger": ledger,
            "ev_hard": ag.ev_hard, "ev_chase": ag.ev_chase, "ev_contra": ag.ev_contra}


def worker(task):
    return run_life(*task)


def is_boundary(s):
    return 95 <= s <= 105 or 195 <= s <= 205


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/v016_fire_dissect_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    tasks = [(fam, s) for fam in FAMS for s in range(N_SEED)]
    with Pool(args.workers) as pool:
        rows = pool.map(worker, tasks, chunksize=4)
    rows.sort(key=lambda r: (r["family"], r["seed"]))

    per_fam = {}
    for fam in FAMS:
        rs = [r for r in rows if r["family"] == fam]
        fires = [f for r in rs for f in r["ledger"]]
        n = len(fires)
        a_only = sum(1 for f in fires if f["a_sat"] and not f["b_sat"])
        b_only = sum(1 for f in fires if f["b_sat"] and not f["a_sat"])
        both = sum(1 for f in fires if f["a_sat"] and f["b_sat"])
        b_frac = (b_only + both) / n if n else 0.0
        bfires = [f for f in fires if is_boundary(f["step"])]
        bn = len(bfires)
        b_boundary = sum(1 for f in bfires if f["b_sat"])
        boundary_b_frac = b_boundary / bn if bn else 0.0
        # event totals
        ev_hard = sum(len(r["ev_hard"]) for r in rs)
        ev_chase = sum(len(r["ev_chase"]) for r in rs)
        ev_contra = sum(len(r["ev_contra"]) for r in rs)
        if n == 0:
            verdict = "V4_floor_no_fire"
        elif b_frac >= 0.7 and boundary_b_frac >= 0.7:
            verdict = "V1_contra_dominant_transient"
        elif b_frac < 0.3:
            verdict = "V2_miss_dominant"
        else:
            verdict = "V3_mixed"
        per_fam[fam] = {"total_fires": n, "a_only": a_only, "b_only": b_only,
                        "both": both, "b_frac": round(b_frac, 4),
                        "boundary_fires": bn, "boundary_b_frac": round(boundary_b_frac, 4),
                        "ev_hard": ev_hard, "ev_chase": ev_chase, "ev_contra": ev_contra,
                        "verdict": verdict}
    overall = ("V1_contra_dominant_transient"
               if all(p["verdict"] == "V1_contra_dominant_transient" for p in per_fam.values())
               else "mixed_or_other")
    payload = {"band": BAND, "protocol": "S", "n_seed": N_SEED,
               "per_family": per_fam, "overall_verdict": overall,
               "per_life": rows, "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for fam, p in per_fam.items():
        print(f"{fam}: fires={p['total_fires']} A_only={p['a_only']} B_only={p['b_only']} "
              f"both={p['both']} B_frac={p['b_frac']} boundary_B_frac={p['boundary_b_frac']} "
              f"ev(hard/chase/contra)={p['ev_hard']}/{p['ev_chase']}/{p['ev_contra']} -> {p['verdict']}")
    print(f"OVERALL={overall} elapsed={payload['elapsed_s']}s -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())