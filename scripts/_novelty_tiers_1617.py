"""docs/1617 three-tier comparison: novelty prior off / P0 / P1 / P2.

All tiers share the same design constant (25.0 energy per expected resource) and
the same seeds. P2 knows the world resource count => NEAR-ORACLE CONTROL ONLY,
never an adoption candidate (docs/1617 s3).

ZERO new seed bands: reuses diagnostic worlds 200000+i. Refuses overwrite.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.chain import mechanism as M
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode

OUT = ROOT / "results" / "novelty_tiers_1617.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
N_LIVES = 40
HORIZON = 100


def arm(data, prior, hint=None):
    rows = []
    for i in range(N_LIVES):
        learner = MechLearner.from_dict(data["learner"])
        agent = MechAgent(learner, mode="mechanism", seed=100000 + i,
                          horizon=3, advance_sim=True, novelty_prior=prior)
        if prior == "P2":
            agent._resource_count_hint = hint
        env = ViabilityEnv(make_world(200000 + i))
        ep = run_episode(env, agent, horizon=HORIZON)
        rows.append({
            "seed": 100000 + i, "world": 200000 + i,
            "steps": ep.steps, "survived": bool(ep.survived),
            "energy": ep.energy, "meals": ep.resources_consumed,
            "moves": ep.action_counts.get("move", 0),
            "forages": ep.action_counts.get("forage", 0),
            "distance": ep.distance_travelled,
        })
    return rows


def summ(rows):
    n = len(rows)
    return {
        "n": n, "alive": sum(r["survived"] for r in rows),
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
    M.NOVELTY_TERM_ENABLED = True

    tiers = {}
    tiers["off"] = arm(data, "off")
    tiers["P0"] = arm(data, "P0")
    tiers["P1"] = arm(data, "P1")
    tiers["P2_control"] = arm(data, "P2", hint=24)

    s = {k: summ(v) for k, v in tiers.items()}

    if s["P1"]["total_moves"] == 0:
        verdict = "S1_P0_still_static"      # P1 also static => cold start unbroken
    elif s["P1"]["alive"] > 0:
        verdict = "S1_P1_moves_single_band"
    else:
        verdict = "S1_P1_moves_but_all_die"

    payload = {
        "docs": "1617", "prereg": "docs/1617",
        "authorization": "D-2026-11-17-01 item 1",
        "nature": "four-tier same-seed comparison, ZERO new bands",
        "n_lives": N_LIVES, "horizon": HORIZON,
        "design_constant_energy_per_resource": 25.0,
        "summaries": s, "verdict": verdict,
        "rows": tiers,
        "limits": "single diagnostic band, NOT two independent bands (hard rule 3); "
                  "P2 knows RESOURCE_COUNT => NEAR-ORACLE CONTROL, never an adoption "
                  "candidate; P1's existence prior (>=1 resource in arena) is NOT yet "
                  "ruled legitimate -- that judgement is the owner's; "
                  "advance_sim view is still re-filtered from the already-visible list "
                  "(docs/1616), so the sim remains optimistic about TRUE distances; "
                  "no online learning in this device",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in s.items():
        print(f"{k:12s}", json.dumps(v))
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())