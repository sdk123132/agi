"""docs/686: resolve the two near-misses at forty-eight blocks, then write v14.

sparse_8 is already confirmed on two bands (docs/683) and enters v14 on that evidence.
sparse_mid and sparse_short enter only if they clear the gate here.  Every family that
does not clear keeps its v13 entry untouched.

output: results/axisA_resolve48_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

import copy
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

BAND, BLOCKS, SEEDS = 1533400, 48, 8
BASE = {"sparse_mid": ("nearest", 0.10), "sparse_short": ("cells", 0.0)}
CAND = {"pick": "nearest", "margin": 0.20, "horizon": 1.5}
T47 = 2.012          # two-sided 95% t at df=47
CONFIRMED = {"sparse_8": "docs/683: 24 blocks band 1528600, +0.1042 [0.0100,0.1984], MDE 0.094; "
                         "12 blocks band 1526200, +0.1042 [0.0040,0.2050], MDE 0.101"}


def play(family, seed, pick, margin, horizon):
    cfg = transfer_world(family, seed)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True, frontier_pick=pick,
              frontier_horizon_mult=horizon)
    if pick in ("nearest", "farthest"):
        kw["pick_margin"] = margin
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
    return int(steps >= HORIZON)


def cell(args):
    fam, b, s = args
    bp, bm = BASE[fam]
    return {"family": fam, "block": b, "seed": s,
            "arms": {"base": play(fam, BAND + 100 * b + s, bp, bm, 1.0),
                     "cand": play(fam, BAND + 100 * b + s, CAND["pick"], CAND["margin"],
                                  CAND["horizon"])}}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T47 * se, 4), round(m + T47 * se, 4)],
            "mde": round(T47 * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_resolve48_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    fams = list(BASE)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in fams
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/686", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "candidate": CAND, "families": {}, "lives": len(rows) * 2, "seconds": None}
    passed = []
    for fam in fams:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(arm):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][arm]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        st = stat([x - y for x, y in zip(bm("cand"), bm("base"))])
        ok = bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])
        if ok:
            passed.append(fam)
        out["families"][fam] = {"survival": {a: round(sum(bm(a)) / len(blocks), 4)
                                             for a in ("base", "cand")},
                                "delta": st, "pass": ok}
    out["passed"] = passed
    out["adopt"] = sorted(set(passed) | set(CONFIRMED))
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a] for a in r["arms"]}} for r in rows]

    v13 = json.load(open(os.path.join(ROOT, "configs", "policy_axisA_v13.json"),
                        encoding="utf-8"))
    v14 = copy.deepcopy(v13)
    for fam in out["adopt"]:
        e = v14["per_family"].setdefault(fam, {})
        e["frontier_pick"] = CAND["pick"]
        e["pick_margin"] = CAND["margin"]
        e["frontier_horizon_mult"] = CAND["horizon"]
        if fam in CONFIRMED:
            e["combo_evidence"] = CONFIRMED[fam]
        else:
            d = out["families"][fam]["delta"]
            e["combo_evidence"] = ("docs/687: 48 blocks on band %d, %+.4f [%+.4f,%+.4f], "
                                   "%d/%d blocks positive, MDE %.4f"
                                   % (BAND, d["mean"], d["ci95"][0], d["ci95"][1],
                                      d["positive"], BLOCKS, d["mde"]))
        e["combo_status"] = "provisional (mechanism not identified)"
    v14["policy_id"] = "axisA_v14"
    v14["supersedes"] = "axisA_v13"
    v14["created"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    v14["updated"] = ("docs/687: nearest:0.2 + frontier_horizon_mult=1.5 adopted for %s; "
                      "all other families carried over from v13 unchanged" % ", ".join(out["adopt"]))
    v14["registry"] = "docs/687"
    v14["provenance"] = {"script": "scripts/axisA_resolve48.py", "band": BAND,
                         "blocks": BLOCKS, "seeds": SEEDS,
                         "result_json": os.path.basename(out_path),
                         "families": out["adopt"],
                         "revert": "delete pick_margin/frontier_horizon_mult overrides"}
    p = os.path.join(ROOT, "configs", "policy_axisA_v14.json")
    if os.path.exists(p):
        p = p.replace(".json", "_b.json")
    json.dump(v14, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    out["written"] = os.path.basename(p)
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-14s base %.3f cand %.3f | d %+.3f [%+.3f,%+.3f] mde %.3f pos %d/%d -> %s"
              % (fam, e["survival"]["base"], e["survival"]["cand"], e["delta"]["mean"],
                 e["delta"]["ci95"][0], e["delta"]["ci95"][1], e["delta"]["mde"],
                 e["delta"]["positive"], BLOCKS, "PASS" if e["pass"] else "no"))
    print("adopted:", out["adopt"], "| written", out["written"], "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
