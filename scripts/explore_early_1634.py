"""docs/1634 -- early-window exploration trigger, two NEW bands S/T.

Arms: off / SE (1631 late trigger) / SEearly (E>=30 & empty view => explore now).
Frozen: SEearly alive >= 10/60 on BOTH bands AND >= SE.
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

OUT = ROOT / "results" / "explore_early_1634.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
BANDS = {"S": list(range(6950000, 6950060)),
         "T": list(range(6960000, 6960060))}
HORIZON = 100
MIN_ALIVE = 10


def run_one(data, seed, arm):
    learner = MechLearner.from_dict(data["learner"])
    kw = {"advance_sim": True}
    if arm == "SE":
        kw["survival_explore"] = True
    elif arm == "SEearly":
        kw["explore_early"] = True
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
        for arm in ("off", "SE", "SEearly"):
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
    e = stats["SEearly"]
    se = stats["SE"]
    if all(e[b]["alive"] >= MIN_ALIVE for b in BANDS) and \
            all(e[b]["alive"] >= se[b]["alive"] for b in BANDS):
        verdict = "S1_early_survival"
    else:
        verdict = "S1_early_starves"
    payload = {"docs": "1634", "prereg": "docs/1634",
               "authorization": "owner direct continue",
               "e_lo_frozen": 30.0, "min_alive_frozen": MIN_ALIVE,
               "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
               "stats": stats, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "E_lo=30 pre-declared design constant, NOT tuned on S/T; "
                         "make_world + frozen learner; no density, no world truth"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())