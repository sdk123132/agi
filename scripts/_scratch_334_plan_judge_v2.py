"""docs/334 remote: plan-slot judgment, harness fixed.

The only change vs docs/330: frontier_value_hook returns the legacy hand-written value
(new_cells * rho_hat) instead of a constant 0.0, so front_target can be set and
plan_hook is actually consulted (docs/333).

output: results/plan_slot_judge_v2_20261108.json
"""
from __future__ import annotations

import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent, N_CELLS
from scripts.l2real_neural_transfer import HORIZON, THETA, W
from scripts.neural_carrier import NeuralCarrier
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILIES = ["sparse_short6", "sense_long"]
SEGMENTS = [(949100 + 50 * i, 50) for i in range(4)] + [(949600 + 50 * i, 50) for i in range(4)]
T_ONE = 1.894579


def plan_features(agent, energy):
    n_res = max(1, getattr(agent, "n_resources", 1))
    return np.array([
        (HORIZON - agent.t) / HORIZON, max(0.0, energy) / 100.0,
        np.log1p(len(agent.frontier)), agent.rho_hat() * 100.0, 0.0,
        agent.t / 20.0, agent.discovered / n_res,
        agent.meal / max(1e-6, agent.step_cost), agent.sigma,
        agent.sense_lo / 8.0, len(agent.obs_cells) / N_CELLS, 1.0], dtype=float)


def run_life(carrier, cfg, zbar, learn, use_plan):
    state = {"zbar": float(zbar), "n": 1}
    box = {}

    def hook(new_cells, steps, dist, agent, energy):
        box["x"] = plan_features(agent, energy)
        box["hit"] = True
        box["t"] = agent.t
        return float(new_cells) * float(agent.rho_hat())   # legacy value

    def plan_hook(chain_value, front_value, agent):
        return float(carrier.predict(plan_features(agent, 90.0))) - state["zbar"]

    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook,
                           plan_hook=plan_hook if use_plan else None)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps, pending, meals50 = 0, None, None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        meals = agent.census.get("forage", 0)
        if box.pop("hit", False) and pending is None:
            pending = (box["x"], box["t"], steps, meals)
        if pending is not None and steps - pending[2] >= W:
            if learn:
                label = (meals - pending[3]) / float(W)
                carrier.train_step(pending[0], meals - pending[3], W)
                state["n"] += 1
                state["zbar"] += (label - state["zbar"]) / state["n"]
            pending = None
        if steps == 50:
            meals50 = meals
    return {"alive": int(steps >= HORIZON), "steps": steps,
            "meals50": float(meals50 if meals50 is not None else agent.census.get("forage", 0))}


def task(args):
    family, seed, arm, snapshot, zbar_src = args
    cfg = transfer_world(family, seed)
    if arm == "legacy":
        r = run_life(NeuralCarrier(seed=7, lr=0.0), cfg, 0.0, False, False)
    elif arm == "transfer":
        r = run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01), cfg, zbar_src, True, True)
    else:
        r = run_life(NeuralCarrier(seed=7, lr=0.01), cfg, 0.2, True, True)
    r.update({"seed": seed, "arm": arm, "family": family})
    return r


def main() -> int:
    out_path = os.path.join(ROOT, "results", "plan_slot_judge_v2_20261108.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    import scripts._scratch_330_plan_judge as J
    snapshot, zbar_src, n_labels = J.train_source_arm()
    print("source labels=%d zbar=%.4f" % (n_labels, zbar_src), flush=True)
    tasks = [(fam, base + i, arm, snapshot, zbar_src) for fam in FAMILIES
             for base, n in SEGMENTS for i in range(n)
             for arm in ("legacy", "transfer", "scratch")]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("PLAN_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=32)

    out = {"registry": "docs/334", "zbar_source": zbar_src,
           "design": {"families": FAMILIES, "segments": [list(s) for s in SEGMENTS],
                      "horizon": HORIZON, "lives": len(tasks)}, "families": {}}
    for fam in FAMILIES:
        sub = [r for r in rows if r["family"] == fam]
        arms = {}
        for arm in ("legacy", "transfer", "scratch"):
            segs = []
            for si, (base, n) in enumerate(SEGMENTS):
                seg = [r for r in sub if r["arm"] == arm and base <= r["seed"] < base + n]
                segs.append({"segment": si, "base": base,
                             "alive": float(np.mean([x["alive"] for x in seg])),
                             "meals50": float(np.mean([x["meals50"] for x in seg]))})
            arms[arm] = segs
        e1 = [(arms["transfer"][i]["alive"] - arms["scratch"][i]["alive"]) * 100 for i in range(8)]
        e2 = [arms["transfer"][i]["meals50"] - arms["scratch"][i]["meals50"] for i in range(8)]
        e2a = np.array(e2)
        sd = float(e2a.std(ddof=1))
        ci = [float(e2a.mean() - T_ONE * sd / np.sqrt(8)), float(e2a.mean() + T_ONE * sd / np.sqrt(8))]
        out["families"][fam] = {"arms": arms, "E1_pp_segments": e1, "E2_segments": e2,
                                "E2_mean": float(e2a.mean()), "E2_sd": sd, "E2_one_sided_ci": ci,
                                "E2_same_sign": int((np.sign(e2a) == np.sign(e2a.mean())).sum()),
                                "E2_main_ok": bool(e2a.mean() >= 1.0 and ci[0] > 0
                                                   and int((np.sign(e2a) == np.sign(e2a.mean())).sum()) == 8)}
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    for fam, v in out["families"].items():
        print(fam, "E2 mean %.3f ci %s same %d/8 ok %s" % (
            v["E2_mean"], [round(x, 3) for x in v["E2_one_sided_ci"]], v["E2_same_sign"],
            v["E2_main_ok"]))
        print("  E1", [round(x, 2) for x in v["E1_pp_segments"]])
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
