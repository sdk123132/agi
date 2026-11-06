"""docs/163 pre-registered certification of gate4 across three fresh band pairs."""
from __future__ import annotations

import json
import os
import statistics as st
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from scripts.curiosity_exploration import CuriosityAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

HORIZON = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}
FAMILIES = ["sparse_short6", "sparse_mid6", "sense_long", "sparse_short"]
BANDS = {"P1A": 918_100, "P1B": 918_600, "P2A": 919_100,
         "P2B": 919_600, "P3A": 920_100, "P3B": 920_600}
N = 400
ARMS = ["dflt", "cap", "gate4"]


def build(cfg, arm):
    if arm == "dflt":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0)
    if arm == "cap":
        return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                              mark_mode="lo", plan_min_lo=True, mark_cap_prior=True)
    return CuriosityAgent(cfg, plan=True, theta=dict(THETA), sense_prior=4.0,
                          mark_mode="lo", plan_min_lo=True, mark_density_gate=4.0)


def run_episode(task):
    arm, kind, seed = task
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    agent = build(cfg, arm)
    agent.reset()
    obs = env.reset()
    steps = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = agent.act(obs)
        r = env.step(a)
        agent.learn_step(a, r.info, r.observation)
        obs = r.observation
        steps += 1
    return {"steps": steps}


def main():
    workers = int(os.environ.get("RADIUS_WORKERS", "6"))
    out = {"horizon": HORIZON, "bands": BANDS, "n": N, "families": {}}
    tasks, index = [], []
    for band, base in BANDS.items():
        for kind in FAMILIES:
            for arm in ARMS:
                start = len(tasks)
                tasks += [(arm, kind, base + i) for i in range(N)]
                index.append((band, kind, arm, start))
    print("arms", len(ARMS), "bands", len(BANDS), "episodes", len(tasks), flush=True)
    with Pool(workers) as pool:
        res = pool.map(run_episode, tasks, chunksize=32)

    for band, kind, arm, start in index:
        rows = res[start:start + N]
        steps = [r["steps"] for r in rows]
        blk = out["families"].setdefault(kind, {}).setdefault(band, {}).setdefault(arm, {})
        blk.update({"alive": float(np.mean([s >= HORIZON for s in steps])),
                    "mean_steps": float(np.mean(steps)),
                    "steps": steps})

    def alive(kind, band, arm):
        return out["families"][kind][band][arm]["alive"]

    rows, c1_ok, c2_ok, c3_ok = [], 0, 0, 0
    for band in BANDS:
        c1 = {k: (alive(k, band, "gate4") - max(alive(k, band, "dflt"),
                                                alive(k, band, "cap"))) * 100
              for k in ("sparse_short6", "sparse_mid6")}
        vc = (alive("sense_long", band, "gate4") - alive("sense_long", band, "cap")) * 100
        vd = (alive("sense_long", band, "gate4") - alive("sense_long", band, "dflt")) * 100
        same = all(x == y for x, y in zip(out["families"]["sparse_short"][band]["gate4"]["steps"],
                                          out["families"]["sparse_short"][band]["cap"]["steps"]))
        ok1 = all(v >= -3.0 for v in c1.values())
        ok2 = bool(vc >= 3.0 and vd >= 0.0)
        c1_ok += 1 if ok1 else 0
        c2_ok += 1 if ok2 else 0
        c3_ok += 1 if same else 0
        rows.append({"band": band, "C1": c1, "C1_ok": bool(ok1),
                     "dense_vs_cap_pp": vc, "dense_vs_dflt_pp": vd, "C2_ok": ok2,
                     "C3_identical": bool(same),
                     "alive": {a: out["families"]["sense_long"][band][a]["alive"] for a in ARMS}})

    checks = {"rows": rows,
              "C1_bands_ok": c1_ok, "C2_bands_ok": c2_ok, "C3_bands_ok": c3_ok,
              "n_bands": len(BANDS),
              "dense_gain_range_pp": [min(r["dense_vs_cap_pp"] for r in rows),
                                      max(r["dense_vs_cap_pp"] for r in rows)]}
    full = c1_ok == len(BANDS) and c2_ok == len(BANDS) and c3_ok == len(BANDS)
    checks["verdict"] = {"full_certification": bool(full),
                         "partial_c1_c3": bool(c1_ok == len(BANDS) and c3_ok == len(BANDS))}
    out["checks"] = checks

    print("\n| 带 | C1 short6 | C1 mid6 | C1 | dense vs cap | dense vs dflt | C2 | C3 |")
    print("|---|---:|---:|:-:|---:|---:|:-:|:-:|")
    for r in rows:
        print("| %s | %+.2f | %+.2f | %s | %+.2f | %+.2f | %s | %s |"
              % (r["band"], r["C1"]["sparse_short6"], r["C1"]["sparse_mid6"],
                 "Y" if r["C1_ok"] else "n", r["dense_vs_cap_pp"], r["dense_vs_dflt_pp"],
                 "Y" if r["C2_ok"] else "n", "Y" if r["C3_identical"] else "n"), flush=True)
    print("\nVERDICT", json.dumps(checks["verdict"], ensure_ascii=False),
          "C1", c1_ok, "C2", c2_ok, "C3", c3_ok, "range", checks["dense_gain_range_pp"], flush=True)

    with open("results/l2real_gate_certify.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote results/l2real_gate_certify.json")


if __name__ == "__main__":
    main()
