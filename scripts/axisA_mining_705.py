"""docs/705: two-stage mining over thirty selector poses, with v17 as the champion.

Stage one ranks poses on a 24-block search band; the top two that clear a 0.02 margin over
the champion go to stage two, which re-runs them against the champion on a fresh 48-block
band.  Nothing is written to configs even if a candidate passes, because a second band is
required first.

output: results/axisA_mining_705_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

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

FAMILY = "sparse_8"
B1, N1 = 1625000, 24
B2, N2 = 1635000, 48
SEEDS = 8
T23 = 2.011
MIN_GAP = 0.02

PICKS = ["cells", "value", "rate", "rate_rt", "nearest", "farthest"]
MARGINS = [0.10, 0.20, 0.30]
HORIZONS = [1.0, 1.5, 2.0]
CHAMP = "nearest|m0.20|h1.5"


def poses():
    out = {}
    for h in HORIZONS:
        for p in ("cells", "value", "rate", "rate_rt"):
            out["%s|h%.1f" % (p, h)] = dict(frontier_pick=p,
                                           frontier_horizon_mult=h)
        for p in ("nearest", "farthest"):
            for m in MARGINS:
                out["%s|m%.2f|h%.1f" % (p, m, h)] = dict(
                    frontier_pick=p, pick_margin=m, frontier_horizon_mult=h)
    return out


def play(seed, kw_extra):
    cfg = transfer_world(FAMILY, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    kw.update(kw_extra)
    agent = CuriosityAgent(cfg, **kw)
    agent.reset()
    env = ViabilityEnv(cfg)
    obs = env.reset()
    steps = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return int(steps >= HORIZON and obs.alive)


def stage1_cell(args):
    b, s, arms = args
    return {"block": b, "seed": s,
            "arms": {k: play(B1 + 100 * b + s, v) for k, v in arms.items()}}


def stage2_cell(args):
    b, s, arms = args
    return {"block": b, "seed": s,
            "arms": {k: play(B2 + 100 * b + s, v) for k, v in arms.items()}}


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


def block_means(rows, keys, blocks):
    out = {}
    for k in keys:
        per = {}
        for r in rows:
            per.setdefault(r["block"], []).append(float(r["arms"][k]))
        out[k] = [sum(per[b]) / len(per[b]) for b in blocks]
    return out


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_mining_705_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    arms = poses()
    assert CHAMP in arms, "champion pose missing from the grid"
    workers = int(os.environ.get("AXIS_WORKERS", "6"))
    t0 = time.time()

    # ---- stage one -------------------------------------------------------
    with Pool(workers) as pool:
        rows1 = pool.map(stage1_cell,
                         [(b, s, arms) for b in range(N1) for s in range(SEEDS)],
                         chunksize=2)
    blocks1 = sorted({r["block"] for r in rows1})
    keys1 = sorted(arms)
    m1 = block_means(rows1, keys1, blocks1)
    surv1 = {k: round(sum(v) / len(v), 4) for k, v in m1.items()}
    ranked = sorted(surv1, key=lambda k: -surv1[k])
    t1 = round(time.time() - t0, 1)

    # ---- selection rule (as pre-registered) ------------------------------
    short = [k for k in ranked
             if k != CHAMP and surv1[k] - surv1[CHAMP] >= MIN_GAP][:2]
    promoted = short

    # ---- stage two -------------------------------------------------------
    sub = {k: arms[k] for k in promoted}
    sub[CHAMP] = arms[CHAMP]
    stage2 = {}
    if promoted:
        with Pool(workers) as pool:
            rows2 = pool.map(stage2_cell,
                             [(b, s, sub) for b in range(N2) for s in range(SEEDS)],
                             chunksize=2)
        blocks2 = sorted({r["block"] for r in rows2})
        m2 = block_means(rows2, sorted(sub), blocks2)
        surv2 = {k: round(sum(v) / len(v), 4) for k, v in m2.items()}
        for k in promoted:
            d = stat([x - y for x, y in zip(m2[k], m2[CHAMP])])
            ok = bool(d["ci95"][0] > 0 and d["mean"] >= d["mde"])
            stage2[k] = {"survival": surv2[k], "champion": surv2[CHAMP],
                         "delta_vs_champ": d, "pass": ok}
        rows2_out = [{"block": r["block"], "seed": r["seed"],
                      **{k + "_" + a: r["arms"][a] for a in sub}} for r in rows2]
        verdict = ("candidate_found" if any(v["pass"] for v in stage2.values())
                   else "v17_is_local_best")
    else:
        rows2_out = []
        verdict = "nothing_cleared_the_gap"

    out = {"registry": "docs/705", "family": FAMILY,
           "stage1": {"band": B1, "blocks": N1, "seeds": SEEDS,
                      "arms": len(arms), "lives": len(rows1) * len(arms),
                      "survival": surv1, "ranking": ranked, "seconds": t1},
           "promoted": promoted, "stage2": {"band": B2, "blocks": N2,
                                            "results": stage2},
           "verdict": verdict, "seconds": round(time.time() - t0, 1),
           "seed_rows_stage1": [{"block": r["block"], "seed": r["seed"],
                                 **{a: r["arms"][a] for a in arms}} for r in rows1],
           "seed_rows_stage2": rows2_out}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("stage1 band %d, %d blocks, %d poses, %d lives, %ss"
          % (B1, N1, len(arms), len(rows1) * len(arms), t1))
    for k in ranked[:8]:
        print("  %-22s %.4f %s" % (k, surv1[k], "<- champion" if k == CHAMP else ""))
    print("champion rank: %d of %d" % (ranked.index(CHAMP) + 1, len(ranked)))
    print("promoted:", promoted)
    for k, v in stage2.items():
        d = v["delta_vs_champ"]
        print("  %-22s %.4f vs champ %.4f | d %+.4f [%+.4f,%+.4f] mde %.4f -> %s"
              % (k, v["survival"], v["champion"], d["mean"], d["ci95"][0],
                 d["ci95"][1], d["mde"], "PASS" if v["pass"] else "no"))
    print("verdict", verdict, "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
