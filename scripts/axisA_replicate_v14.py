"""docs/688: replicate the two v14 entries on a fresh band, and settle sparse_mid at 96 blocks.

v14 put the mined combination on sparse_8 and sparse_short.  This round asks whether those
entries survive a new band, and whether sparse_mid - the family sitting at 0.63 baseline -
crosses the line once the ruler is four times finer.

output: results/axisA_replicate_v14_20261119.json  (refuses to overwrite)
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

REPL_BAND, REPL_BLOCKS = 1538200, 24
MID_BAND, MID_BLOCKS = 1545000, 96
SEEDS = 8
BASE = {"sparse_8": ("cells", 0.0), "sparse_short": ("cells", 0.0),
        "sparse_mid": ("nearest", 0.10)}
CAND = {"pick": "nearest", "margin": 0.20, "horizon": 1.5}
T24, T96 = 2.069, 1.985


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
    fam, band, b, s = args
    bp, bm = BASE[fam]
    return {"family": fam, "band": band, "block": b, "seed": s,
            "arms": {"base": play(fam, band + 100 * b + s, bp, bm, 1.0),
                     "cand": play(fam, band + 100 * b + s, CAND["pick"], CAND["margin"],
                                  CAND["horizon"])}}


def stat(d, tcrit):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - tcrit * se, 4), round(m + tcrit * se, 4)],
            "mde": round(tcrit * se, 4),
            "positive": sum(1 for x in d if x > 0),
            "negative": sum(1 for x in d if x < 0)}


def summarise(rows, band, blocks, tcrit):
    out = {}
    for fam in {r["family"] for r in rows}:
        fr = [r for r in rows if r["family"] == fam]
        bl = sorted({r["block"] for r in fr})

        def bm(arm):
            per = {}
            for r in fr:
                per.setdefault(r["block"], []).append(float(r["arms"][arm]))
            return [sum(per[b]) / len(per[b]) for b in bl]

        st = stat([x - y for x, y in zip(bm("cand"), bm("base"))], tcrit)
        out[fam] = {"band": band, "blocks": blocks, "delta": st,
                    "survival": {a: round(sum(bm(a)) / len(bl), 4) for a in ("base", "cand")},
                    "pass": bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])}
    return out


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_replicate_v14_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    tasks = [(f, REPL_BAND, b, s) for f in ("sparse_8", "sparse_short")
             for b in range(REPL_BLOCKS) for s in range(SEEDS)]
    tasks += [("sparse_mid", MID_BAND, b, s) for b in range(MID_BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=4)

    repl = summarise([r for r in rows if r["band"] == REPL_BAND], REPL_BAND, REPL_BLOCKS, T24)
    mid = summarise([r for r in rows if r["band"] == MID_BAND], MID_BAND, MID_BLOCKS, T96)
    out = {"registry": "docs/688", "replication": repl, "sparse_mid_96": mid,
           "lives": len(rows) * 2, "seconds": None}

    v14 = json.load(open(os.path.join(ROOT, "configs", "policy_axisA_v14.json"),
                        encoding="utf-8"))
    v15 = copy.deepcopy(v14)
    notes = []
    for fam, e in repl.items():
        entry = v15["per_family"].setdefault(fam, {})
        d = e["delta"]
        if e["pass"]:
            entry["combo_status"] = ("confirmed (docs/689: replicated on band %d, %+.4f "
                                     "[%+.4f,%+.4f], MDE %.4f)"
                                     % (REPL_BAND, d["mean"], d["ci95"][0], d["ci95"][1],
                                        d["mde"]))
            notes.append("%s confirmed" % fam)
        else:
            entry.pop("pick_margin", None)
            entry.pop("frontier_horizon_mult", None)
            entry["combo_evidence"] = ("docs/689: replication on band %d failed "
                                       "(%+.4f [%+.4f,%+.4f]); overrides removed"
                                       % (REPL_BAND, d["mean"], d["ci95"][0], d["ci95"][1]))
            notes.append("%s reverted" % fam)
    for fam, e in mid.items():
        if e["pass"]:
            d = e["delta"]
            entry = v15["per_family"].setdefault(fam, {})
            entry["frontier_pick"] = CAND["pick"]
            entry["pick_margin"] = CAND["margin"]
            entry["frontier_horizon_mult"] = CAND["horizon"]
            entry["combo_evidence"] = ("docs/689: 96 blocks on band %d, %+.4f [%+.4f,%+.4f], "
                                       "MDE %.4f" % (MID_BAND, d["mean"], d["ci95"][0],
                                                     d["ci95"][1], d["mde"]))
            entry["combo_status"] = "provisional (mechanism not identified)"
            notes.append("%s added" % fam)
        else:
            notes.append("%s closed (96 blocks, still crossing 0)" % fam)
    v15["policy_id"] = "axisA_v15"
    v15["supersedes"] = "axisA_v14"
    v15["created"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    v15["updated"] = "docs/689: " + "; ".join(notes)
    v15["registry"] = "docs/689"
    v15["provenance"] = {"script": "scripts/axisA_replicate_v14.py",
                         "repl_band": REPL_BAND, "mid_band": MID_BAND,
                         "repl_blocks": REPL_BLOCKS, "mid_blocks": MID_BLOCKS,
                         "result_json": os.path.basename(out_path), "notes": notes}
    p = os.path.join(ROOT, "configs", "policy_axisA_v15.json")
    if os.path.exists(p):
        p = p.replace(".json", "_b.json")
    json.dump(v15, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    out["written"] = os.path.basename(p)
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "band": r["band"], "block": r["block"],
                         "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a] for a in r["arms"]}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in list(repl.items()) + list(mid.items()):
        d = e["delta"]
        print("%-14s %2d blocks base %.3f cand %.3f | d %+.3f [%+.3f,%+.3f] mde %.3f pos %d/%d -> %s"
              % (fam, e["blocks"], e["survival"]["base"], e["survival"]["cand"], d["mean"],
                 d["ci95"][0], d["ci95"][1], d["mde"], d["positive"], e["blocks"],
                 "PASS" if e["pass"] else "no"))
    print("notes:", "; ".join(notes))
    print("written", out["written"], "|", out["seconds"], "s |", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
