"""docs/391: stuck-escape arm (opt-in) — 9 blocks x 32 seeds x 4 scales x 2 arms.

modes
  drift   rerun docs/389's 384 lives with escape OFF and diff against
          results/rest_branch_mix_rows_20261110.json (device gate G3)
  run     N blocks x 32 seeds x 4 scales x arms C/T; optional action recording
          (device gate G2)

Arms differ ONLY in the docs/391 switch:
  C = CuriosityAgent(..., plan=True, plan_min_lo=True, sense_prior=4.0, mark_mode="lo")
  T = C + stuck_escape=True, escape_k=3

output: results/stuck_escape_rows_YYYYMMDD.json (refuses to overwrite)
"""
from __future__ import annotations

import dataclasses
import json
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.curiosity_exploration import CuriosityAgent
from scripts.l2real_neural_transfer import HORIZON, THETA
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

FAMILY = os.environ.get("ES_FAMILY", "sparse_short6")
MODE = os.environ.get("ES_MODE", "escape")   # escape (docs/391) | sweep (docs/394)
BLOCK_BASES = ([int(x) for x in os.environ["ES_BASES"].split(",")]
               if os.environ.get("ES_BASES") else
               [949_220, 949_300, 949_400, 949_500, 949_600,
                949_700, 949_800, 949_900, 950_000])
N = 32
SCALES = [0.6, 0.8, 1.0, 1.2]
TAG = {i + 1: b for i, b in enumerate(BLOCK_BASES)}


def _code(a) -> tuple:
    return (a.kind.value, round(a.dx, 3), round(a.dy, 3))


def life(args):
    n_blocks, tag, seed, scale, arm, rec = args
    cfg = transfer_world(FAMILY, seed)
    cfg = dataclasses.replace(cfg, initial_energy=cfg.initial_energy * scale)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True,
                           stuck_escape=(arm == "T" and MODE == "escape"), escape_k=3,
                           deep_sweep=(MODE == "sweep" and arm in ("T", "P", "M", "S")),
                           deep_sweep_mode={"P": "random", "M": "matched_random",
                                            "S": "observed"}.get(arm, "priced"),
                           deep_sweep_h=int(os.environ.get("ES_H", "12")))
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    acts = [] if rec else None
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        if rec:
            acts.append(_code(a))
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    c = agent.census
    row = {"block": tag, "seed": seed, "scale": scale, "arm": arm,
           "steps": steps, "alive": int(steps >= HORIZON),
           "rest": c.get("rest", 0), "rest_hold": c.get("rest_hold", 0),
           "rest_floor": c.get("rest_floor", 0), "escape": c.get("escape", 0),
           "deep_sweep": c.get("deep_sweep", 0)}
    if rec:
        row["acts"] = acts
    return row


def tasks(n_blocks: int, arms: tuple[str, ...], rec: bool) -> list:
    return [(n_blocks, "N%d" % i, TAG[i] + k, sc, arm, rec)
            for i in range(1, n_blocks + 1) for k in range(N)
            for sc in SCALES for arm in arms]


def run(tasks_, workers: int) -> list:
    with Pool(workers) as pool:
        return pool.map(life, tasks_, chunksize=8)


def drift(workers: int) -> int:
    ref_path = os.path.join(ROOT, "results", "rest_branch_mix_rows_20261110.json")
    ref = json.loads(open(ref_path, encoding="utf-8").read())["rows"]
    key = lambda r: (r["block"], r["seed"], r["scale"])
    want = {key(r): (r["steps"], r["rest"], r["rest_hold"], r["alive"]) for r in ref}
    got = run(tasks(3, ("C",), False), workers)
    bad = 0
    for r in got:
        mine = (r["steps"], r["rest"], r["rest_hold"], r["alive"])
        if want.get(key(r)) != mine:
            bad += 1
            if bad <= 5:
                print("MISMATCH", key(r), "want", want.get(key(r)), "got", mine)
    print("G3 drift: %d/%d lives identical, %d mismatches" % (len(got) - bad, len(got), bad))
    return 0 if bad == 0 else 2


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "run"
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    if mode == "drift":
        return drift(workers)

    n_blocks = int(os.environ.get("ESCAPE_BLOCKS", "3"))
    rec = os.environ.get("ESCAPE_REC", "1") == "1"
    out_name = os.environ.get("ESCAPE_OUT", "stuck_escape_rows_20261110.json")
    out_path = os.path.join(ROOT, "results", out_name)
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    ts = tasks(n_blocks, tuple(os.environ.get("ES_ARMS", "CT")), rec)
    print("lives", len(ts), "blocks", n_blocks, "record", rec, flush=True)
    rows = run(ts, workers)
    out = {"registry": "docs/391", "family": FAMILY, "blocks": n_blocks,
           "lives": len(rows), "seconds": round(time.time() - t0, 1), "rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"))
    print("lives", len(rows), "seconds", out["seconds"])
    esc = sum(r["escape"] + r["deep_sweep"] for r in rows if r["arm"] != "C")
    n_hit = sum(1 for r in rows if r["arm"] != "C" and (r["escape"] + r["deep_sweep"]) > 0)
    n_t = sum(1 for r in rows if r["arm"] != "C")
    print("G1 device: escape steps %d | lives with >=1 escape %d/%d = %.3f"
          % (esc, n_hit, n_t, n_hit / n_t if n_t else 0.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
