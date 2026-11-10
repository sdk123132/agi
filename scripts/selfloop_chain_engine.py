"""docs/712: causal-chain engine v1 - early-anchored mediators, a spawn covariate, and a
specificity test across one world where the effect exists and one where it does not.

The engine is reusable: it takes a list of (family, band) pairs, two arms, a mediator set and
an anchor step, then for every chain reports the parent-to-child link, the child-to-outcome
link with block means and spawn distance removed, and whether the mediator is specific to the
world that carries the effect.

output: results/selfloop_chain_engine_20261119.json
        configs/selfloop_proposals/chain_v1_20261119.json   (only if a chain is supported)
"""
from __future__ import annotations

import json
import math
import os
import random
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

ANCHOR = 60
BLOCKS, SEEDS = 48, 8
T23 = 2.011
PERM = 1000
WORLDS = [("W1", "sparse_8", 1665000, "effect_expected"),
          ("W2", "sparse_short6", 1675000, "effect_absent")]
ARMS = {"base": dict(frontier_pick="cells"),
        "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
MEDIATORS = ["cov", "dist", "meals"]


def run_one(family, seed, kw_extra):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    spawn_d = min(math.hypot(r.x - obs.position[0], r.y - obs.position[1])
                  for r in cfg.resources)
    pos, steps, meals, dist = obs.position, 0, 0, 0.0
    anchor = {"cov": None, "dist": None, "meals": None}
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        npos = r.observation.position
        dist += math.hypot(npos[0] - pos[0], npos[1] - pos[1])
        pos = npos
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
        if steps == ANCHOR:
            anchor = {"cov": float(len(agent.obs_cells)), "dist": dist, "meals": float(meals)}
    alive = int(steps >= HORIZON and obs.alive)
    out = {"alive": alive, "spawn_d": round(spawn_d, 3),
           "reached_anchor": int(anchor["cov"] is not None)}
    for k in MEDIATORS:
        out[k] = None if anchor[k] is None else round(anchor[k], 3)
    return out


def cell(args):
    world, fam, band, b, s = args
    return {"world": world, "family": fam, "block": b, "seed": s,
            "arms": {k: run_one(fam, band + 100 * b + s, v) for k, v in ARMS.items()}}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def sign_p(d):
    nz = [v for v in d if v != 0]
    if not nz:
        return 1.0
    k = sum(1 for v in nz if v > 0)
    n = len(nz)
    tail = sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n
    return round(min(1.0, 2 * tail), 4)


def ols2(xs, ss, ys):
    """y ~ x + s on centred data; returns slope for x with a 95% interval"""
    n = len(xs)
    sxx = sum(x * x for x in xs)
    sss = sum(s * s for s in ss)
    sxs = sum(x * s for x, s in zip(xs, ss))
    sxy = sum(x * y for x, y in zip(xs, ys))
    ssy = sum(s * y for s, y in zip(ss, ys))
    det = sxx * sss - sxs * sxs
    if abs(det) < 1e-12:
        return {"slope": None, "ci95": [None, None], "n": n}
    b1 = (sxy * sss - ssy * sxs) / det
    b2 = (ssy * sxx - sxy * sxs) / det
    rss = 0.0
    for x, s, y in zip(xs, ss, ys):
        rss += (y - b1 * x - b2 * s) ** 2
    dof = n - 3
    s2 = rss / dof if dof > 0 else float("nan")
    se1 = math.sqrt(max(s2 * sss / det, 0.0))
    t = 1.96 if n > 200 else 2.011
    return {"slope": round(b1, 6), "se": round(se1, 6),
            "ci95": [round(b1 - t * se1, 6), round(b1 + t * se1, 6)], "n": n}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "selfloop_chain_engine_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(w, f, band, b, s) for (w, f, band, _) in WORLDS
            for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=2)
    blocks = sorted({r["block"] for r in rows})

    out = {"registry": "docs/712", "anchor": ANCHOR, "horizon": HORIZON,
           "blocks": BLOCKS, "seeds": SEEDS, "lives": len(rows) * 2,
           "worlds": {}, "chains": {}, "seconds": None}

    for (w, fam, band, note) in WORLDS:
        rs = [r for r in rows if r["world"] == w]
        surv = {}
        for arm in ARMS:
            surv[arm] = round(sum(r["arms"][arm]["alive"] for r in rs) / len(rs), 4)
        excl = {arm: sum(1 for r in rs if not r["arms"][arm]["reached_anchor"])
                for arm in ARMS}
        out["worlds"][w] = {"family": fam, "band": band, "note": note,
                            "survival": surv, "excluded_before_anchor": excl}

    def bm(w, arm, key):
        per = {}
        for r in rows:
            if r["world"] != w:
                continue
            v = r["arms"][arm][key]
            if v is None:
                continue
            per.setdefault(r["block"], []).append(float(v))
        return {b: sum(v) / len(v) for b, v in per.items()}

    def A_link(w, med):
        a, b = bm(w, "cand", med), bm(w, "base", med)
        shared = sorted(set(a) & set(b))
        d = [a[k] - b[k] for k in shared]
        st = stat(d)
        rng = random.Random(hash((w, med)) & 0xFFFF)
        null = []
        for _ in range(PERM):
            acc = []
            for i in range(len(shared)):
                acc.append(d[i] if rng.random() < 0.5 else -d[i])
            null.append(abs(sum(acc) / len(acc)))
        null.sort()
        p95 = null[int(0.95 * len(null)) - 1]
        passed = bool((st["ci95"][0] > 0 or st["ci95"][1] < 0) and abs(st["mean"]) > p95)
        return {"delta": st, "sign_p": sign_p(d), "null_p95": round(p95, 4),
                "blocks": len(shared), "pass": passed}

    def B_link(w, med):
        rs = [r for r in rows if r["world"] == w]
        xs, ss, ys = [], [], []
        for arm in ARMS:
            byb = {}
            for r in rs:
                v = r["arms"][arm]
                if v[med] is None:
                    continue
                byb.setdefault(r["block"], []).append(
                    (float(v[med]), float(v["spawn_d"]), float(v["alive"])))
            for b, trio in byb.items():
                if all(t[2] == trio[0][2] for t in trio):
                    continue
                mx = sum(t[0] for t in trio) / len(trio)
                ms = sum(t[1] for t in trio) / len(trio)
                my = sum(t[2] for t in trio) / len(trio)
                xs += [t[0] - mx for t in trio]
                ss += [t[1] - ms for t in trio]
                ys += [t[2] - my for t in trio]
        r = ols2(xs, ss, ys) if len(xs) > 10 else {"slope": None, "ci95": [None, None],
                                                   "n": len(xs)}
        ok = bool(r["ci95"][0] is not None and (r["ci95"][0] > 0 or r["ci95"][1] < 0))
        return {"fit": r, "pass": ok}

    for med in MEDIATORS:
        a1, b1 = A_link("W1", med), B_link("W1", med)
        a2, b2 = A_link("W2", med), B_link("W2", med)
        if not a1["pass"]:
            verdict, break_at = "no_effect_in_W1", "parent_to_child"
        elif not b1["pass"]:
            verdict, break_at = "broken_at_child_to_outcome", "child_to_outcome"
        elif a2["pass"] and b2["pass"]:
            verdict, break_at = "non_discriminating", None
        else:
            verdict, break_at = "chain_supported", None
        out["chains"][med] = {"W1": {"A": a1, "B": b1}, "W2": {"A": a2, "B": b2},
                              "verdict": verdict, "break_at": break_at}

    supported = [m for m, v in out["chains"].items() if v["verdict"] == "chain_supported"]
    out["supported"] = supported
    out["agent_verdict"] = "proposal_written" if supported else "no_chain_supported"
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"world": r["world"], "block": r["block"], "seed": r["seed"],
                         **{f"{m}_{arm}": r["arms"][arm][m] for arm in ARMS
                            for m in ("alive", "spawn_d", "reached_anchor",
                                      "cov", "dist", "meals")}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    if supported:
        p = os.path.join(ROOT, "configs", "selfloop_proposals", "chain_v1_20261119.json")
        if not os.path.exists(p):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            json.dump({"proposal_id": "selfloop_chain_v1_20261119", "line": "rsi",
                       "registry": "docs/712",
                       "kind": "causal_chain_claim_specific_to_effect_world",
                       "chains": {m: out["chains"][m] for m in supported},
                       "status": "proposal_only_policy_untouched"},
                      open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for w, e in out["worlds"].items():
        print("%s %-14s survival %s excluded %s" % (w, e["family"], e["survival"],
                                                    e["excluded_before_anchor"]))
    for med, v in out["chains"].items():
        a1, b1 = v["W1"]["A"], v["W1"]["B"]
        a2, b2 = v["W2"]["A"], v["W2"]["B"]
        print("%-6s W1 A %+7.2f [%+7.2f,%+7.2f] %-4s | W1 B slope %s %-4s | "
              "W2 A %-4s W2 B %-4s -> %s"
              % (med, a1["delta"]["mean"], a1["delta"]["ci95"][0], a1["delta"]["ci95"][1],
                 "ok" if a1["pass"] else "no",
                 b1["fit"]["slope"], "ok" if b1["pass"] else "no",
                 "ok" if a2["pass"] else "no", "ok" if b2["pass"] else "no",
                 v["verdict"]))
    print("supported:", supported or "none", "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
