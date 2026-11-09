"""docs/538 probe: is the DECISION currency (life-step difference) learnable?

For each 'frontier preferred and a chain exists' decision, fork the same state:
  A = take the frontier move the policy actually chose
  B = take the chain's first move
then run both lives to death with the same v1 policy.  Target = steps_A - steps_B.
Features = the same six self-measured ones as docs/534.

No engine edit; _harvest_chain is wrapped only to read its return value.

output: results/difference_probe_20261116.json
"""
from __future__ import annotations

import copy
import dataclasses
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

BANDS = {"sparse_short6": 1087300, "sparse_mid6": 1088500, "sense_long": 1089700}
BLOCKS, SEEDS, SAMPLE, TMAX = 12, 6, 2, 200
_orig = CuriosityAgent._harvest_chain
_orig_move = CuriosityAgent._move_toward


def _wrapped_move(self, pos, tx, ty):
    self._p538_move = (tx, ty)
    return _orig_move(self, pos, tx, ty)


CuriosityAgent._move_toward = _wrapped_move


def _wrapped(self, pos, energy, max_hops=8):
    out = _orig(self, pos, energy, max_hops)
    self._p538_chain = out
    return out


CuriosityAgent._harvest_chain = _wrapped


def build(cfg):
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True, plan_full_lo=True)
    agent.reset()
    return agent


def feats(agent, pos, target, cfg, energy):
    d = math.hypot(target[0] - pos[0], target[1] - pos[1])
    steps = max(1, math.ceil(d / agent.stride_plan))
    r = agent.sensor_r
    cx, cy = target
    cells = sum(
        1 for ii in range(max(0, int(cx - r)), min(GRID_N - 1, int(cx + r)) + 1)
        for jj in range(max(0, int(cy - r)), min(GRID_N - 1, int(cy + r)) + 1)
        if (ii, jj) not in agent.obs_cells and math.hypot(ii + 0.5 - cx, jj + 0.5 - cy) <= r
    )
    rems = sorted(m["rem"] for eid, m in agent.ents.items()
                  if eid not in agent.depleted and m["rem"] > 0)
    return [cells, 1.0 / steps, agent.rho_hat(), float(len(rems)),
            rems[len(rems) // 2] if rems else 0.0, energy / cfg.max_energy]


def rollout(agent, env, obs, first):
    steps = 0
    a = first
    while steps < HORIZON:
        if not obs.alive:
            break
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if steps >= HORIZON or not obs.alive:
            break
        a = agent.act(obs)
    return steps


def life(args):
    family, blk, seed = args
    cfg = transfer_world(family, seed)
    agent, env = build(cfg), ViabilityEnv(cfg)
    obs = env.reset()
    picks = []
    steps = 0
    while steps < HORIZON and obs.alive and len(picks) < SAMPLE:
        before = agent.census.get("plan_frontier", 0)
        pos, energy = obs.position, obs.energy
        snap = (copy.deepcopy(agent), copy.deepcopy(env))
        agent._p538_move = None
        a = agent.act(obs)
        after = agent.census.get("plan_frontier", 0)
        ch = getattr(agent, "_p538_chain", (0.0, None, 0, 0.0))
        tgt = getattr(agent, "_p538_move", None)
        if (after > before and steps <= TMAX and ch[1] is not None
                and tgt is not None and a.kind.value == "move"):
            picks.append({"t": steps, "pos": pos, "energy": energy, "obs": obs,
                          "target": tuple(tgt), "chain_first": tuple(ch[1][:2]),
                          "feats": feats(agent, pos, tgt, cfg, energy), "snap": snap})
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1

    out = []
    for p in picks:
        ag0, ev0 = p["snap"]
        traces = {}
        for name, tgt in (("front", p["target"]), ("chain", p["chain_first"])):
            ag2, ev2 = copy.deepcopy(ag0), copy.deepcopy(ev0)
            first = ag2._move_toward(p["pos"], tgt[0], tgt[1])
            traces[name] = rollout(ag2, ev2, p["obs"], first)
        out.append({"family": family, "block": blk, "seed": seed, "t": p["t"],
                    "replay": True, "front": traces["front"], "chain": traces["chain"],
                    "dlife": traces["front"] - traces["chain"],
                    "censored": int(traces["front"] >= HORIZON and traces["chain"] >= HORIZON),
                    "feats": p["feats"]})
    return out


def ols_loo(rows, blocks):
    X = np.array([r["feats"] + [1.0] for r in rows])
    y = np.array([r["dlife"] for r in rows], dtype=float)
    b = np.array([r["block"] for r in rows])
    pred = np.zeros_like(y)
    for blk in blocks:
        tr, te = b != blk, b == blk
        if tr.sum() < 8 or te.sum() == 0:
            pred[te] = y[tr].mean() if tr.any() else 0.0
            continue
        w, *_ = np.linalg.lstsq(X[tr], y[tr], rcond=None)
        pred[te] = X[te] @ w
    ss = float(((y - pred) ** 2).sum())
    tot = float(((y - y.mean()) ** 2).sum())
    w, *_ = np.linalg.lstsq(X, y, rcond=None)
    ins = X @ w
    ss_in = float(((y - ins) ** 2).sum())
    return {"n": len(rows), "r2_out": round(1 - ss / tot, 4) if tot else None,
            "r2_in": round(1 - ss_in / tot, 4) if tot else None,
            "weights": [round(float(v), 6) for v in w]}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "difference_probe_20261116.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    tasks = [(fam, BANDS[fam] + 100 * b, BANDS[fam] + 100 * b + s)
             for fam in BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        chunks = pool.map(life, tasks, chunksize=2)
    rows = [r for c in chunks for r in c]
    good = [r for r in rows if r.get("replay")]
    summary = {"registry": "docs/538", "bands": BANDS, "blocks": BLOCKS, "seeds": SEEDS,
               "sample_per_life": SAMPLE, "seconds": round(time.time() - t0, 1),
               "decisions": len(rows), "replay_mismatch": len(rows) - len(good),
               "families": {}}
    for fam in BANDS:
        sub = [r for r in good if r["family"] == fam]
        blocks = sorted({r["block"] for r in sub})
        per_block = {}
        for blk in blocks:
            ds = [r["dlife"] for r in sub if r["block"] == blk]
            per_block[blk] = sum(ds) / len(ds)
        bm = list(per_block.values())
        n = len(bm)
        mean = sum(bm) / n if n else 0.0
        sd = (sum((x - mean) ** 2 for x in bm) / (n - 1)) ** 0.5 if n > 1 else 0.0
        se = sd / (n ** 0.5) if n else 0.0
        tc = 2.201 if n == 12 else 2.131
        mde = tc * sd / (n ** 0.5) if n else None
        d = [r["dlife"] for r in sub]
        summary["families"][fam] = {
            "n_decisions": len(sub), "n_blocks": n,
            "mean_dlife": round(mean, 3),
            "ci95": [round(mean - tc * se, 3), round(mean + tc * se, 3)],
            "mde_posthoc": round(mde, 3) if mde is not None else None,
            "median_abs": round(float(np.median([abs(x) for x in d])), 2) if d else None,
            "share_abs_ge5": round(sum(abs(x) >= 5 for x in d) / len(d), 4) if d else None,
            "positive": sum(x > 0 for x in d), "negative": sum(x < 0 for x in d),
            "tie": sum(x == 0 for x in d),
            "censored": sum(r["censored"] for r in sub),
            **ols_loo(sub, blocks),
        }
    json.dump({"summary": summary, "rows": rows},
              open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
