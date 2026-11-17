"""docs/1613 K1 baseline: capture MechAgent default-branch trajectories BEFORE
adding the online-learn hook.

With online_learn absent/False the agent must reproduce these bit-for-bit.
Read-only w.r.t. src. Refuses overwrite.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode

OUT = ROOT / "results" / "mech_online_baseline_1613.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
N_LIVES = 12
HORIZON = 100


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    data = json.loads(LEARNER.read_text(encoding="utf-8"))
    rows = []
    for i in range(N_LIVES):
        learner = MechLearner.from_dict(data["learner"])
        agent = MechAgent(learner, mode="mechanism", seed=100000 + i, horizon=3)
        env = ViabilityEnv(make_world(200000 + i))
        ep = run_episode(env, agent, horizon=HORIZON)
        rows.append({
            "seed": 100000 + i, "world": 200000 + i,
            "steps": ep.steps, "survived": bool(ep.survived),
            "energy": ep.energy, "integrity": ep.integrity,
            "resources_consumed": ep.resources_consumed,
            "energy_gained": ep.energy_gained,
            "damage_taken": ep.damage_taken,
            "distance_travelled": ep.distance_travelled,
            "action_counts": ep.action_counts,
            "learner_after": learner.to_dict(),
            "has_learn_attr": hasattr(agent, "learn"),
        })
    payload = {
        "docs": "1613", "purpose": "K1 default-branch baseline before online-learn hook",
        "n_lives": N_LIVES, "horizon": HORIZON,
        "flag_present_before_edit": "online_learn" in MechAgent.__init__.__code__.co_varnames,
        "rows": rows,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("baseline lives:", len(rows))
    print("flag_present_before_edit:", payload["flag_present_before_edit"])
    print("has_learn_attr:", rows[0]["has_learn_attr"])
    print("survived:", sum(r["survived"] for r in rows), "/", N_LIVES)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())