"""docs/557 probe: can decision-state features predict the paired-rollout delta?

Forks each eligible frontier decision into a frontier-first and a chain-first
life, labels by E_front(300) - E_chain(300) (dead = 0), and fits two feature
sets per family with leave-one-block-out validation:
  new8 = [chain, e_frac, st_f, st_c, reach_f, reach_c, rho, cells]
  old6 = [cells, 1/st_f, rho, known, med_rem, e_frac]   (docs/534 baseline)

output: results/value_diff_v2_probe_20261116.json
"""
from __future__ import annotations

import copy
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

from scripts.curiosity_exploration import CuriosityAgent, GRID_N
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

BANDS = {"sparse_short6": 1123000, "sparse_mid6": 1124200, "sense_long": 1125400}
BLOCKS, SEEDS, SAMPLE, TMAX = 12, 6, 2, 200
_orig_chain = CuriosityAgent._harvest_chain
_orig_move = CuriosityAgent._move_toward


def _w_chain(self, pos, energy, max_hops=8):
    out = _orig_chain(self, pos, energy, max_hops)
    self._p557_chain = out
    return out


def _w_move(self, pos, tx, ty):
    self._p557_move = (tx, ty)
    return _orig_move(self, pos, tx, ty)


CuriosityAgent._harvest_chain = _w_chain
CuriosityAgent._move_toward = _w_move


def build(cfg):
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
    agent.reset()
    return agent


def reach_count(agent, tx, ty, energy_left):
    return sum(1 for eid, m in agent.ents.items()
               if eid not in agent.depleted and m["rem"] > 0
               and math.hypot(m["x"] - tx, m["y"] - ty) * agent.step_cost <= max(0.0, energy_left))


def rollout(agent, env, obs, first):
    a = first
    for _ in range(HORIZON):
        if not obs.alive:
            return 0.0
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        if not obs.alive:
            return 0.0
        a = agent.act(obs)
    return float(obs.energy)


def life(args):
    family, blk, seed = args
    cfg = transfer_world(family, seed)
    agent, env = build(cfg), ViabilityEnv(cfg)
    obs = env.reset()
    picks, steps = [], 0
    while steps < HORIZON and obs.alive and len(picks) < SAMPLE:
        before = agent.census.get("plan_frontier", 0)
        pos, energy = obs.position, obs.energy
        snap = (copy.deepcopy(agent), copy.deepcopy(env))
        agent._p557_move = None
        a = agent.act(obs)
        after = agent.census.get("plan_frontier", 0)
        ch = getattr(agent, "_p557_chain", (0.0, None, 0, 0.0))
        tgt = getattr(agent, "_p557_move", None)
        if (after > before and steps <= TMAX and ch[1] is not None
                and tgt is not None and a.kind.value == "move"):
            d_f = math.hypot(tgt[0] - pos[0], tgt[1] - pos[1])
            d_c = math.hypot(ch[1][0] - pos[0], ch[1][1] - pos[1])
            st_f = max(1, math.ceil(d_f / agent.stride_plan))
            st_c = max(1, math.ceil(d_c / agent.stride_plan))
            r = agent.sensor_r
            cells = sum(
                1 for ii in range(max(0, int(tgt[0] - r)), min(GRID_N - 1, int(tgt[0] + r)) + 1)
                for jj in range(max(0, int(tgt[1] - r)), min(GRID_N - 1, int(tgt[1] + r)) + 1)
                if (ii, jj) not in agent.obs_cells
                and math.hypot(ii + 0.5 - tgt[0], jj + 0.5 - tgt[1]) <= r)
            rems = sorted(m["rem"] for eid, m in agent.ents.items()
                          if eid not in agent.depleted and m["rem"] > 0)
            new8 = [ch[0], energy / cfg.max_energy, st_f, st_c,
                    reach_count(agent, tgt[0], tgt[1], energy - st_f * agent.step_cost),
                    reach_count(agent, ch[1][0], ch[1][1], energy - st_c * agent.step_cost),
                    agent.rho_hat(), float(cells)]
            old6 = [float(cells), 1.0 / st_f, agent.rho_hat(), float(len(rems)),
                    rems[len(rems) // 2] if rems else 0.0, energy / cfg.max_energy]
            picks.append({"t": steps, "pos": pos, "obs": obs, "target": tuple(tgt),
                          "chain_first": tuple(ch[1][:2]), "new8": new8, "old6": old6,
                          "snap": snap})
        r2 = env.step(a)
        agent.learn_step(a, r2.info, r2.observation)
        obs = r2.observation
        steps += 1

    out = []
    for p in picks:
        ag0, ev0 = p["snap"]
        got = {}
        for name, tgt in (("front", p["target"]), ("chain", p["chain_first"])):
            ag2, ev2 = copy.deepcopy(ag0), copy.deepcopy(ev0)
            first = ag2._move_toward(p["pos"], tgt[0], tgt[1])
            got[name] = rollout(ag2, ev2, p["obs"], first)
        out.append({"family": family, "block": blk, "seed": seed, "t": p["t"],
                    "de": round(got["front"] - got["chain"], 3),
                    "new8": p["new8"], "old6": p["old6"]})
    return out


def loo_r2(rows, key, blocks):
    X = np.array([r[key] + [1.0] for r in rows], dtype=float)
    y = np.array([r["de"] for r in rows], dtype=float)
    b = np.array([r["block"] for r in rows])
    pred = np.zeros_like(y)
    for blk in blocks:
        tr, te = b != blk, b == blk
        if tr.sum() <= X.shape[1] or te.sum() == 0:
            pred[te] = y[tr].mean() if tr.any() else 0.0
            continue
        w, *_ = np.linalg.lstsq(X[tr], y[tr], rcond=None)
        pred[te] = X[te] @ w
    ss = float(((y - pred) ** 2).sum())
    tot = float(((y - y.mean()) ** 2).sum())
    w, *_ = np.linalg.lstsq(X, y, rcond=None)
    ss_in = float(((y - X @ w) ** 2).sum())
    return {"n": len(rows), "r2_out": round(1 - ss / tot, 4) if tot else None,
            "r2_in": round(1 - ss_in / tot, 4) if tot else None,
            "weights": [round(float(v), 6) for v in w]}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "value_diff_v2_probe_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, BANDS[fam] + 100 * b, BANDS[fam] + 100 * b + s)
             for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        chunks = pool.map(life, tasks, chunksize=2)
    rows = [r for c in chunks for r in c]
    out = {"registry": "docs/557", "bands": BANDS, "blocks": BLOCKS, "seeds": SEEDS,
           "seconds": round(time.time() - t0, 1), "decisions": len(rows), "families": {}}
    for fam in BANDS:
        sub = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        out["families"][fam] = {"blocks": len(blocks),
                                "new8": loo_r2(sub, "new8", blocks),
                                "old6": loo_r2(sub, "old6", blocks),
                                "de_mean": round(float(np.mean([r["de"] for r in sub])), 3),
                                "de_sd": round(float(np.std([r["de"] for r in sub], ddof=1)), 3)}
    json.dump({"summary": out, "rows": rows},
              open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for fam, v in out["families"].items():
        print("%-14s n=%3d new8 out %+.4f in %+.4f | old6 out %+.4f | de %.1f (sd %.1f)"
              % (fam, v["new8"]["n"], v["new8"]["r2_out"], v["new8"]["r2_in"],
                 v["old6"]["r2_out"], v["de_mean"], v["de_sd"]))
    print("seconds", out["seconds"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
