"""docs/1636 -- coverage-frontier exploration replaces random walk.

Arms: off / SEearly (1635 best) / COV (coverage_explore).
Frozen gates: COV alive >= 10/60 BOTH bands AND meals > 0 BOTH bands AND
alive >= SEearly.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode

OUT = ROOT / "results" / "coverage_frontier_1636_r2.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
BANDS = {"U": list(range(7000000, 7000060)),
         "V": list(range(7050000, 7050060))}
HORIZON = 100
MIN_ALIVE = 10


def run_one(data, seed, arm):
    learner = MechLearner.from_dict(data["learner"])
    kw = {"advance_sim": True}
    if arm == "SEearly":
        kw["explore_early"] = True
    elif arm == "COV":
        kw["coverage_explore"] = True
    agent = MechAgent(learner, mode="mechanism", seed=seed, horizon=3, **kw)
    env = ViabilityEnv(make_world(seed))
    ep = run_episode(env, agent, horizon=HORIZON)
    return {"seed": seed, "surv": int(bool(ep.survived)), "steps": ep.steps,
            "moves": ep.action_counts.get("move", 0),
            "meals": ep.resources_consumed}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    data = json.loads(LEARNER.read_text(encoding="utf-8"))
    t0 = time.time()
    stats = {}
    rows = {}
    for b, seeds in BANDS.items():
        rows[b] = {}
        for arm in ("off", "SEearly", "COV"):
            rr = [run_one(data, s, arm) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
            stats.setdefault(arm, {})[b] = {
                "alive": sum(r["surv"] for r in rr),
                "moves": sum(r["moves"] for r in rr),
                "meals": sum(r["meals"] for r in rr)}
            print(f"band{b} {arm:8s} alive={stats[arm][b]['alive']:2d}/60 "
                  f"moves={stats[arm][b]['moves']:4d} "
                  f"meals={stats[arm][b]['meals']:3d} [{time.time()-t0:.0f}s]",
                  flush=True)
    c = stats["COV"]
    e = stats["SEearly"]
    ok = all(c[b]["alive"] >= MIN_ALIVE for b in BANDS) and \
        all(c[b]["meals"] > 0 for b in BANDS) and \
        all(c[b]["alive"] >= e[b]["alive"] for b in BANDS)
    verdict = "S1_cov_survival" if ok else "S1_cov_starves"
    payload = {"docs": "1636", "prereg": "docs/1636",
               "authorization": "owner direct find-method-replace",
               "min_alive_frozen": MIN_ALIVE,
               "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
               "stats": stats, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "coverage ledger uses OWN visited positions + arena "
                         "constants + sensor_radius only; frontier does NOT know "
                         "resource locations; grid step 1.0 pre-declared not tuned"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())