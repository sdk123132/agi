"""docs/1650 -- RSI adoption confirmation bands (two NEW independent bands).

Same structure as scripts/rsi_loop_1648.py (r3): off / RSI / oracle_cov arms.
Frozen criteria: RSI alive >=10/60 both bands AND meals>0 AND RSI >= 0.8*oracle.
DEFAULT OFF preserved: no src change; adoption = registration + AGENTS.md line.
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
from viability_agi.chain.rsi_loop import RSILoopAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode

OUT = ROOT / "results" / "rsi_confirm_1650.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
BANDS = {"H2": list(range(7700000, 7700060)),
         "I2": list(range(7750000, 7750060))}
HORIZON = 100
MIN_ALIVE = 10


def run_one(data, seed, arm):
    learner = MechLearner.from_dict(data["learner"])
    if arm == "RSI":
        agent = RSILoopAgent(learner, mode="mechanism", seed=seed, horizon=3,
                             advance_sim=True, rsi_enabled=True)
    elif arm == "oracle_cov":
        agent = MechAgent(learner, mode="mechanism", seed=seed, horizon=3,
                          advance_sim=True, coverage_explore=True)
    else:
        agent = MechAgent(learner, mode="mechanism", seed=seed, horizon=3,
                          advance_sim=True)
    env = ViabilityEnv(make_world(seed))
    ep = run_episode(env, agent, horizon=HORIZON)
    return {"seed": seed, "surv": int(bool(ep.survived)),
            "meals": ep.resources_consumed,
            "self_adopt": bool(getattr(agent, "_self_adopted", False)),
            "journal_n": len(getattr(agent, "rsi_journal", []))}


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
        for arm in ("off", "RSI", "oracle_cov"):
            rr = [run_one(data, s, arm) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
            stats.setdefault(arm, {})[b] = {
                "alive": sum(r["surv"] for r in rr),
                "meals": sum(r["meals"] for r in rr),
                "self_adopt_n": sum(r["self_adopt"] for r in rr)}
            print(f"band{b} {arm:10s} alive={stats[arm][b]['alive']:2d}/60 "
                  f"meals={stats[arm][b]['meals']:4d} "
                  f"selfadopt={stats[arm][b]['self_adopt_n']} "
                  f"[{time.time()-t0:.0f}s]", flush=True)
    r = stats["RSI"]
    o = stats["oracle_cov"]
    trigger = sum(r[b]["self_adopt_n"] for b in BANDS)
    ok = all(r[b]["alive"] >= MIN_ALIVE for b in BANDS) and \
        all(r[b]["meals"] > 0 for b in BANDS) and \
        all(r[b]["alive"] >= 0.8 * o[b]["alive"] for b in BANDS)
    if trigger == 0:
        verdict = "S1_no_self_trigger"
    elif ok:
        verdict = "S1_adopted_optional"
    else:
        verdict = "S1_confirm_fail"
    payload = {"docs": "1650", "prereg": "docs/1650",
               "authorization": "D-2026-11-17-05 overnight delegation",
               "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
               "stats": stats, "self_trigger_total": trigger,
               "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "adoption confirmation of the 1648/1649 minimal RSI "
                         "loop; DEFAULT OFF unchanged (no default switch); "
                         "chain/MechAgent device only, not extrapolated to "
                         "p_body/stage13; minimal loop, not full RSI"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
