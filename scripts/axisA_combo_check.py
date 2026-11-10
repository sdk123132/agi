"""docs/670: does the half-cost prior still pay under the rule each family already adopted?

Five families, three arms each: the adopted pick at truth price, the same pick at half
price, and the value policy at half price as a reference for earlier baselines.  Passing
families keep cost_prior_scale in a new config version; failing ones lose it.

output: results/axisA_combo_check_20261119.json  (refuses to overwrite)
"""
from __future__ import annotations

import copy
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

BAND, BLOCKS, SEEDS = 1518000, 24, 8
PICKS = {"sparse_mid6": ("cells", 0.0), "sparse_short6": ("cells", 0.0),
         "sparse_8": ("cells", 0.0), "sparse_short": ("cells", 0.0),
         "sparse_mid": ("nearest", 0.10)}
T23 = 2.069


def play(family, seed, pick, margin, bias):
    cfg_true = transfer_world(family, seed)
    cfg_agent = cfg_true if bias == 1.0 else dataclasses.replace(
        cfg_true, passive_energy_cost=cfg_true.passive_energy_cost * bias,
        move_energy_cost=cfg_true.move_energy_cost * bias)
    kw = dict(theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
              plan=True, plan_min_lo=True)
    if pick != "value":
        kw.update(frontier_pick=pick, pick_margin=margin)
    agent = CuriosityAgent(cfg_agent, **kw)
    agent.reset()
    env = ViabilityEnv(cfg_true)
    obs = env.reset()
    steps = meals = 0
    while steps < HORIZON and obs.alive:
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
        if float(r.info.get("energy_gained", 0.0) or 0.0) > 0:
            meals += 1
    return int(steps >= HORIZON), meals


def cell(args):
    fam, b, s = args
    pick, margin = PICKS[fam]
    arms = {"b": (pick, margin, 1.0), "o": (pick, margin, 0.5), "v": ("value", 0.0, 0.5)}
    return {"family": fam, "block": b, "seed": s,
            "arms": {k: play(fam, BAND + 100 * b + s, p, m, c)
                     for k, (p, m, c) in arms.items()}}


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


def main() -> int:
    out_path = os.path.join(ROOT, "results", "axisA_combo_check_20261119.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    fams = list(PICKS)
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in fams
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/670", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "picks": PICKS, "families": {}, "lives": len(rows) * 3, "seconds": None}
    passed = []
    for fam in fams:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(arm):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][arm][0]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        st = stat([x - y for x, y in zip(bm("o"), bm("b"))])
        ref = stat([x - y for x, y in zip(bm("v"), bm("b"))])
        ok = bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])
        if ok:
            passed.append(fam)
        out["families"][fam] = {"survival": {a: round(sum(bm(a)) / len(blocks), 4)
                                             for a in ("b", "o", "v")},
                                "o_minus_b": st, "v_minus_b": ref, "pass": ok}
    out["passed"] = passed
    n = len(passed)
    out["decision"] = ("v12_stands" if n >= 4 else "partial_revert" if n >= 2 else "revert_all")
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a][0] for a in r["arms"]}} for r in rows]

    written = None
    if n < 4:
        v12 = json.load(open(os.path.join(ROOT, "configs", "policy_axisA_v12.json"),
                             encoding="utf-8"))
        v13 = copy.deepcopy(v12)
        keep = set(passed) if n >= 2 else set()
        for fam in PICKS:
            entry = v13["per_family"].get(fam, {})
            if fam not in keep:
                for k in ("cost_prior_scale", "cost_prior_ledger", "cost_prior_evidence",
                          "cost_prior_status"):
                    entry.pop(k, None)
        v13["policy_id"] = "axisA_v13"
        v13["supersedes"] = "axisA_v12"
        v13["created"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        v13["updated"] = ("docs/671: combination check under the adopted rules passed in %d/5 "
                          "families; cost_prior kept only where it passed (%s)"
                          % (n, ", ".join(sorted(keep)) or "none"))
        v13["registry"] = "docs/671"
        v13["provenance"] = {"script": "scripts/axisA_combo_check.py", "band": BAND,
                             "blocks": BLOCKS, "seeds": SEEDS,
                             "result_json": os.path.basename(out_path),
                             "families_kept": sorted(keep),
                             "families_reverted": sorted(set(PICKS) - keep)}
        p = os.path.join(ROOT, "configs", "policy_axisA_v13.json")
        if os.path.exists(p):
            p = p.replace(".json", "_b.json")
        json.dump(v13, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        written = os.path.basename(p)
    out["written"] = written
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-14s pick %-11s b %.3f o %.3f v %.3f | o-b %+.3f [%+.3f,%+.3f] mde %.3f pos %d/%d -> %s"
              % (fam, PICKS[fam][0], e["survival"]["b"], e["survival"]["o"], e["survival"]["v"],
                 e["o_minus_b"]["mean"], e["o_minus_b"]["ci95"][0], e["o_minus_b"]["ci95"][1],
                 e["o_minus_b"]["mde"], e["o_minus_b"]["positive"], BLOCKS,
                 "PASS" if e["pass"] else "no"))
    print("decision", out["decision"], "| passed", passed, "| written", written,
          "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
