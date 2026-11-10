"""docs/666: confirm the half-cost prior on a fresh band, then adopt it if it holds.

Two arms per family (truth-believing planner, half-cost planner), twenty-four blocks.
If at least two of three families clear the frozen gate, writes
configs/policy_axisA_v11.json with one new per-family key pair and leaves every other
key untouched.

output: results/axisA_confirm_opt_20261118.json  (refuses to overwrite)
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

BAND, BLOCKS, SEEDS = 1513200, 24, 8
FAMILIES = ["sparse_mid6", "sparse_8", "sparse_mid"]
ARMS = {"base": 1.0, "opt": 0.5}
T23 = 2.069


def play(family, seed, bias):
    cfg_true = transfer_world(family, seed)
    cfg_agent = cfg_true if bias == 1.0 else dataclasses.replace(
        cfg_true, passive_energy_cost=cfg_true.passive_energy_cost * bias,
        move_energy_cost=cfg_true.move_energy_cost * bias)
    agent = CuriosityAgent(cfg_agent, theta=dict(THETA), sense_prior=4.0, mark_mode="lo",
                           plan=True, plan_min_lo=True)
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
    return {"family": fam, "block": b, "seed": s,
            "arms": {k: play(fam, BAND + 100 * b + s, v) for k, v in ARMS.items()}}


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
    out_path = os.path.join(ROOT, "results", "axisA_confirm_opt_20261118.json")
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, [(f, b, s) for f in FAMILIES
                               for b in range(BLOCKS) for s in range(SEEDS)], chunksize=4)
    out = {"registry": "docs/666", "band": BAND, "blocks": BLOCKS, "seeds": SEEDS,
           "arms": ARMS, "families": {}, "lives": len(rows) * len(ARMS), "seconds": None}
    passed = 0
    for fam in FAMILIES:
        frows = [r for r in rows if r["family"] == fam]
        blocks = sorted({r["block"] for r in frows})

        def bm(arm, key=0):
            per = {}
            for r in frows:
                per.setdefault(r["block"], []).append(float(r["arms"][arm][key]))
            return [sum(per[b]) / len(per[b]) for b in blocks]

        st = stat([x - y for x, y in zip(bm("opt"), bm("base"))])
        ok = bool(st["ci95"][0] > 0 and st["mean"] >= st["mde"])
        passed += int(ok)
        out["families"][fam] = {"survival": {a: round(sum(bm(a)) / len(blocks), 4) for a in ARMS},
                                "meals": {a: round(sum(bm(a, 1)) / len(blocks), 1) for a in ARMS},
                                "delta": st, "pass": ok}
    out["passed"] = passed
    out["decision"] = "adopt" if passed >= 2 else "not_replicated"
    out["seconds"] = round(time.time() - t0, 1)
    out["seed_rows"] = [{"family": r["family"], "block": r["block"], "seed": r["seed"],
                         **{"alive_" + a: r["arms"][a][0] for a in ARMS},
                         **{"meals_" + a: r["arms"][a][1] for a in ARMS}} for r in rows]

    written = None
    if out["decision"] == "adopt":
        v10 = json.load(open(os.path.join(ROOT, "configs", "policy_axisA_v10.json"),
                             encoding="utf-8"))
        v11 = copy.deepcopy(v10)
        for fam in FAMILIES:
            e = out["families"][fam]
            if not e["pass"]:
                continue
            entry = v11["per_family"].setdefault(fam, {})
            entry["cost_prior_scale"] = 0.5
            entry["cost_prior_ledger"] = "true"       # planning uses 0.5x, ledger uses truth
            entry["cost_prior_evidence"] = (
                "docs/667: 24 blocks on band %d, %+.4f [%+.4f,%+.4f], %d/%d blocks positive, "
                "MDE %.4f; confirms docs/655/657/663" % (BAND, e["delta"]["mean"],
                                                         e["delta"]["ci95"][0],
                                                         e["delta"]["ci95"][1],
                                                         e["delta"]["positive"], BLOCKS,
                                                         e["delta"]["mde"]))
            entry["cost_prior_status"] = "provisional (mechanism not identified)"
        v11["policy_id"] = "axisA_v11"
        v11["supersedes"] = "axisA_v10"
        v11["created"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        v11["updated"] = ("docs/667: %s get cost_prior_scale=0.5 (planning price only, "
                          "ledger stays true); every other key carried over unchanged"
                          % ", ".join(f for f in FAMILIES if out["families"][f]["pass"]))
        v11["registry"] = "docs/667"
        v11["provenance"] = {"script": "scripts/axisA_confirm_opt.py", "band": BAND,
                             "blocks": BLOCKS, "seeds": SEEDS,
                             "result_json": os.path.basename(out_path),
                             "families": [f for f in FAMILIES if out["families"][f]["pass"]],
                             "revert": "delete cost_prior_scale from a family entry"}
        p = os.path.join(ROOT, "configs", "policy_axisA_v11.json")
        if os.path.exists(p):
            p = p.replace(".json", "_b.json")
        json.dump(v11, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        written = os.path.basename(p)
    out["written"] = written
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for fam, e in out["families"].items():
        print("%-13s base %.3f opt %.3f | Δ %+.3f [%+.3f,%+.3f] mde %.3f pos %d/%d -> %s"
              % (fam, e["survival"]["base"], e["survival"]["opt"], e["delta"]["mean"],
                 e["delta"]["ci95"][0], e["delta"]["ci95"][1], e["delta"]["mde"],
                 e["delta"]["positive"], BLOCKS, "PASS" if e["pass"] else "no"))
    print("decision", out["decision"], "| passed", passed, "| written", written,
          "|", out["seconds"], "s")
    print("json", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
