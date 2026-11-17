"""docs/1615 two-arm comparison: advance_sim OFF vs ON, same seeds.

Baseline arm is the degenerate device measured in docs/1614 (0/12 alive, zero
moves, zero meals). This asks whether advancing the simulated position breaks
that floor. ZERO new seed bands: reuses the diagnostic worlds 200000+i.

Refuses overwrite. Read-only w.r.t. src.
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

OUT = ROOT / "results" / "advance_sim_arms_1615.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
N_LIVES = 60
HORIZON = 100


def arm(data, advance, sensor_radius=None):
    rows = []
    for i in range(N_LIVES):
        learner = MechLearner.from_dict(data["learner"])
        agent = MechAgent(learner, mode="mechanism", seed=100000 + i,
                          horizon=3, advance_sim=advance)
        if sensor_radius is not None:
            agent._sensor_radius = sensor_radius
        env = ViabilityEnv(make_world(200000 + i))
        ep = run_episode(env, agent, horizon=HORIZON)
        rows.append({
            "seed": 100000 + i, "world": 200000 + i,
            "steps": ep.steps, "survived": bool(ep.survived),
            "energy": ep.energy, "integrity": ep.integrity,
            "meals": ep.resources_consumed,
            "moves": ep.action_counts.get("move", 0),
            "forages": ep.action_counts.get("forage", 0),
            "distance": ep.distance_travelled,
        })
    return rows


def summarise(rows):
    n = len(rows)
    return {
        "n": n,
        "alive": sum(r["survived"] for r in rows),
        "alive_rate": sum(r["survived"] for r in rows) / n,
        "total_meals": sum(r["meals"] for r in rows),
        "total_moves": sum(r["moves"] for r in rows),
        "mean_steps": sum(r["steps"] for r in rows) / n,
        "lives_with_moves": sum(1 for r in rows if r["moves"] > 0),
        "lives_with_meals": sum(1 for r in rows if r["meals"] > 0),
    }


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    data = json.loads(LEARNER.read_text(encoding="utf-8"))

    off = arm(data, False)
    on = arm(data, True)
    on_r = arm(data, True, sensor_radius=4.0)

    s_off, s_on, s_on_r = summarise(off), summarise(on), summarise(on_r)

    # paired survival difference (same seeds, deterministic)
    pairs = [(a["survived"], b["survived"]) for a, b in zip(off, on)]
    gained = sum(1 for a, b in pairs if b and not a)
    lost = sum(1 for a, b in pairs if a and not b)

    if s_on["total_moves"] == 0 or s_on["alive"] == 0:
        verdict = "S1_still_degenerate"
    elif gained - lost > 0:
        verdict = "S1_survival_gain_single_band"
    else:
        verdict = "S1_moves_but_no_gain"

    payload = {
        "docs": "1615", "prereg": "docs/1615",
        "nature": "two-arm same-seed comparison, ZERO new bands",
        "device": "make_world 200000+i, frozen learner band 2193000 v040, "
                  "mode=mechanism, horizon=3",
        "n_lives": N_LIVES, "horizon": HORIZON,
        "arm_off": s_off, "arm_on": s_on, "arm_on_sensor4": s_on_r,
        "paired": {"gained": gained, "lost": lost, "net": gained - lost},
        "verdict": verdict,
        "rows_off": off, "rows_on": on, "rows_on_sensor4": on_r,
        "limits": "single diagnostic band, NOT two independent bands (hard rule 3); "
                  "sim view uses TRUE distances while real sensing is noisy "
                  "(sensor_noise_std=0.2) => OPTIMISTIC simulation, pre-declared in "
                  "1615 s2; baseline arm is the degenerate device of docs/1614, "
                  "NOT v0.15 and NOT any main-line baseline; no online learning here",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("OFF:", json.dumps(s_off))
    print("ON :", json.dumps(s_on))
    print("ON(sensor_radius=4):", json.dumps(s_on_r))
    print("paired:", payload["paired"])
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())