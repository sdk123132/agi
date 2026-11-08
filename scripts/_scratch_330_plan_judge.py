"""docs/330 remote runner: transfer judgment on the plan slot.

plan logit = carrier.predict(x_plan) - zbar, where zbar is the mean training label
(meals/W) for that arm; prefer_chain = logit < 0.

Arms: transfer (source snapshot + source zbar), scratch (trains per life, running zbar),
legacy (plan_hook=None).  2 families x 8 segments x 50 seeds x 3 arms = 2400 lives.

Anchor: legacy arm on sparse_short6 must match the local docs/313 numbers (checked
client-side after the pull).
"""
from __future__ import annotations

import json
import math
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
from scripts.l2real_neural_transfer import HORIZON, THETA, W, train_source
from scripts.neural_carrier import NeuralCarrier
from scripts.seg_stats import segment_stats
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILIES = ["sparse_short6", "sense_long"]
SEGMENTS = [(949100 + 50 * i, 50) for i in range(4)] + [(949600 + 50 * i, 50) for i in range(4)]


def plan_features(agent, energy):
    n_res = max(1, getattr(agent, "n_resources", 1))
    return np.array([
        (HORIZON - agent.t) / HORIZON,
        max(0.0, energy) / 100.0,
        np.log1p(len(agent.frontier)),
        agent.rho_hat() * 100.0,
        0.0,
        agent.t / 20.0,
        agent.discovered / n_res,
        agent.meal / max(1e-6, agent.step_cost),
        agent.sigma,
        agent.sense_lo / 8.0,
        len(agent.obs_cells) / N_CELLS,
        1.0,
    ], dtype=float)


def run_life(carrier, cfg, zbar, learn, use_hook):
    state = {"zbar": float(zbar), "n": 1}
    box = {}

    def hook(new_cells, steps, dist, agent, energy):
        box["x"] = plan_features(agent, energy)
        box["hit"] = True
        box["t"] = agent.t
        return 0.0  # frontier-value slot stays hand-written

    def plan_hook(chain_value, front_value, agent):
        x = plan_features(agent, energy=90.0 if agent.prev_energy is None else agent.prev_energy)
        return float(carrier.predict(x)) - state["zbar"]

    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook,
                           plan_hook=plan_hook if use_hook else None)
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
            label = (meals - pending[3]) / float(W)
            if learn:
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


def train_source_arm():
    """docs/180/193 source training, plus the label mean (meals/W) used as the plan zbar."""
    carrier = NeuralCarrier(seed=11, lr=0.01)
    labels = []
    for i in range(60):
        cfg = transfer_world("sparse_mid6", 950_100 + i)
        box = {}

        def hook(new_cells, steps, dist, agent, energy):
            box["x"] = plan_features(agent, energy)
            box["hit"] = True
            box["t"] = agent.t
            return 0.0

        agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                               mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook)
        agent.reset()
        env = ViabilityEnv(cfg)
        obs = env.reset()
        steps, pending = 0, None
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
                y = meals - pending[3]
                carrier.train_step(pending[0], y, W)
                labels.append(y / float(W))
                pending = None
    zbar = float(np.mean(labels)) if labels else 0.2
    return carrier.snapshot(), zbar, len(labels)


def main() -> int:
    out_path = os.path.join(ROOT, "results", "plan_slot_judge_20261108.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    snapshot, zbar_src, n_labels = train_source_arm()
    print("source trained, labels=%d zbar=%.4f" % (n_labels, zbar_src), flush=True)
    tasks = [(fam, base + i, arm, snapshot, zbar_src) for fam in FAMILIES for base, n in SEGMENTS
             for i in range(n) for arm in ("legacy", "transfer", "scratch")]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("PLAN_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=32)

    out = {"registry": "docs/330", "zbar_source": zbar_src,
           "design": {"families": FAMILIES, "segments": [list(s) for s in SEGMENTS],
                      "horizon": HORIZON, "lives": len(tasks)}, "families": {}}
    for fam in FAMILIES:
        sub = [r for r in rows if r["family"] == fam]
        blk = {}
        for arm in ("legacy", "transfer", "scratch"):
            arm_rows = [r for r in sub if r["arm"] == arm]
            blk[arm] = {"segments": []}
            for si, (base, n) in enumerate(SEGMENTS):
                seg = [r for r in arm_rows if base <= r["seed"] < base + n]
                blk[arm]["segments"].append({
                    "segment": si, "base": base,
                    "alive": float(np.mean([x["alive"] for x in seg])),
                    "meals50": float(np.mean([x["meals50"] for x in seg]))})
        out["families"][fam] = {"arms": blk, "seed_rows": sorted(sub, key=lambda r: (r["seed"], r["arm"]))}
        # E1/E2 from segment values
        e1 = [(blk["transfer"]["segments"][i]["alive"] - blk["scratch"]["segments"][i]["alive"]) * 100
              for i in range(len(SEGMENTS))]
        e2 = [(blk["transfer"]["segments"][i]["meals50"] - blk["scratch"]["segments"][i]["meals50"])
              for i in range(len(SEGMENTS))]
        out["families"][fam]["E1_pp_segments"] = e1
        out["families"][fam]["E2_segments"] = e2
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    for fam in FAMILIES:
        print(fam, "E1", [round(x, 2) for x in out["families"][fam]["E1_pp_segments"]])
        print(fam, "E2", [round(x, 3) for x in out["families"][fam]["E2_segments"]])
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
