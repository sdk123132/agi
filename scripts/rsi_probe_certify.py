"""docs/866: certify the S4 probe against a LOCAL null control.

docs/863 failed calibration because the null it used was imported from another family and was
in fact a +0.22 main effect.  This run builds the null from the code: pick_margin is read only
when frontier_pick != "value" (curiosity_exploration.py:1583), so an arm that sets pick_margin
without setting frontier_pick must produce bit-identical lives.  That is asserted, not assumed.

Readings (all pre-registered in docs/866):
  N1  hard null   inert vs value, 200 seeds: every life identical, delta identically zero
  N2  soft null   split-half coverage of the cells arm (descriptive, no gate)
  P1  positive    cells - value on sparse_short6: >= 0.05, CI excludes zero
  P2  blocks      at least 18 of 25 block differences positive
  P3  cross-family cells - value on sparse_8: >= 0.05, CI excludes zero

output: results/rsi_probe_certification_20261121.json
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "src"))

from scripts.causal_scm_ablate_run import run_life_in  # noqa: E402
from scripts.rsi_probe_calibrate import band_ranges  # noqa: E402

PROBE_BAND = 2155000
SEEDS = 200
FAMILIES = ["sparse_short6", "sparse_8"]
ARMS = {"value": {}, "cells": {"frontier_pick": "cells"}, "inert": {"pick_margin": 0.20}}
MDE = 0.05
BLOCK = 8
BOOT = 10000
STATE = os.path.join(ROOT, "auto-state-agi.md")
PREREG = os.path.join(ROOT, "docs", "866_预注册_RSI_S4本地空对照认证探针.md")


def run_one(family: str, seed: int, arm: str) -> dict:
    r = run_life_in(family, seed, ARMS[arm])
    return {"family": family, "seed": seed, "arm": arm, "alive": int(r["alive"]),
            "steps": r["steps"], "death_step": r["death_step"],
            "spawn": round(r["spawn"], 9)}


def cell(job) -> dict:
    family, seed = job
    return {"family": family, "seed": seed,
            "arms": {a: run_one(family, seed, a) for a in ARMS}}


def boot(diffs: np.ndarray, rng: np.random.Generator):
    n = len(diffs)
    idx = rng.integers(0, n, size=(BOOT, n))
    m = diffs[idx].mean(axis=1)
    return (round(float(diffs.mean()), 4),
            [round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)])


def main() -> int:
    if "--one" in sys.argv:
        i = sys.argv.index("--one")
        print(json.dumps(run_one(sys.argv[i + 1], int(sys.argv[i + 2]), sys.argv[i + 3])))
        return 0

    out_path = os.path.join(ROOT, "results",
                            "rsi_probe_certification_20261121%s.json"
                            % os.environ.get("RSI_TAG", ""))
    if os.path.exists(out_path):
        print("REFUSING to overwrite", out_path)
        return 2
    t0 = time.time()
    jobs = [(f, PROBE_BAND + s) for f in FAMILIES for s in range(SEEDS)]
    with Pool(int(os.environ.get("AXIS_WORKERS", "6"))) as pool:
        rows = pool.map(cell, jobs, chunksize=4)

    # ---- I1
    probe = (PROBE_BAND, PROBE_BAND + SEEDS - 1)
    used = band_ranges(open(STATE, encoding="utf-8").read())
    overlap = [(lo, hi) for lo, hi in used if not (hi < probe[0] or lo > probe[1])]

    # ---- I2: one life twice, second time in a fresh interpreter
    det = {"pairs": [], "identical": True}
    for seed in (PROBE_BAND, PROBE_BAND + 7):
        for arm in ("cells", "inert"):
            in_pool = next(r["arms"][arm] for r in rows
                           if r["seed"] == seed and r["family"] == FAMILIES[0])
            r = subprocess.run([sys.executable, os.path.abspath(__file__), "--one",
                                FAMILIES[0], str(seed), arm],
                               capture_output=True, text=True, encoding="utf-8", timeout=300)
            fresh = json.loads(r.stdout.strip().splitlines()[-1])
            same = all(fresh[k] == in_pool[k] for k in ("alive", "steps", "death_step", "spawn"))
            det["pairs"].append({"seed": seed, "arm": arm, "identical": bool(same)})
            det["identical"] = det["identical"] and same

    # ---- I3
    ct = int(subprocess.run(["git", "log", "-1", "--format=%ct", "--", PREREG],
                            capture_output=True, text=True, cwd=ROOT).stdout.strip() or 0)
    i3 = {"prereg_commit_epoch": ct or None, "now": int(time.time()), "ok": bool(ct)}

    def fam_rows(fam):
        return [r for r in rows if r["family"] == fam]

    rng = np.random.default_rng(20261121)
    head = fam_rows(FAMILIES[0])

    # ---- N1: is the local null actually null?
    keys = ("alive", "steps", "death_step", "spawn")
    diff_lives = [r["seed"] for r in head
                  if any(r["arms"]["inert"][k] != r["arms"]["value"][k] for k in keys)]
    n1 = {"lives": len(head), "differing": len(diff_lives),
          "first_differing_seeds": diff_lives[:5], "delta_max_abs": 0.0}
    n1["pass"] = len(diff_lives) == 0

    # ---- N2: descriptive only
    alive_cells = np.array([r["arms"]["cells"]["alive"] for r in head], dtype=float)
    cover, worst = 0, 0.0
    for _ in range(20):
        perm = rng.permutation(SEEDS)
        a, b = alive_cells[perm[:SEEDS // 2]], alive_cells[perm[SEEDS // 2:]]
        worst = max(worst, abs(float(a.mean() - b.mean())))
        ia = rng.integers(0, len(a), size=(2000, len(a)))
        ib = rng.integers(0, len(b), size=(2000, len(b)))
        lo, hi = np.percentile(a[ia].mean(1) - b[ib].mean(1), [2.5, 97.5])
        cover += int(lo <= 0.0 <= hi)
    n2 = {"splits": 20, "covered": cover, "max_abs_delta": round(worst, 4),
          "gate": "descriptive (docs/866 4)"}

    def positive(fam):
        fr = fam_rows(fam)
        d = np.array([r["arms"]["cells"]["alive"] - r["arms"]["value"]["alive"] for r in fr],
                     dtype=float)
        mean, ci = boot(d, rng)
        blocks = [float(d[i:i + BLOCK].mean()) for i in range(0, len(d), BLOCK)]
        return {"family": fam, "mean": mean, "ci95": ci, "blocks": len(blocks),
                "block_values": [round(x, 4) for x in blocks],
                "blocks_positive": int(sum(1 for x in blocks if x > 0)),
                "survival": {a: round(float(np.mean([r["arms"][a]["alive"] for r in fr])), 4)
                             for a in ("cells", "value")}}

    p1, p3 = positive(FAMILIES[0]), positive(FAMILIES[1])
    p1["pass"] = bool(p1["ci95"][0] > 0 and p1["mean"] >= MDE)
    p2 = {"blocks_positive": p1["blocks_positive"], "blocks": p1["blocks"],
          "pass": bool(p1["blocks_positive"] >= 18)}
    p3["pass"] = bool(p3["ci95"][0] > 0 and p3["mean"] >= MDE)

    checks = {"I1": not overlap, "I2": det["identical"], "I3": i3["ok"],
              "N1": n1["pass"], "P1": p1["pass"], "P2": p2["pass"], "P3": p3["pass"]}
    failed = [k for k, v in checks.items() if not v]
    verdict = "probe_certified" if not failed else "probe_not_certified"

    out = {"registry": "docs/866",
           "probe": {"band": PROBE_BAND, "seeds": SEEDS, "families": FAMILIES,
                     "mde": MDE, "control": "value"},
           "independence": {"I1": {"probe_range": list(probe), "overlap": overlap},
                            "I2": det, "I3": i3},
           "N1": n1, "N2": n2, "P1": p1, "P2": p2, "P3": p3,
           "checks": checks, "failed": failed, "verdict": verdict,
           "seconds": round(time.time() - t0, 1),
           "seed_rows": [{"family": r["family"], "seed": r["seed"],
                          **{f"alive_{a}": r["arms"][a]["alive"] for a in ARMS},
                          **{f"death_{a}": r["arms"][a]["death_step"] for a in ARMS}}
                         for r in rows]}
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("I1 overlap %s | I2 identical %s | I3 %s" % (overlap, det["identical"], i3["ok"]))
    print("N1 differing lives %d/%d -> %s" % (n1["differing"], n1["lives"], n1["pass"]))
    print("N2 coverage %d/20 max|d| %.3f (descriptive)" % (cover, worst))
    print("P1 %-13s %+.4f [%+.4f,%+.4f] surv %s blocks+ %d/%d -> %s"
          % (p1["family"], p1["mean"], p1["ci95"][0], p1["ci95"][1], p1["survival"],
             p1["blocks_positive"], p1["blocks"], p1["pass"]))
    print("P3 %-13s %+.4f [%+.4f,%+.4f] surv %s -> %s"
          % (p3["family"], p3["mean"], p3["ci95"][0], p3["ci95"][1], p3["survival"],
             p3["pass"]))
    print("verdict", verdict, "| failed", failed, "| %.1fs" % out["seconds"])
    print("json", os.path.relpath(out_path, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
