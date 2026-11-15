"""docs/101 lifelong experiment: does experience compound across lives?

Every earlier version started each life from zero — the world model lived only
300 steps. A real embodied learner should ACCUMULATE what it learns about the
world family. This runner gives one agent 20 consecutive lives and carries
exactly three family priors between them:

  * discovered / new_cells_seen     -> the density estimate rho_hat
  * sigma                            -> self-measured sensor noise
  * cal["frontier"]                  -> measured payoff ratio of sweeps

The MAP resets every life (ents/hazs/obs_cells/frontier/field/depleted) — the
agent remembers the family, never the floor plan. Each life runs on a DIFFERENT
world seed, so what it carries must be the family, not one layout.

Control arm: a fresh agent each life on the same seed sequence, so any
difference is attributable to carry-over alone (the within-life policy is
byte-identical: same code, same version).

Metric: survival rate by life index, paired across seeds.

Usage:
  python scripts/curiosity_lifelong.py --mode smoke
  python scripts/curiosity_lifelong.py --mode full --condition p_vision
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

LIVES = 20


def one_life(agent, seed: int) -> dict:
    cfg = perturbed_world(agent.condition, seed)
    env = ViabilityEnv(cfg)
    agent.cfg = cfg  # a new world every life, same policy constants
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
    return {"seed": seed, "steps": obs.step, "survived": obs.alive,
            "rho_hat": agent.rho_hat(), "sigma_hat": agent.sigma,
            "alpha_front": agent._alpha("frontier")}


def run_seed(condition: str, seeds: list[int], carry_mode: str = "full") -> dict:
    """One seed *trajectory*: LEARNED (carry-over) vs FRESH (from zero each life).

    carry_mode picks WHICH family priors survive into the next life, so the
    ablation can say which one helps and which one poisons:
      full   - counts + sigma + calibration (the v0.7 default)
      counts - density evidence only
      sigma  - measured sensor noise only
      cal    - sweep payoff ratio only
    """
    proto = perturbed_world(condition, seeds[0])
    learned = CuriosityAgent(proto)
    learned.condition = condition
    fresh = CuriosityAgent(proto)
    fresh.condition = condition
    rows_learned, rows_fresh = [], []
    for seed in seeds:
        rows_learned.append(one_life(learned, seed))
        full = learned.export_carry()
        lean = {"discovered": 0, "new_cells_seen": 0, "sigma": 0.4,
                "cal": {"chain": [0.0, 0.0], "frontier": [0.0, 0.0]}}
        if carry_mode == "full":
            carried = full
        elif carry_mode == "counts":
            carried = {**lean, "discovered": full["discovered"],
                       "new_cells_seen": full["new_cells_seen"]}
        elif carry_mode == "sigma":
            carried = {**lean, "sigma": full["sigma"]}
        elif carry_mode == "cal":
            carried = {**lean, "cal": full["cal"]}
        else:
            carried = None
        learned._carry = carried
        rows_fresh.append(one_life(fresh, seed))
        fresh._carry = None
    return {"condition": condition, "carry_mode": carry_mode,
            "learned": rows_learned, "fresh": rows_fresh}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("smoke", "full"), required=True)
    ap.add_argument("--condition", default="p_vision")
    ap.add_argument("--lives", type=int, default=LIVES)
    ap.add_argument("--carry-mode", default="full",
                    choices=("full", "counts", "sigma", "cal", "none"))
    ap.add_argument("--seed-start", type=int, default=0)
    ap.add_argument("--seed-count", type=int, default=0)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    band = list(SEED_BANDS[args.condition])
    if args.seed_count:
        band = band[args.seed_start:args.seed_start + args.seed_count]
    if args.mode == "smoke":
        band = band[:3]
        args.lives = min(args.lives, 5)
    lives = min(args.lives, len(band))

    # Each trajectory consumes `lives` consecutive seeds and the next
    # trajectory starts after it, so trajectories are independent.
    trajs = []
    for start in range(0, len(band) - lives + 1, lives):
        trajs.append(run_seed(args.condition, band[start:start + lives],
                              args.carry_mode))
        lr = trajs[-1]
        print(f"traj seeds {lr['learned'][0]['seed']}-{lr['learned'][-1]['seed']} "
              f"learned_surv={sum(r['survived'] for r in lr['learned'])}/{lives} "
              f"fresh_surv={sum(r['survived'] for r in lr['fresh'])}/{lives}",
              flush=True)

    # aggregate by life index
    by_life = []
    for i in range(lives):
        ls = [t["learned"][i]["survived"] for t in trajs]
        fs = [t["fresh"][i]["survived"] for t in trajs]
        by_life.append({"life": i + 1,
                        "learned_survival": sum(ls) / len(ls),
                        "fresh_survival": sum(fs) / len(fs),
                        "n": len(ls)})

    def block(rows, lo, hi):
        rs = [r for r in rows if lo <= r["life"] <= hi]
        if not rs:
            return {"learned": None, "fresh": None}
        return {"learned": statistics.fmean(r["learned_survival"] for r in rs),
                "fresh": statistics.fmean(r["fresh_survival"] for r in rs)}

    blocks = {f"lives_{lo}-{hi}": block(by_life, lo, hi)
              for lo, hi in ((1, 2), (3, 5), (6, 10), (11, lives))}
    for k, v in blocks.items():
        if v["learned"] is None:
            print(f"  {k:12s} (no lives in range)")
            continue
        print(f"  {k:12s} learned={v['learned']:.3f} fresh={v['fresh']:.3f} "
              f"delta={v['learned'] - v['fresh']:+.3f}", flush=True)
    print("NOTE: the harness clones CuriosityAgent; resumes are identical in "
          "policy, so any delta is carry-over.", flush=True)

    out = ROOT / "results" / (f"curiosity_lifelong_{args.condition}"
                              f"_{args.carry_mode}{args.tag}.json")
    out.write_text(json.dumps({"what": "docs/101 lifelong carry-over",
                               "condition": args.condition,
                               "lives": lives, "n_traj": len(trajs),
                               "by_life": by_life, "blocks": blocks,
                               "trajectories": [
                                   {"seeds": [r["seed"] for r in t["learned"]],
                                    "learned": t["learned"],
                                    "fresh": t["fresh"]} for t in trajs],
                               }, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
