"""docs/1638 -- coverage_explore confirmation on TWO NEW bands W/X."""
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

OUT = ROOT / "results" / "coverage_confirm_1638.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
BANDS = {"W": list(range(7100000, 7100060)),
         "X": list(range(7150000, 7150060))}
HORIZON = 100
MIN_ALIVE = 10


def run_one(data, seed, cov):
    learner = MechLearner.from_dict(data["learner"])
    agent = MechAgent(learner, mode="mechanism", seed=seed, horizon=3,
                      advance_sim=True, coverage_explore=cov)
    env = ViabilityEnv(make_world(seed))
    ep = run_episode(env, agent, horizon=HORIZON)
    return {"seed": seed, "surv": int(bool(ep.survived)),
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
        for arm, cov in (("off", False), ("COV", True)):
            rr = [run_one(data, s, cov) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
            stats.setdefault(arm, {})[b] = {
                "alive": sum(r["surv"] for r in rr),
                "meals": sum(r["meals"] for r in rr)}
            print(f"band{b} {arm:4s} alive={stats[arm][b]['alive']:2d}/60 "
                  f"meals={stats[arm][b]['meals']:4d} [{time.time()-t0:.0f}s]",
                  flush=True)
    c = stats["COV"]
    o = stats["off"]
    ok = all(c[b]["alive"] >= MIN_ALIVE for b in BANDS) and \
        all(c[b]["meals"] > 0 for b in BANDS) and \
        all(c[b]["alive"] >= o[b]["alive"] for b in BANDS)
    verdict = "S1_adopted_optional" if ok else "S1_confirm_fail"
    payload = {"docs": "1638", "prereg": "docs/1638",
               "authorization": "D-2026-11-17-04 item 1",
               "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
               "stats": stats, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "confirmation bands W/X distinct from discovery U/V; "
                         "default-off optional component; no default switch; "
                         "MechAgent + make_world + frozen learner only"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())