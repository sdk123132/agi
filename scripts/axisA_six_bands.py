"""docs/692: two more bands, then settle sparse_8 by proportion over six.

Reads the four existing band deltas from their result files, runs two fresh bands, and
applies the pre-registered proportion rule: five of six positive confirms, four keeps
mixed, three or fewer removes the override.

output: results/axisA_six_bands_20261119.json  (refuses to overwrite)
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

FAMILY = "sparse_8"
NEW_BANDS = [1557000, 1562000]
BLOCKS, SEEDS = 24, 8
ARMS = {"base": dict(frontier_pick="cells"),
        "cand": dict(frontier_pick="nearest", pick_margin=0.20, frontier_horizon_mult=1.5)}
T23 = 2.069

PRIOR = [  # (band, blocks, delta, source json)
    (1526200, 12, "axisA_exhaustive_20261119.json", "stage2"),
    (1528600, 24, "axisA_confirm_mined_20261119.json", "delta"),
    (1538200, 24, "axisA_replicate_v14_20261119.json", "repl"),
    (1554600, 24, "axisA_combo_mediator_20261119.json", "effect"),
]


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
    return int(steps >= HORIZON)


def cell(args):
    band, b, s = args
    return {"band": band, "block": b, "seed": s,
            "arms": {k: play(band + 100 * b + s, v) for k, v in ARMS.items()}}


def stat(d):
    n = len(d)
    m = sum(d) / n
    sd = (sum((x - m) ** 2 for x in d) / (n - 1)) ** 0.5
    se = sd / n ** 0.5
    return {"n": n, "mean": round(m, 4), "sd": round(sd, 4),
            "ci95": [round(m - T23 * se, 4), round(m + T23 * se, 4)],
            "mde": round(T23 * se, 4),
            "positive": sum(1 for x in d if x > 0)}


def load_prior():
    out = []
    for band, blocks, fname, kind in PRIOR:
        p = os.path.join(ROOT, "results", fname)
        if not os.path.exists(p):
            continue
        d = json.load(open(p, encoding="utf-8"))
        if kind == "stage2":
            v = d["stage2"]["nearest:0.2|h1.5|r0|c0"]["delta"]
            out.append({"band": band, "blocks": blocks, "mean": v["mean"],
                        "ci95": v["ci95"], "source": fname})
        elif kind == "delta":
            v = d["delta"]
            out.append({"band": band, "blocks": blocks, "mean": v["mean"],
                        "ci95": v["ci95"], "source": fname})
        elif kind == "repl":
            v = d["replication"]["sparse_8"]["delta"]
            out.append({"band": band, "blocks": blocks, "mean": v["mean"],
                        "ci95": v["ci95"], "source": fname})
        elif kind == "effect":
            v = d["total_effect"]
            out.append({"band": band, "blocks": blocks, "mean": v, "ci95": None,
                        "source": fname,
                        "note": "total survival effect from docs/691; that file stores no "
                                "survival interval, so none is quoted here"})
    return out


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_six_bands_20261119.json")
    if os.path.exists(out_path):
        out_path = out_path.replace(".json", "_b.json")
        if os.path.exists(out_path):
            print("REFUSING to overwrite", out_path)
            return 2
    t0 = time.time()
    tasks = [(band, b, s) for band in NEW_BANDS for b in range(BLOCKS) for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, tasks, chunksize=4)
    new = []
    for band in NEW_BANDS:
        br = [r for r in rows if r["band"] == band]
        blocks = sorted({r["block"] for r in br})

        def bm(arm):
            per = {}
            for r in br:
                per.setdefault(r["block"], []).append(float(r["arms"][arm]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        d = [x - y for x, y in zip(bm("cand"), bm("base"))]
        st = stat(d)
        new.append({"band": band, "blocks": BLOCKS, "mean": st["mean"], "ci95": st["ci95"],
                    "mde": st["mde"], "positive": st["positive"],
                    "survival": {a: round(sum(bm(a)) / len(blocks), 4) for a in ARMS},
                    "source": "this round"})
    prior = load_prior()
    bands = prior + new
    pos = [b for b in bands if b["mean"] > 0]
    n_pos = len(pos)
    total = len(bands)
    out = {"registry": "docs/692", "family": FAMILY, "bands": bands,
           "positive": n_pos, "total": total, "lives": len(rows) * 2, "seconds": None}

    v16 = json.load(open(os.path.join(ROOT, "configs", "policy_axisA_v16.json"),
                        encoding="utf-8"))
    v17 = copy.deepcopy(v16)
    e = v17["per_family"]["sparse_8"]
    if n_pos >= 5:
        e["combo_status"] = "confirmed (%d/%d bands positive, docs/693)" % (n_pos, total)
        note = "confirmed"
    elif n_pos == 4:
        e["combo_status"] = ("mixed (%d/%d bands positive, docs/693); band-dependent"
                             % (n_pos, total))
        note = "mixed kept"
    else:
        e.pop("pick_margin", None)
        e.pop("frontier_horizon_mult", None)
        e["combo_status"] = "reverted (%d/%d bands positive, docs/693)" % (n_pos, total)
        note = "reverted"
    v17["policy_id"] = "axisA_v17"
    v17["supersedes"] = "axisA_v16"
    v17["created"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    v17["updated"] = ("docs/693: sparse_8 combination %s after the six-band proportion "
                      "(%d/%d positive)" % (note, n_pos, total))
    v17["registry"] = "docs/693"
    v17["provenance"] = {"script": "scripts/axisA_six_bands.py",
                         "bands": [b["band"] for b in bands],
                         "result_json": os.path.basename(out_path), "outcome": note}
    p = os.path.join(ROOT, "configs", "policy_axisA_v17.json")
    if os.path.exists(p):
        out["written"] = os.path.basename(p) + " (already written by the first run)"
    else:
        json.dump(v17, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        out["written"] = os.path.basename(p)
    out["outcome"] = note
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"band": r["band"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a] for a in r["arms"]}} for r in rows]
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for b in bands:
        ci = b.get("ci95")
        cs = "ci [%+.4f,%+.4f]" % (ci[0], ci[1]) if ci else "ci n/a (survival interval not stored)"
        print("band %d (%2d blocks) %+.4f  %s  %s"
              % (b["band"], b["blocks"], b["mean"], cs, b["source"]))
    print("positive %d/%d -> %s | written %s | %s s"
          % (n_pos, total, note, out["written"], out["seconds"]))
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
