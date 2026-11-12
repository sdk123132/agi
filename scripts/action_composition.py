"""docs/924: what does "harvested more before the first halving" consist of?

docs/923 left the association half-surviving and family-specific, and every hand-written rule
so far (docs/911, 913, 916) failed.  The premise of this round is that those rules failed
because nobody knew which behaviour the association actually names.  So this only decomposes:

for the first hundred steps record forage steps, move steps, other steps, meals, the step of
the first meal, and how many distinct resources were eaten from.  Split by spawn tercile, then
by median early intake inside each stratum, and compare the six dimensions.

A carrier must show a difference whose interval excludes zero in BOTH the near and the far
stratum, and among those the largest standardised difference wins.  No carrier means the
association is not attributable to one behaviour.

output: results/action_composition_20261112.json
usage : python scripts/action_composition.py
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

from scripts.curiosity_exploration import CuriosityAgent  # noqa: E402
from scripts.l2real_neural_transfer import THETA  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import transfer_world  # noqa: E402

BAND = int(os.environ.get("AXIS_BAND", "2188000"))
SEEDS = int(os.environ.get("AXIS_SEEDS", "600"))
FAMILIES = ["sparse_short5", "sparse_short6", "sparse_8"]
PHASES, STEPS_PER_PHASE = 3, 100
TOTAL = PHASES * STEPS_PER_PHASE
GAMMA = 0.5
MIN_CELL, BOOT = 40, 10000
DIMS = ("forage_steps", "move_steps", "idle_steps", "meals", "first_meal", "resources")
CARRIER_WORD = {"forage_steps": "carrier_is_eating", "meals": "carrier_is_eating",
                "move_steps": "carrier_is_exploring", "resources": "carrier_is_exploring",
                "first_meal": "carrier_is_earlier_first_meal",
                "idle_steps": "carrier_is_waiting"}
ANCHOR_BAND, ANCHOR_EXPECT = 2150000, 36


def run_one(job) -> dict:
    family, seed, apply_decay = job
    cfg = transfer_world(family, seed)
    agent = CuriosityAgent(cfg, theta=dict(THETA), sense_prior=4.0,
                           mark_mode="lo", plan=True, plan_min_lo=True,
                           frontier_pick="cells")
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    spawnd = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1]) for r in cfg.resources)
    steps = 0
    i1 = 0.0
    forage = move = idle = meals = 0
    first_meal = None
    eaten_ids = set()
    while steps < TOTAL:
        if apply_decay and steps > 0 and steps % STEPS_PER_PHASE == 0:
            for k in env._remaining:
                env._remaining[k] *= GAMMA
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        if steps < STEPS_PER_PHASE:
            kind = a.kind.value
            if kind == "forage":
                forage += 1
            elif kind == "move":
                move += 1
            else:
                idle += 1
            g = float(r.info.get("energy_gained", 0.0) or 0.0)
            if g > 0:
                i1 += g
                meals += 1
                if first_meal is None:
                    first_meal = steps + 1
                cid = r.info.get("consumed_resource_id")
                if cid:
                    eaten_ids.add(cid)
        steps += 1
    alive = int(steps >= TOTAL and obs.alive)
    return {"family": family, "seed": seed, "alive": alive, "steps": int(steps),
            "death_step": None if alive else int(steps), "spawnd": round(spawnd, 4),
            "i1": round(i1, 3), "forage_steps": forage, "move_steps": move,
            "idle_steps": idle, "meals": meals,
            "first_meal": first_meal if first_meal is not None else 101,
            "resources": len(eaten_ids), "passed_100": bool(steps > STEPS_PER_PHASE)}


def standardised(a_hi: np.ndarray, a_lo: np.ndarray, rng):
    diff = float(a_hi.mean() - a_lo.mean())
    ih = rng.integers(0, len(a_hi), size=(BOOT // 4, len(a_hi)))
    il = rng.integers(0, len(a_lo), size=(BOOT // 4, len(a_lo)))
    b = a_hi[ih].mean(1) - a_lo[il].mean(1)
    sd = math.sqrt((a_hi.var(ddof=1) + a_lo.var(ddof=1)) / 2) if len(a_hi) > 1 else 0.0
    return {"diff": round(diff, 4),
            "ci95": [round(float(np.percentile(b, 2.5)), 4),
                     round(float(np.percentile(b, 97.5)), 4)],
            "d": round(diff / sd, 4) if sd > 1e-9 else None,
            "excludes_zero": bool(np.percentile(b, 2.5) > 0 or np.percentile(b, 97.5) < 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results",
                            "action_composition_20261112%s.json" % os.environ.get("AXIS_TAG", ""))
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(f, BAND + s, True) for f in FAMILIES for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(run_one, jobs, chunksize=4)
        anchor = [p.get() for p in
                  [pool.apply_async(run_one, (("sparse_short5", ANCHOR_BAND + s, False),))
                   for s in range(200)]]

    anchor_deaths = sum(1 for r in anchor if not r["alive"])
    rng = np.random.default_rng(20261121)
    fams, words = {}, []
    for fam in FAMILIES:
        fr = [r for r in rows if r["family"] == fam]
        pop = [r for r in fr if r["passed_100"]]
        sp = np.array([r["spawnd"] for r in pop], float)
        i1 = np.array([r["i1"] for r in pop], float)
        edges = np.percentile(sp, [100 / 3, 200 / 3]) if len(pop) > 5 else None
        entry = {"population": len(pop), "excluded": len(fr) - len(pop), "strata": {}}
        qualified = {}
        for idx, name in ((0, "near"), (2, "far")):
            if edges is None:
                entry["strata"][name] = {"n": 0, "word": "too_few"}
                continue
            mask = sp <= edges[0] if name == "near" else sp > edges[1]
            n = int(mask.sum())
            if n < MIN_CELL * 2:
                entry["strata"][name] = {"n": n, "word": "too_few"}
                continue
            cut = np.median(i1[mask])
            hi_m, lo_m = mask & (i1 > cut), mask & (i1 <= cut)
            if hi_m.sum() < MIN_CELL or lo_m.sum() < MIN_CELL:
                entry["strata"][name] = {"n": n, "word": "too_few"}
                continue
            dims = {}
            for d in DIMS:
                vec = np.array([r[d] for r in pop], float)
                dims[d] = standardised(vec[hi_m], vec[lo_m], rng)
            entry["strata"][name] = {"n": n, "n_high": int(hi_m.sum()),
                                     "n_low": int(lo_m.sum()),
                                     "spawnd_median": round(float(np.median(sp[mask])), 3),
                                     "dims": dims, "word": "ok"}
            qualified[name] = dims
        # carrier: excludes zero in BOTH judged strata, largest |d|
        both = []
        if len(qualified) == 2:
            for d in DIMS:
                if qualified["near"][d]["excludes_zero"] and qualified["far"][d]["excludes_zero"]:
                    both.append((abs(qualified["near"][d]["d"] or 0), d))
        both.sort(reverse=True)
        carrier = both[0][1] if both else None
        entry["carrier"] = carrier
        entry["carrier_word"] = CARRIER_WORD.get(carrier, "no_single_carrier") if carrier \
            else "no_single_carrier"
        entry["candidates"] = [d for _, d in both]
        words.append(entry["carrier_word"])
        fams[fam] = entry

    g1 = bool(anchor_deaths == ANCHOR_EXPECT
              and sum(1 for r in rows if not r["alive"]) >= 40)
    judged = [w for w in words if w]
    if len(set(judged)) == 1:
        overall = judged[0] if len(judged) >= 2 else "partial_single_family"
    else:
        overall = "family_split_" + "_".join(sorted(set(judged)))
    verdict = "device_invalid" if not g1 else overall

    out = {"registry": "docs/924", "band": BAND, "seeds": SEEDS, "families": FAMILIES,
           "gamma": GAMMA, "dims": list(DIMS), "min_cell": MIN_CELL,
           "device": {"anchor_deaths": anchor_deaths, "anchor_expected": ANCHOR_EXPECT,
                      "anchor_pass": anchor_deaths == ANCHOR_EXPECT,
                      "deaths_total": sum(1 for r in rows if not r["alive"]), "G1_pass": g1},
           "families": fams, "verdict": verdict, "seconds": round(time.time() - t0, 1),
           "seed_rows": rows}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam in FAMILIES:
        e = fams[fam]
        parts = []
        for name in ("near", "far"):
            s = e["strata"][name]
            if s.get("word") != "ok":
                parts.append("%s:%s" % (name, s.get("word")))
                continue
            top = sorted(((abs(v["d"] or 0), k, v["diff"]) for k, v in s["dims"].items()),
                         reverse=True)[:2]
            parts.append("%s[" % name + ", ".join("%s d=%s Δ=%s" % (k, d, dd)
                                                 for d, k, dd in top) + "]")
        print("%-14s pop %3d | %s | carrier %s -> %s"
              % (fam, e["population"], " ".join(parts), e["carrier"], e["carrier_word"]))
    print("anchor %d/%d | verdict %s | %.1fs"
          % (anchor_deaths, ANCHOR_EXPECT, verdict, out["seconds"]))
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
