"""docs/102 §6-1: does lifelong carry-over pay when the world DRIFTS?

The stationary experiment (docs/102 §3) showed carrying family priors never
helped — each life is an iid draw and the newborn prior already matches the
family, so carried evidence only adds staleness. The stated boundary was:
lifelong learning pays only if the world has persistence ACROSS lives.

This runner makes the world non-stationary: generation g of a lineage carries
24 - 2*g resources (floor 4), i.e. the family gets poorer every life. Three
arms, identical within-life policy:

  fresh  - newborn priors every life (the docs/97 control)
  carry  - family priors carried forward (rho counts, sigma, alpha)
  trend  - family priors carried forward AND extrapolated: the agent predicts
           the NEXT generation's density from the last two it measured
           (rho_next = 2*rho_last - rho_prev) and hands that in as its prior.
           Nothing tells it the generation number — the trend is inferred
           from its own measurements.

Hypothesis to falsify: under drift, carry/trend beat fresh on later lives.

Usage:
  python scripts/curiosity_drift.py --mode smoke
  python scripts/curiosity_drift.py --mode full --condition clean --lives 8
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_lifelong import one_life  # noqa: E402
from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

N0 = 24          # resources at generation 0
DROP_PER_GEN = 1 # fewer resources each generation (set by --drop)
FLOOR = 4        # never fewer than this
ARMS = ("fresh", "carry", "trend")

_DROP = [DROP_PER_GEN]


def drifting_world(condition: str, seed: int, gen: int):
    cfg = perturbed_world(condition, seed)
    n = max(FLOOR, N0 - _DROP[0] * gen)
    return replace(cfg, resources=tuple(r for r in cfg.resources[:n]))


def one_life_drift(agent, seed: int, gen: int) -> dict:
    cfg = drifting_world(agent.condition, seed, gen)
    env = ViabilityEnv(cfg)
    agent.cfg = cfg
    agent.stride = cfg.max_move_distance
    agent.inter = cfg.interaction_radius
    agent.step_cost = cfg.passive_energy_cost + cfg.move_energy_cost
    agent.meal = cfg.forage_energy_gain
    agent.sensor_r = cfg.sensor_radius
    agent.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        action = agent.act(obs)
        result = env.step(action)
        agent.learn_step(action, result.info, result.observation)
        obs = result.observation
        if result.done:
            break
    agent._close_segment()
    return {"seed": seed, "gen": gen, "n_res": len(cfg.resources),
            "steps": obs.step, "survived": obs.alive,
            "rho_hat": agent.rho_hat(), "sigma_hat": agent.sigma,
            "alpha_front": agent._alpha("frontier")}


def run_lineage(condition: str, seeds: list[int], lives: int) -> dict:
    proto = drifting_world(condition, seeds[0], 0)
    agents = {}
    for arm in ARMS:
        a = CuriosityAgent(proto)
        a.condition = condition
        agents[arm] = a
    rows = {arm: [] for arm in ARMS}
    hist_rho = {arm: [] for arm in ARMS}

    for gen, seed in enumerate(seeds[:lives]):
        for arm in ARMS:
            if arm == "fresh":
                agents[arm]._carry = None
            elif arm == "carry":
                agents[arm]._carry = agents[arm].export_carry()
            else:  # trend: extrapolate the next generation's density
                prev = hist_rho[arm][-1] if hist_rho[arm] else None
                prev2 = hist_rho[arm][-2] if len(hist_rho[arm]) >= 2 else None
                if prev is None:
                    agents[arm]._carry = None
                else:
                    rho_pred = prev if prev2 is None else max(
                        0.005, min(0.5, 2.0 * prev - prev2))
                    base = agents[arm].export_carry()
                    agents[arm]._carry = {**base,
                                          "discovered": rho_pred * 50.0,
                                          "new_cells_seen": 50.0}
            r = one_life_drift(agents[arm], seed, gen)
            rows[arm].append(r)
            hist_rho[arm].append(r["rho_hat"])
    return {"condition": condition, "seeds": list(seeds[:lives]),
            "rows": rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("smoke", "full"), required=True)
    ap.add_argument("--condition", default="clean")
    ap.add_argument("--lives", type=int, default=8)
    ap.add_argument("--drop", type=int, default=DROP_PER_GEN,
                    help="resources lost per generation")
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    _DROP[0] = args.drop

    band = list(SEED_BANDS[args.condition])
    lives = args.lives
    if args.mode == "smoke":
        band = band[:3]
        lives = 3

    lineages = []
    for start in range(0, len(band) - lives + 1, lives):
        lg = run_lineage(args.condition, band[start:start + lives], lives)
        lineages.append(lg)
        surv = {a: sum(r["survived"] for r in lg["rows"][a]) for a in ARMS}
        print(f"lineage seeds {lg['seeds'][0]}-{lg['seeds'][-1]} surviv={surv}",
              flush=True)

    by_gen = []
    for g in range(lives):
        row = {"gen": g + 1,
               "n_res": lineages[0]["rows"]["fresh"][g]["n_res"]}
        for arm in ARMS:
            vals = [lg["rows"][arm][g]["survived"] for lg in lineages]
            row[f"{arm}_surv"] = sum(vals) / len(vals)
            rho = [lg["rows"][arm][g]["rho_hat"] for lg in lineages]
            row[f"{arm}_rho"] = statistics.fmean(rho)
        by_gen.append(row)
        print(f"  gen {g+1} (n_res={row['n_res']:2d}) "
              + " ".join(f"{a}={row[f'{a}_surv']:.3f}" for a in ARMS)
              + f"  | rho " + " ".join(f"{a}={row[f'{a}_rho']:.3f}" for a in ARMS),
              flush=True)

    late = [r for r in by_gen if r["gen"] >= max(3, lives // 2 + 1)]
    summary = {arm: statistics.fmean(r[f"{arm}_surv"] for r in late)
               for arm in ARMS}
    print(f"LATE (gen >= {max(3, lives // 2 + 1)}): " +
          " ".join(f"{a}={summary[a]:.3f}" for a in ARMS), flush=True)

    out = ROOT / "results" / (f"curiosity_drift_{args.condition}"
                              f"_{lives}_d{args.drop}{args.tag}.json")
    out.write_text(json.dumps({"what": "docs/102 drift: lifelong priors under "
                               "a non-stationary family",
                               "condition": args.condition, "lives": lives,
                               "n_lineage": len(lineages),
                               "n0": N0, "drop": args.drop, "floor": FLOOR,
                               "by_gen": by_gen, "late": summary,
                               "lineages": lineages},
                              ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
