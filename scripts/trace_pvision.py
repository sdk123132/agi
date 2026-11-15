"""Diagnostic trace for one p_vision seed: per-step energy, branch, realized
forage gain. Not a registered experiment — a debugging aid for docs/91."""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from scripts.pvision_structure import build_arm, HORIZON  # noqa: E402


def trace(arm: str, seed: int) -> None:
    cfg = perturbed_world("p_vision", seed)
    env = ViabilityEnv(cfg)
    agent = build_arm(arm, cfg)
    agent.reset()
    obs = env.reset()
    prev_e = obs.energy
    prev_i = obs.integrity
    total_gain = 0.0
    fail_forage = 0
    print(f"=== {arm} seed {seed} ===")
    for _ in range(HORIZON):
        action = agent.act(obs)
        # which branch fired: last census increment
        result = env.step(action)
        obs = result.observation
        gain = float(result.info["energy_gained"])
        total_gain += gain
        if action.kind.value == "forage" and gain <= 0:
            fail_forage += 1
        if obs.step <= 60 or obs.step % 20 == 0 or result.done:
            print(f"  t={obs.step:3d} act={action.kind.value:6s} "
                  f"E={obs.energy:5.1f} I={obs.integrity:4.1f} gain={gain:4.1f} "
                  f"pos=({obs.position[0]:4.1f},{obs.position[1]:4.1f}) "
                  f"visR={len(obs.visible_resources)} visH={len(obs.visible_hazards)}")
        if result.done:
            break
    print(f"  FINAL steps={obs.step} survived={obs.alive} total_gain={total_gain:.1f} "
          f"failed_forage={fail_forage} census={dict(agent.census)}")


if __name__ == "__main__":
    arm = sys.argv[1] if len(sys.argv) > 1 else "mem_scan"
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 992705
    trace(arm, seed)
