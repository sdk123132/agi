"""v0.13 full-factorial experiment: counterfactual (marginal) trip pricing
and a "stand still until death" floor in the remaining-life plan.

Motivation (docs/104): p_body seed 906 dies at t=274 with 57.5 energy and two
25-charge resources still on the map ~17.5 away. The chain rejects them because
it prices a 12-step trip at 12 * step_cost = 42 against a 25 meal. But 12 * 1.5
of that is passive cost that is paid WHETHER THE AGENT WALKS OR RESTS: the
decision-relevant (counterfactual) cost is only the move surcharge 12 * 2.0 =
24, so the trip is worth +1. The energy ledger must still use the real cost.

Both flags default OFF, so the off/off arm must reproduce v0.11 (total 3.013)
condition by condition. 2x2 factorial x 7 worlds x 80 registered seeds.

Run: .venv\\Scripts\\python.exe scripts\\v013_marginal.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

_PLAN[0] = True

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")
ARMS = {
    "v011": (False, False),
    "marg": (True, False),
    "floor": (False, True),
    "both": (True, True),
}
# docs/103 §4 formal v0.11 numbers — the off/off arm must match exactly.
V011_EXPECTED = (0.975, 0.500, 0.475, 0.675, 0.375, 0.013, 0.000)


def episode(cond: str, seed: int, marginal: bool, floor: bool):
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True, marginal_pricing=marginal,
                        rest_floor=floor)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return obs.alive, obs.step


def main() -> None:
    rows = {}
    totals = {arm: 0.0 for arm in ARMS}
    steps_tot = {arm: 0.0 for arm in ARMS}
    print(f"{'condition':20s} " + " ".join(f"{a:>9s}" for a in ARMS)
          + f" {'mean_steps(v011)':>17s} {'mean_steps(both)':>17s}", flush=True)
    for ci, cond in enumerate(CONDS):
        band = list(SEED_BANDS[cond])
        n = len(band)
        rows[cond] = {}
        for arm, (mp, rf) in ARMS.items():
            out = [episode(cond, s, mp, rf) for s in band]
            surv = sum(1 for a, _ in out if a) / n
            msteps = sum(st for _, st in out) / n
            rows[cond][arm] = {"survival": surv, "mean_steps": msteps}
            totals[arm] += surv
            steps_tot[arm] += msteps
        cells = " ".join(f"{rows[cond][a]['survival']:>9.3f}" for a in ARMS)
        print(f"{cond:20s} {cells} "
              f"{rows[cond]['v011']['mean_steps']:>17.1f} "
              f"{rows[cond]['both']['mean_steps']:>17.1f}", flush=True)
        # docs/103 quotes 3 decimals; 1/80 = 0.0125 prints as 0.013.
        ok = abs(round(rows[cond]["v011"]["survival"], 3)
                 - V011_EXPECTED[ci]) < 1e-9
        if not ok:
            print(f"  !! v0.11 regression on {cond}: expected "
                  f"{V011_EXPECTED[ci]:.3f}", flush=True)
    print("-" * 90)
    print(f"{'TOTAL':20s} " + " ".join(f"{totals[a]:>9.3f}" for a in ARMS))
    print(f"{'delta vs v011':20s} "
          + " ".join(f"{totals[a]-totals['v011']:>+9.3f}" for a in ARMS))
    print(f"{'SUM mean steps':20s} "
          + " ".join(f"{steps_tot[a]:>9.1f}" for a in ARMS))

    out = ROOT / "results" / "curiosity_v013_marginal.json"
    out.write_text(json.dumps({
        "version": "0.13-experiment",
        "what": "2x2 marginal_pricing x rest_floor, 7x80, survival + mean steps",
        "arms": {k: list(v) for k, v in ARMS.items()},
        "rows": rows, "totals": totals, "sum_mean_steps": steps_tot,
        "v011_expected": V011_EXPECTED,
    }, indent=2))
    print(f"\nSaved -> {out}")


if __name__ == "__main__":
    main()
