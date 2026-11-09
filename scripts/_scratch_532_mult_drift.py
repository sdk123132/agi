"""docs/532: zero-drift + smoke for frontier_horizon_mult.

A: mult=1.0 must be bit-identical to the backup (40 lives).
B: mult=2.0 must run (3 lives, smoke).

output: results/horizon_mult_drift_20261115.json  (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import scripts.curiosity_exploration as new_mod                       # noqa: E402
from scripts.l2real_neural_transfer import HORIZON, THETA            # noqa: E402
from viability_agi.environment import ViabilityEnv                   # noqa: E402
from viability_agi.perturbations import transfer_world               # noqa: E402

BACKUP = "backup/pre-decisions-20261115"


def load_backup():
    src = subprocess.check_output(
        ["git", "show", f"{BACKUP}:scripts/curiosity_exploration.py"], cwd=ROOT).decode("utf-8")
    tmp = os.path.join(tempfile.gettempdir(), "curiosity_backup_532.py")
    open(tmp, "w", encoding="utf-8").write(src)
    spec = importlib.util.spec_from_file_location("curiosity_backup_532", tmp)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["curiosity_backup_532"] = mod
    spec.loader.exec_module(mod)
    return mod


def run(mod, seed, scale, mult):
    cfg = transfer_world("sparse_short6", seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, plan_full_lo=True)
    if mult != 1.0:
        kw["frontier_horizon_mult"] = mult
    agent = mod.CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    dig = hashlib.sha256()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        dig.update(repr((a.kind.value, getattr(a, "target", None))).encode())
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return dig.hexdigest()[:16], steps


def main() -> int:
    out_path = os.path.join(ROOT, "results", "horizon_mult_drift_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    smoke = []
    for i in range(3):
        try:
            d, s = run(new_mod, 1075500 + i, 1.0, 2.0)
            smoke.append({"seed": 1075500 + i, "steps": s, "ok": True})
        except Exception as exc:                                   # pragma: no cover
            smoke.append({"seed": 1075500 + i, "ok": False, "error": str(exc)})
    old = load_backup()
    drift = 0
    for i in range(40):
        seed = 1024000 + i
        a, _ = run(old, seed, 1.0, 1.0)
        b, _ = run(new_mod, seed, 1.0, 1.0)
        drift += int(a != b)
    out = {"registry": "docs/532", "smoke_mult2": smoke, "drift_lives": 40, "drift": drift}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("smoke mult=2:", [(s["seed"], s["ok"], s.get("steps")) for s in smoke])
    print("zero drift mult=1: %d/40 mismatched" % drift)
    return 0


if __name__ == "__main__":
    sys.exit(main())
