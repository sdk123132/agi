"""docs/1628 -- survival-probability exploration, three arms, two NEW bands.

Arms: off (degenerate baseline), SE (survival_explore on), P2ctl (near-oracle
control from 1618, NEVER a candidate).
Frozen minimum line: SE must reach >= 10/60 alive per band to count as
moves_to_survival; otherwise moves_but_starves.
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

OUT = ROOT / "results" / "survival_explore_1628_r2.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
BANDS = {"P": list(range(6800000, 6800060)),
         "Q": list(range(6850000, 6850060))}
HORIZON = 100
MIN_ALIVE = 10


def run_one(data, seed, arm):
    learner = MechLearner.from_dict(data["learner"])
    kw = {"advance_sim": True}
    if arm == "SE":
        kw["survival_explore"] = True
    elif arm == "P2ctl":
        kw["novelty_prior"] = "P2"
    agent = MechAgent(learner, mode="mechanism", seed=seed, horizon=3, **kw)
    if arm == "P2ctl":
        agent._resource_count_hint = 24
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
    from viability_agi.chain import mechanism as M
    M.NOVELTY_TERM_ENABLED = True
    t0 = time.time()
    rows = {}
    stats = {}
    for b, seeds in BANDS.items():
        rows[b] = {}
        for arm in ("off", "SE", "P2ctl"):
            rr = [run_one(data, s, arm) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
            stats.setdefault(arm, {})[b] = {
                "alive": sum(r["surv"] for r in rr),
                "moves": sum(r["moves"] for r in rr),
                "meals": sum(r["meals"] for r in rr),
                "lives_with_moves": sum(1 for r in rr if r["moves"] > 0)}
            print(f"band{b} {arm:6s} alive={stats[arm][b]['alive']:2d}/60 "
                  f"moves={stats[arm][b]['moves']:4d} "
                  f"meals={stats[arm][b]['meals']:3d} [{time.time()-t0:.0f}s]",
                  flush=True)

    se = stats["SE"]
    if all(se[b]["moves"] == 0 for b in BANDS):
        verdict = "S1_still_static"
    elif all(se[b]["alive"] >= MIN_ALIVE for b in BANDS):
        verdict = "S1_survival_two_bands"
    else:
        verdict = "S1_moves_but_starves"

    payload = {"docs": "1628", "prereg": "docs/1628",
               "authorization": "D-2026-11-17-03 item 3",
               "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
               "min_alive_per_band_frozen": MIN_ALIVE,
               "stats": stats, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "survival-probability WEAK dominance only (not energy "
                         "expectation); P2ctl is near-oracle CONTROL, never a "
                         "candidate; make_world + frozen learner band 2193000; "
                         "no density estimate, no world truth in SE branch"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())