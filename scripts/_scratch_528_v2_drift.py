"""docs/528: syntax + zero-drift check for the v2 frontier value.

Part A  import the patched module and run 3 lives with the flag ON (smoke: no exception).
Part B  zero drift: 40 lives, flag OFF, patched module vs the backup copy from
        backup/pre-decisions-20261115 - action digests must match.

output: results/frontier_v2_drift_20261115.json  (refuses to overwrite)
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
    tmp = os.path.join(tempfile.gettempdir(), "curiosity_backup_528.py")
    open(tmp, "w", encoding="utf-8").write(src)
    spec = importlib.util.spec_from_file_location("curiosity_backup_528", tmp)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["curiosity_backup_528"] = mod
    spec.loader.exec_module(mod)
    return mod


def run(mod, seed, scale, flag):
    cfg = transfer_world("sparse_short6", seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, plan_full_lo=True)
    if flag:
        kw["frontier_value_v2"] = True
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
    out_path = os.path.join(ROOT, "results", "frontier_v2_drift_20261115.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    # A: smoke with the flag ON
    smoke = []
    for i in range(3):
        try:
            d, s = run(new_mod, 1060000 + i, 1.0, True)
            smoke.append({"seed": 1060000 + i, "steps": s, "digest": d, "ok": True})
        except Exception as exc:                                   # pragma: no cover
            smoke.append({"seed": 1060000 + i, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    # B: zero drift with the flag OFF
    old = load_backup()
    drift = 0
    for i in range(40):
        seed = 1024000 + i
        a, _ = run(old, seed, 1.0, False)
        b, _ = run(new_mod, seed, 1.0, False)
        drift += int(a != b)
    out = {"registry": "docs/528", "smoke": smoke, "drift_lives": 40,
           "drift": drift, "backup": BACKUP}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("smoke:", [(s["seed"], s["ok"]) for s in smoke])
    print("zero drift (flag off): %d/40 mismatched" % drift)
    return 0


if __name__ == "__main__":
    sys.exit(main())
