"""docs/1658 -- RSI v2 adoption-grade confirmation bands P2/Q2.
Same protocol as docs/1650 (v1 confirmation): bare / v2 / oracle_full.
Frozen: v2 alive >=10/60 both bands AND meals>0 AND v2 >= 0.8*oracle_full.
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
from viability_agi.chain.rsi_loop import RSILoopV2Agent
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode

OUT = ROOT / "results" / "rsi_v2_confirm_1658.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
BANDS = {"P2": list(range(8100000, 8100060)),
         "Q2": list(range(8150000, 8150060))}
HORIZON = 100
MIN_ALIVE = 10


def run_one(data, seed, arm):
    learner = MechLearner.from_dict(data["learner"])
    kw = dict(mode="mechanism", seed=seed, horizon=3)
    if arm == "bare":
        agent = MechAgent(learner, **kw)
    elif arm == "v2":
        agent = RSILoopV2Agent(learner, **kw, rsi_v2_enabled=True)
    elif arm == "oracle_full":
        agent = MechAgent(learner, **kw, coverage_explore=True, advance_sim=True)
    else:
        raise ValueError(arm)
    env = ViabilityEnv(make_world(seed))
    ep = run_episode(env, agent, horizon=HORIZON)
    return {"seed": seed, "surv": int(bool(ep.survived)),
            "meals": ep.resources_consumed,
            "adopted": sorted(getattr(agent, "_adopted", [])),
            "journal": getattr(agent, "rsi_journal", [])}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    data = json.loads(LEARNER.read_text(encoding="utf-8"))
    t0 = time.time()
    stats, rows = {}, {}
    for b, seeds in BANDS.items():
        rows[b] = {}
        for arm in ("bare", "v2", "oracle_full"):
            rr = [run_one(data, s, arm) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
            stats.setdefault(arm, {})[b] = {
                "alive": sum(r["surv"] for r in rr),
                "meals": sum(r["meals"] for r in rr)}
        print(f"band{b} " + " ".join(
            f"{arm}={stats[arm][b]['alive']}" for arm in
            ("bare", "v2", "oracle_full")) + f" [{time.time()-t0:.0f}s]",
            flush=True)
    d1_first = sum(1 for b in BANDS for r in rows[b]["v2"]
                   if r["journal"] and r["journal"][0]["fix"] == "advance_sim")
    d1_n = sum(1 for b in BANDS for r in rows[b]["v2"]
               if "advance_sim" in r["adopted"])
    d2_n = sum(1 for b in BANDS for r in rows[b]["v2"]
               if "coverage_explore" in r["adopted"])
    v, o = stats["v2"], stats["oracle_full"]
    ok = all(v[b]["alive"] >= MIN_ALIVE for b in BANDS) and \
        all(v[b]["meals"] > 0 for b in BANDS) and \
        all(v[b]["alive"] >= 0.8 * o[b]["alive"] for b in BANDS)
    trigger = d1_n + d2_n
    if trigger == 0:
        verdict = "S1_no_self_trigger"
    elif ok:
        verdict = "S1_adopted_optional"
    else:
        verdict = "S1_confirm_fail"
    payload = {"docs": "1658", "prereg": "docs/1658",
               "authorization": "D-2026-11-17-05 overnight delegation",
               "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
               "stats": stats, "adoption": {"D1_advance_sim": d1_n,
                                            "D2_coverage": d2_n,
                                            "d1_first": d1_first},
               "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "adoption confirmation of RSI v2 (1652/1653); "
                         "DEFAULT OFF unchanged; MechAgent/make_world only"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("adoption:", payload["adoption"])
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
