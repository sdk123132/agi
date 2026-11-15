"""Cross-architecture determinism check for the exhaustive audit.

The exhaustive matrices are produced on ac922 (ppc64le, POWER9).  This script
re-runs a random sample of (theta, world) cells on the local x86 machine and
compares the *step counts survived* with the stored matrix.  Any mismatch
means the simulation is not architecture-independent, which would downgrade
every cross-machine replication claim in docs/125.

Usage:  python scripts/l2real_crossarch_check.py results/l2real_exhaustive_reg_same_density.npz
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from scripts.l2real_exhaustive import DOMAINS, DEFAULT_THETA, KEYS, grid  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

_PLAN[0] = True


def steps_survived(theta, kind, seed) -> int:
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = CuriosityAgent(cfg, plan=True, theta=theta)
    agent.reset()
    observation = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not observation.alive:
            break
        action = agent.act(observation)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        observation = result.observation
        steps += 1
    return steps


def main() -> None:
    npz = sys.argv[1] if len(sys.argv) > 1 else "results/l2real_exhaustive_reg_same_density.npz"
    base = int(sys.argv[2]) if len(sys.argv) > 2 else 720_000
    kind = sys.argv[3] if len(sys.argv) > 3 else "same_density"
    mat = np.load(ROOT / npz)["mat"]
    combos = grid()
    rng = np.random.default_rng(7)
    n_theta, = (12,)
    idx = rng.choice(len(combos), size=n_theta, replace=False)
    worlds = rng.choice(mat.shape[1], size=3, replace=False)
    bad, checked = [], 0
    for i in idx:
        for w in worlds:
            got = steps_survived(combos[int(i)], kind, base + int(w))
            want = int(mat[int(i), int(w)])
            checked += 1
            if got != want:
                bad.append({"theta_idx": int(i), "world": int(w),
                            "local": got, "ac922": want})
    out = {"npz": npz, "checked": checked, "mismatches": bad,
           "identical": not bad}
    print(json.dumps(out, indent=2))
    (ROOT / "results" / "l2real_crossarch_check.json").write_text(
        json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
