"""Diagnostic: how often does the chain FIRST HOP flip between adjacent steps,
and how much mileage is spent chasing a target that is then abandoned?

Motivation (docs/103 §5): a single greedy chain's first hop was observed to
flip back and forth between adjacent steps (p_body seed 915: t=11 food-0,
t=13 food-7). If that flip is systematic, the agent pays round-trip mileage
across clusters while re-planning every step.

This script does NOT change the agent. It only measures:
  - chain-to-chain flip rate (consecutive chain moves with different eid)
  - wasted mileage: distance walked toward a chain target that was then
    abandoned before arrival (distance to estimate still > 1.0)
  - total path length and the wasted fraction

Run: .venv\\Scripts\\python.exe scripts\\diagnose_chain_flip.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from scripts.floor_feasibility import oracle_episode  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

_PLAN[0] = True

CONDS = ("clean", "p_body", "p_dynamics", "p_resource_layout")


def measure(cond: str, seed: int) -> dict:
    cfg = perturbed_world(cond, seed)
    ag = CuriosityAgent(cfg, plan=True)
    ag.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()

    chain_moves = 0
    flips = 0
    seg_dist = 0.0          # mileage accumulated on the current chain target
    wasted = 0.0
    total_path = 0.0
    prev_eid = None
    prev_branch = None
    last_pos = obs.position
    # (chain target switches that happen after >0 distance walked)
    flip_after_walk = 0
    arrival_dist = []

    for _ in range(HORIZON):
        if not obs.alive:
            break
        before = dict(ag.census)
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        new_obs = r.observation
        changed = {k for k in ag.census if ag.census[k] != before.get(k, 0)}
        # plan_chain/plan_frontier fire every step under plan=True, so never
        # take "first changed key" as the branch — pick the explicit one.
        if "target_chain" in changed:
            branch = "target_chain"
        elif "target_frontier" in changed:
            branch = "target_frontier"
        elif "flee" in changed:
            branch = "flee"
        elif "forage" in changed:
            branch = "forage"
        elif "gamble_entity" in changed:
            branch = "gamble_entity"
        elif "rest_hold" in changed:
            branch = "rest_hold"
        elif "rest" in changed:
            branch = "rest"
        else:
            branch = "?"

        if branch == "target_chain":
            eid = ag._last_forage_id
            chain_moves += 1
            m = ag.ents.get(eid) if eid else None
            d_target = math.hypot(new_obs.position[0] - m["x"],
                                  new_obs.position[1] - m["y"]) if m else math.inf
            walked = math.hypot(new_obs.position[0] - last_pos[0],
                               new_obs.position[1] - last_pos[1])
            total_path += walked
            if prev_eid is not None and eid != prev_eid:
                flips += 1
                # abandoned previous target: if we never reached it, that walk was waste
                if seg_dist > 0 and arrival_dist and arrival_dist[-1] > 1.0:
                    wasted += seg_dist
                    flip_after_walk += 1
                seg_dist = 0.0
            seg_dist += walked
            arrival_dist.append(d_target)
        else:
            # leaving the chain branch (frontier / gamble / rest / forage):
            # a chain pursuit abandoned above 1.0 from its estimate is waste
            if prev_branch == "target_chain" and seg_dist > 0 \
                    and arrival_dist and arrival_dist[-1] > 1.0:
                wasted += seg_dist
            seg_dist = 0.0
            arrival_dist = []
            prev_eid = None
            walked = math.hypot(new_obs.position[0] - last_pos[0],
                               new_obs.position[1] - last_pos[1])
            total_path += walked
        prev_branch = branch
        if branch == "target_chain":
            prev_eid = ag._last_forage_id
        last_pos = new_obs.position
        obs = new_obs

    env_o = ViabilityEnv(perturbed_world(cond, seed))
    oracle_surv = oracle_episode(env_o)["survived"]
    return {"seed": seed, "steps": obs.step, "alive": obs.alive,
            "chain_moves": chain_moves, "flips": flips,
            "flip_after_walk": flip_after_walk,
            "wasted": wasted, "total_path": total_path,
            "oracle": oracle_surv}


def main() -> None:
    for cond in CONDS:
        band = list(SEED_BANDS[cond])
        rows = [measure(cond, s) for s in band]
        n = len(rows)
        n_flip = sum(1 for r in rows if r["flips"] > 0)
        mean_flip = sum(r["flips"] for r in rows) / n
        mean_flip_walk = sum(r["flip_after_walk"] for r in rows) / n
        mean_waste = sum(r["wasted"] for r in rows) / n
        mean_path = sum(r["total_path"] for r in rows) / n
        waste_frac = mean_waste / mean_path if mean_path else 0.0
        # only seeds where oracle survives but curiosity dies: the actionable set
        act = [r for r in rows if r["oracle"] and not r["alive"]]
        act_flip = sum(r["flips"] for r in act) / len(act) if act else 0.0
        act_waste = sum(r["wasted"] for r in act) / len(act) if act else 0.0
        act_path = sum(r["total_path"] for r in act) / len(act) if act else 0.0
        act_wf = act_waste / act_path if act_path else 0.0
        print(f"\n=== {cond} ({n} seeds) ===")
        print(f"  seeds with >=1 chain flip : {n_flip}/{n}")
        print(f"  chain flips / seed (all)  : {mean_flip:.2f}")
        print(f"  flips after walking       : {mean_flip_walk:.2f}")
        print(f"  wasted mileage / seed     : {mean_waste:.1f} "
              f"(path {mean_path:.1f}, {waste_frac*100:.1f}%)")
        print(f"  ACTIVE set (oracle yes, curiosity dead): {len(act)} seeds")
        if act:
            print(f"    flips/seed={act_flip:.2f} wasted={act_waste:.1f} "
                  f"path={act_path:.1f} waste_frac={act_wf*100:.1f}%")
        # top offenders in the active set
        for r in sorted(act, key=lambda r: -r["wasted"])[:5]:
            print(f"    seed {r['seed']}: steps={r['steps']} flips={r['flips']} "
                  f"wasted={r['wasted']:.1f}/{r['total_path']:.1f}")


if __name__ == "__main__":
    main()
