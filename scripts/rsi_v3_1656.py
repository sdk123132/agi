"""docs/1656 -- RSI v3 cross-world transfer: four families x two bands x three
arms. bare / v3 (RSILoopV3Agent) / oracle_cov. Frozen: v3 alive >=10/60 both
bands of EVERY family AND meals>0 AND v3 >= 0.8*oracle (per family).
Smoke seeds disclosed in the prereg are inside L2/M2/N2.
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
from viability_agi.chain.rsi_loop import RSILoopV3Agent
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import run_episode
from viability_agi.perturbations import perturbed_world

OUT = ROOT / "results" / "rsi_v3_1656.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
PLAN = {
    "p_resource_layout": {"L2": (7900000, 60), "L3": (7905000, 60)},
    "p_dynamics": {"M2": (7950000, 60), "M3": (7955000, 60)},
    "p_vision": {"N2": (8000000, 60), "N3": (8005000, 60)},
    "clean": {"O2": (8050000, 60), "O3": (8055000, 60)},
}
HORIZON = 100
MIN_ALIVE = 10
ARMS = ("bare", "v3", "oracle_cov")


def run_one(data, fam, seed, arm):
    learner = MechLearner.from_dict(data["learner"])
    kw = dict(mode="mechanism", seed=seed, horizon=3, advance_sim=True)
    if arm == "bare":
        agent = MechAgent(learner, **kw)
    elif arm == "v3":
        agent = RSILoopV3Agent(learner, **kw, rsi_v3_enabled=True)
    elif arm == "oracle_cov":
        agent = MechAgent(learner, **kw, coverage_explore=True)
    else:
        raise ValueError(arm)
    env = ViabilityEnv(perturbed_world(fam, seed))
    ep = run_episode(env, agent, horizon=HORIZON)
    return {"seed": seed, "surv": int(bool(ep.survived)),
            "meals": ep.resources_consumed,
            "adopted": sorted(getattr(agent, "_adopted", [])),
            "detectors": [e.get("detector") for e in
                          getattr(agent, "rsi_journal", [])]}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    data = json.loads(LEARNER.read_text(encoding="utf-8"))
    t0 = time.time()
    stats = {}
    rows = {}
    for fam, bands in PLAN.items():
        rows[fam] = {}
        for b, (start, n) in bands.items():
            seeds = list(range(start, start + n))
            rows[fam][b] = {}
            for arm in ARMS:
                rr = [run_one(data, fam, s, arm) for s in seeds]
                rr.sort(key=lambda r: r["seed"])
                rows[fam][b][arm] = rr
                stats.setdefault(fam, {}).setdefault(arm, {})[b] = {
                    "alive": sum(r["surv"] for r in rr),
                    "meals": sum(r["meals"] for r in rr)}
            print(f"{fam} {b}: " +
                  " ".join(f"{arm}={stats[fam][arm][b]['alive']}"
                           for arm in ARMS) +
                  f" [{time.time()-t0:.0f}s]", flush=True)
    # adoption bookkeeping
    adopt = {}
    for fam in PLAN:
        d2 = d3 = d4 = 0
        for b in PLAN[fam]:
            for r in rows[fam][b]["v3"]:
                d2 += r["detectors"].count("D2_static")
                d3 += r["detectors"].count("D3_wandering")
                d4 += r["detectors"].count("D4_visible_unreachable")
        adopt[fam] = {"D2": d2, "D3": d3, "D4": d4}
    ok = True
    per_fam = {}
    for fam in PLAN:
        v = stats[fam]["v3"]
        o = stats[fam]["oracle_cov"]
        fam_ok = all(v[b]["alive"] >= MIN_ALIVE for b in v) and \
            all(v[b]["meals"] > 0 for b in v) and \
            all(v[b]["alive"] >= 0.8 * o[b]["alive"] for b in v)
        per_fam[fam] = fam_ok
        ok = ok and fam_ok
    trigger = sum(adopt[f]["D2"] + adopt[f]["D3"] + adopt[f]["D4"]
                  for f in adopt)
    if trigger == 0:
        verdict = "S1_no_self_trigger"
    elif ok:
        verdict = "S1_v3_transfer_closed"
    else:
        verdict = "S1_v3_fail"
    payload = {"docs": "1656", "prereg": "docs/1656",
               "authorization": "D-2026-11-17-05 overnight delegation",
               "plan": {f: {b: [s, s + n - 1] for b, (s, n) in bs.items()}
                        for f, bs in PLAN.items()},
               "stats": stats, "detector_attribution": adopt,
               "per_family_pass": per_fam, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "RSI v3 = three self-detectors -> one certified fix; "
                         "cross-world transfer within MechAgent device "
                         "families only; not CuriosityAgent/p_body; not full "
                         "RSI; K sensitivity not swept"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("detector attribution:", json.dumps(adopt))
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
