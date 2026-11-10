"""docs/710: the causal-chain audit agent - it proposes a chain, then breaks it.

Three chains are fixed in the pre-registration.  For each one the agent tests the parent to
child link (paired block difference, sign test, label-randomisation control) and the child to
outcome link (within-arm block regressions, both arms required to agree in sign), then
records the first link that fails.  A proposal file is written only when every link passes.

output: results/selfloop_causal_chain_20261119.json
        configs/selfloop_proposals/causal_chain_20261119.json   (only if supported)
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

FAMILY, BAND, BLOCKS, SEEDS = "sparse_8", 1466500, 24, 8
ARMS = {"base": dict(frontier_pick="cells"),
        "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
CHAINS = [("C1", "coverage"), ("C2", "dist"), ("C3", "first_meal_step")]
T23 = 2.069
PERM = 1000


def play(seed, kw_extra):
    cfg = transfer_world(FAMILY, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    pos, steps, meals, dist = obs.position, 0, 0, 0.0
    first_meal, e_min = None, obs.energy
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        npos = r.observation.position
        dist += math.hypot(npos[0] - pos[0], npos[1] - pos[1])
        pos = npos
        obs = r.observation
        steps += 1
        e_min = min(e_min, obs.energy)
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
            if first_meal is None:
                first_meal = steps
    alive = int(steps >= HORIZON and obs.alive)
    return {"alive": alive, "coverage": len(agent.obs_cells), "dist": round(dist, 2),
            "meals": meals, "min_energy": round(e_min, 2),
            "first_meal_step": HORIZON if first_meal is None else first_meal}


def cell(args):
    b, s = args
    return {"block": b, "seed": s,
            "arms": {k: play(BAND + 100 * b + s, v) for k, v in ARMS.items()}}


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


def sign_p(k, n):
    """exact two-sided binomial test against 0.5, ties dropped before calling"""
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def ols(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    k = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - k * mx
    resid = [y - (a + k * x) for x, y in zip(xs, ys)]
    dof = n - 2
    if dof <= 0:
        return {"slope": k, "se": None, "ci95": [None, None]}
    s2 = sum(r * r for r in resid) / dof
    se = math.sqrt(s2 / sxx) if s2 > 0 else 0.0
    t = 2.011 if n >= 45 else T23
    return {"slope": round(k, 5), "se": round(se, 5),
            "ci95": [round(k - t * se, 5), round(k + t * se, 5)]}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "selfloop_causal_chain_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(b, s) for b in range(BLOCKS) for s in range(SEEDS)],
                        chunksize=2)
    blocks = sorted({r["block"] for r in rows})

    def bm(arm, key):
        per = {}
        for r in rows:
            per.setdefault(r["block"], []).append(float(r["arms"][arm][key]))
        return [sum(per[b]) / len(per[b]) for b in blocks]

    alive = {a: bm(a, "alive") for a in ARMS}
    out = {"registry": "docs/710", "family": FAMILY, "band": BAND, "blocks": BLOCKS,
           "seeds": SEEDS, "chains": {}, "seconds": None,
           "survival": {a: round(sum(v) / len(v), 4) for a, v in alive.items()}}

    for name, child in CHAINS:
        c_base, c_cand = bm("base", child), bm("cand", child)
        d = [x - y for x, y in zip(c_cand, c_base)]
        a_stat = stat(d)
        ties = sum(1 for v in d if v == 0)
        nz = [v for v in d if v != 0]
        p_sign = round(sign_p(sum(1 for v in nz if v > 0), len(nz)), 4)
        a_pass = bool(a_stat["ci95"][0] > 0 or a_stat["ci95"][1] < 0)

        # label randomisation: swap arm labels inside each block
        rng = random.Random(20261119)
        null = []
        for _ in range(PERM):
            acc = []
            for i in range(len(blocks)):
                if rng.random() < 0.5:
                    acc.append(c_cand[i] - c_base[i])
                else:
                    acc.append(c_base[i] - c_cand[i])
            null.append(abs(sum(acc) / len(acc)))
        null.sort()
        p95 = null[int(0.95 * len(null)) - 1]
        lr_pass = bool(abs(a_stat["mean"]) > p95)

        s_base = ols(c_base, alive["base"])
        s_cand = ols(c_cand, alive["cand"])
        same_sign = bool(s_base and s_cand and s_base["slope"] * s_cand["slope"] > 0)
        # pooled slope after removing arm means
        xs, ys = [], []
        for arr_c, arr_s in ((c_base, alive["base"]), (c_cand, alive["cand"])):
            mc = sum(arr_c) / len(arr_c)
            ms = sum(arr_s) / len(arr_s)
            xs.extend([x - mc for x in arr_c])
            ys.extend([y - ms for y in arr_s])
        pooled = ols(xs, ys)
        pooled_sig = bool(pooled and (pooled["ci95"][0] > 0 or pooled["ci95"][1] < 0))
        b_pass = bool(same_sign and pooled_sig)

        if not (a_pass and lr_pass):
            verdict = ("label_artifact" if a_pass else "no_effect_to_trace")
            break_at = None if a_pass else "parent_to_child"
        elif b_pass:
            verdict, break_at = "chain_supported", None
        else:
            verdict, break_at = "broken_at_child_to_outcome", "child_to_outcome"

        out["chains"][name] = {
            "child": child, "verdict": verdict, "break_at": break_at,
            "A_parent_to_child": {"delta": a_stat, "sign_p": p_sign, "ties": ties,
                                  "pass": a_pass},
            "LR_control": {"observed_abs_mean": round(abs(a_stat["mean"]), 4),
                           "null_p95": round(p95, 4), "permutations": PERM,
                           "pass": lr_pass},
            "B_child_to_outcome": {"slope_base": s_base, "slope_cand": s_cand,
                                   "same_sign": same_sign, "pooled": pooled,
                                   "pooled_significant": pooled_sig, "pass": b_pass},
        }

    supported = [k for k, v in out["chains"].items() if v["verdict"] == "chain_supported"]
    out["supported"] = supported
    out["agent_verdict"] = ("proposal_written" if supported else "no_chain_supported")
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"block": r["block"], "seed": r["seed"],
                         **{k + "_" + a: r["arms"][a][k] for a in ARMS
                            for k in ("alive", "coverage", "dist", "meals",
                                      "min_energy", "first_meal_step")}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    prop_path = os.path.join(ROOT, "configs", "selfloop_proposals",
                             "causal_chain_20261119.json")
    if supported and not os.path.exists(prop_path):
        os.makedirs(os.path.dirname(prop_path), exist_ok=True)
        proposal = {"proposal_id": "selfloop_causal_chain_20261119", "line": "rsi",
                    "registry": "docs/710", "kind": "causal_chain_claim",
                    "chains": {k: out["chains"][k] for k in supported},
                    "status": "proposal_only_policy_untouched",
                    "note": "a chain passing every pre-registered link is still not a "
                            "causal mediation effect; clamping the mediator is what the "
                            "axis-A line failed five times"}
        json.dump(proposal, open(prop_path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)

    for name, v in out["chains"].items():
        a = v["A_parent_to_child"]["delta"]
        print("%s %-15s %+.3f [%+.3f,%+.3f] sign_p %.4f lr %s | B same_sign %s pooled %s "
              "-> %s%s" % (name, v["child"], a["mean"], a["ci95"][0], a["ci95"][1],
                           v["A_parent_to_child"]["sign_p"],
                           "ok" if v["LR_control"]["pass"] else "fail",
                           v["B_child_to_outcome"]["same_sign"],
                           "sig" if v["B_child_to_outcome"]["pooled_significant"] else "ns",
                           v["verdict"],
                           "" if not v["break_at"] else " @" + v["break_at"]))
    print("survival", out["survival"], "| supported:", supported or "none",
          "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
