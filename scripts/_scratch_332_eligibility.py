"""docs/332 remote: is the plan slot eligible for a judgment at all?

Paired transfer vs scratch on the same seeds; per step record the plan decision
(1 = frontier) and the logit. Report the sign-disagreement rate between arms.

output: results/plan_slot_eligibility_20261108.json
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


def plan_features(agent, energy):
    n_res = max(1, getattr(agent, "n_resources", 1))
    return np.array([
        (HORIZON - agent.t) / HORIZON, max(0.0, energy) / 100.0,
        np.log1p(len(agent.frontier)), agent.rho_hat() * 100.0, 0.0,
        agent.t / 20.0, agent.discovered / n_res,
        agent.meal / max(1e-6, agent.step_cost), agent.sigma,
        agent.sense_lo / 8.0, len(agent.obs_cells) / N_CELLS, 1.0], dtype=float)


def run_life(carrier, cfg, zbar, learn):
    state = {"zbar": float(zbar), "n": 1}
    box = {}
    dec, logits = [], []

    def hook(new_cells, steps, dist, agent, energy):
        box["x"] = plan_features(agent, energy)
        box["hit"] = True
        box["t"] = agent.t
        # docs/332 correction: return the LEGACY frontier value, not 0.0. A constant 0
        # makes value = -steps*cost < 0, so front_target is never set and plan_hook is
        # never consulted - which is exactly why docs/330/331 produced all-zero cells.
        return float(new_cells) * float(agent.rho_hat())

    def plan_hook(chain_value, front_value, agent):
        x = plan_features(agent, 90.0)
        lg = float(carrier.predict(x)) - state["zbar"]
        logits.append(lg)
        dec.append(1 if lg >= 0.0 else 0)
        return lg

    agent = CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan_min_lo=True, frontier_value_hook=hook,
                           plan_hook=plan_hook)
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
            if learn:
                label = (meals - pending[3]) / float(W)
                carrier.train_step(pending[0], meals - pending[3], W)
                state["n"] += 1
                state["zbar"] += (label - state["zbar"]) / state["n"]
            pending = None
    return {"dec": dec, "logits": logits}


def task(args):
    family, seed, arm, snapshot, zbar_src = args
    cfg = transfer_world(family, seed)
    if arm == "transfer":
        r = run_life(NeuralCarrier.from_snapshot(snapshot, lr=0.01), cfg, zbar_src, True)
    else:
        r = run_life(NeuralCarrier(seed=7, lr=0.01), cfg, 0.2, True)
    r.update({"family": family, "seed": seed, "arm": arm})
    return r


def main() -> int:
    out_path = os.path.join(ROOT, "results", "plan_slot_eligibility_20261108.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    import scripts._scratch_330_plan_judge as J  # reuse the frozen source training
    snapshot, zbar_src, n_labels = J.train_source_arm()
    print("source trained labels=%d zbar=%.4f" % (n_labels, zbar_src), flush=True)

    tasks = [(fam, base + i, arm, snapshot, zbar_src) for fam in FAMILIES
             for base, n in SEGMENTS for i in range(n) for arm in ("transfer", "scratch")]
    print("lives", len(tasks), flush=True)
    with Pool(int(os.environ.get("PLAN_WORKERS", "6"))) as pool:
        rows = pool.map(task, tasks, chunksize=32)

    out = {"registry": "docs/332", "zbar_source": zbar_src, "families": {}}
    for fam in FAMILIES:
        sub = [r for r in rows if r["family"] == fam]
        by = {}
        for r in sub:
            by.setdefault((r["seed"], r["arm"]), r)
        seeds = sorted({r["seed"] for r in sub})
        rates, t_med, s_med, t_neg, s_neg = [], [], [], [], []
        for s in seeds:
            a, b = by.get((s, "transfer")), by.get((s, "scratch"))
            if not a or not b:
                continue
            na, nb = len(a["dec"]), len(b["dec"])
            m = min(na, nb)
            if m == 0:
                continue
            diff = sum(1 for i in range(m) if a["dec"][i] != b["dec"][i])
            rates.append(diff / m)
            t_med.append(float(np.median(a["logits"])) if a["logits"] else 0.0)
            s_med.append(float(np.median(b["logits"])) if b["logits"] else 0.0)
            t_neg.append(float(np.mean([1 if x < 0 else 0 for x in a["logits"]])) if a["logits"] else 0.0)
            s_neg.append(float(np.mean([1 if x < 0 else 0 for x in b["logits"]])) if b["logits"] else 0.0)
        out["families"][fam] = {
            "seeds": len(rates),
            "sign_disagreement_rate": float(np.mean(rates)) if rates else None,
            "sign_disagreement_p90": float(np.quantile(rates, 0.9)) if rates else None,
            "transfer_logit_median": float(np.median(t_med)) if t_med else None,
            "scratch_logit_median": float(np.median(s_med)) if s_med else None,
            "transfer_neg_share": float(np.mean(t_neg)) if t_neg else None,
            "scratch_neg_share": float(np.mean(s_neg)) if s_neg else None,
        }
    out["verdict"] = {fam: (v["sign_disagreement_rate"] or 0) >= 0.10
                      for fam, v in out["families"].items()}
    out["seconds"] = round(time.time() - t0, 1)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    for fam, v in out["families"].items():
        print(fam, "disagree", round(v["sign_disagreement_rate"], 4),
              "logit med T/S", round(v["transfer_logit_median"], 4), round(v["scratch_logit_median"], 4),
              "neg share T/S", round(v["transfer_neg_share"], 3), round(v["scratch_neg_share"], 3))
    print("verdict", out["verdict"], "seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
