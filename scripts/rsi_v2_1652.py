"""docs/1652 -- RSI v2: two self-detectors -> two certified fixes, five arms.

bare: MechAgent() everything off.  v2: RSILoopV2Agent self-adopts both.
oracle_full: MechAgent(coverage+advance_sim) external upper bound.
cov_only: MechAgent(coverage only) -- NEW axis: is advance_sim load-bearing?
adv_only: MechAgent(advance_sim only) -- known floor (== 1648 off arm).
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

OUT = ROOT / "results" / "rsi_v2_1652.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
BANDS = {"J2": list(range(7800000, 7800060)),
         "K2": list(range(7850000, 7850060))}
HORIZON = 100
MIN_ALIVE = 10
ARMS = ("bare", "v2", "oracle_full", "cov_only", "adv_only")


def run_one(data, seed, arm):
    learner = MechLearner.from_dict(data["learner"])
    kw = dict(mode="mechanism", seed=seed, horizon=3)
    if arm == "bare":
        agent = MechAgent(learner, **kw)
    elif arm == "v2":
        agent = RSILoopV2Agent(learner, **kw, rsi_v2_enabled=True)
    elif arm == "oracle_full":
        agent = MechAgent(learner, **kw, coverage_explore=True, advance_sim=True)
    elif arm == "cov_only":
        agent = MechAgent(learner, **kw, coverage_explore=True, advance_sim=False)
    elif arm == "adv_only":
        agent = MechAgent(learner, **kw, advance_sim=True)
    else:
        raise ValueError(arm)
    env = ViabilityEnv(make_world(seed))
    ep = run_episode(env, agent, horizon=HORIZON)
    adopted = sorted(getattr(agent, "_adopted", []))
    return {"seed": seed, "surv": int(bool(ep.survived)),
            "meals": ep.resources_consumed,
            "adopted": adopted,
            "journal": getattr(agent, "rsi_journal", [])}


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
        for arm in ARMS:
            rr = [run_one(data, s, arm) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
            stats.setdefault(arm, {})[b] = {
                "alive": sum(r["surv"] for r in rr),
                "meals": sum(r["meals"] for r in rr)}
        print(f"band{b} " +
              " ".join(f"{arm}={stats[arm][b]['alive']}" for arm in ARMS) +
              f" [{time.time()-t0:.0f}s]", flush=True)
    # adoption bookkeeping across v2 rows
    v2_adopt = {}
    for b in BANDS:
        n_adv = sum(1 for r in rows[b]["v2"] if "advance_sim" in r["adopted"])
        n_cov = sum(1 for r in rows[b]["v2"] if "coverage_explore" in r["adopted"])
        n_order = sum(1 for r in rows[b]["v2"] if r["journal"] and
                      r["journal"][0]["fix"] == "advance_sim")
        v2_adopt[b] = {"advance_sim_n": n_adv, "coverage_n": n_cov,
                       "d1_first_n": n_order}
    r, o = stats["v2"], stats["oracle_full"]
    ok = all(r[b]["alive"] >= MIN_ALIVE for b in BANDS) and \
        all(r[b]["meals"] > 0 for b in BANDS) and \
        all(r[b]["alive"] >= 0.8 * o[b]["alive"] for b in BANDS)
    trigger = sum(v2_adopt[b]["advance_sim_n"] + v2_adopt[b]["coverage_n"]
                  for b in BANDS)
    if trigger == 0:
        verdict = "S1_no_self_trigger"
    elif ok:
        verdict = "S1_v2_closed"
    else:
        verdict = "S1_v2_fail"
    payload = {"docs": "1652", "prereg": "docs/1652",
               "authorization": "D-2026-11-17-05 overnight delegation",
               "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
               "stats": stats, "v2_adoption": v2_adopt,
               "self_trigger_total": trigger, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "RSI v2 = two self-detectors (introspective probe + "
                         "static fixed point) -> two certified fixes; DEFAULT "
                         "OFF unchanged; chain/MechAgent device only, not "
                         "extrapolated to p_body/stage13; not full RSI "
                         "(cross-world generalisation untested)"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
