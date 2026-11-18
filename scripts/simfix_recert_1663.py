"""docs/1663 -- re-certification of the COV recommended config after the
_sim_view radius fix. Two NEW make_world bands R2/S2, paired arms:
COV-quirk (runtime patch restoring the pre-fix radius=None semantics) vs
COV-fixed (current src). Frozen: fixed alive >=10/60 both bands AND meals>0
AND fixed-quirk alive diff >= -3/60. Per-life 4-tuple divergence reported.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechAgent, MechLearner
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import make_world, run_episode

OUT = ROOT / "results" / "simfix_recert_1663.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
BANDS = {"R2": 8300000, "S2": 8350000}
N = 60
HORIZON = 100


def run_one(data, seed, arm):
    learner = MechLearner.from_dict(data["learner"])
    agent = MechAgent(learner, mode="mechanism", seed=seed, horizon=3,
                      coverage_explore=True, advance_sim=True)
    if arm == "quirk":
        # restore pre-fix semantics verbatim: radius attribute never existed
        # on MechAgent, so getattr returned None => no filtering.
        def sim_view_none(observation, sim_pos):
            out = []
            for r in observation.visible_resources:
                out.append(r)
            return out
        agent._sim_view = sim_view_none
    env = ViabilityEnv(make_world(seed))
    ep = run_episode(env, agent, horizon=HORIZON)
    return {"seed": seed, "surv": int(bool(ep.survived)),
            "meals": ep.resources_consumed,
            "action_counts": ep.action_counts, "energy": ep.energy}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    data = json.loads(LEARNER.read_text(encoding="utf-8"))
    t0 = time.time()
    stats = {}
    rows = {}
    diverged = {}
    for b, start in BANDS.items():
        rows[b] = {}
        per = {}
        for arm in ("quirk", "fixed"):
            rr = [run_one(data, s, arm) for s in range(start, start + N)]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
            stats.setdefault(arm, {})[b] = {
                "alive": sum(r["surv"] for r in rr),
                "meals": sum(r["meals"] for r in rr)}
        old = {r["seed"]: r for r in rows[b]["quirk"]}
        n_div = 0
        for r in rows[b]["fixed"]:
            o = old[r["seed"]]
            if (r["surv"], r["meals"], r["action_counts"], r["energy"]) != \
                    (o["surv"], o["meals"], o["action_counts"], o["energy"]):
                n_div += 1
        diverged[b] = n_div
        diff = stats["fixed"][b]["alive"] - stats["quirk"][b]["alive"]
        per = {"alive_diff": diff,
               "pass": stats["fixed"][b]["alive"] >= 10 and
                       stats["fixed"][b]["meals"] > 0 and diff >= -3}
        stats.setdefault("pair", {})[b] = per
        print(f"band{b}: quirk={stats['quirk'][b]['alive']} "
              f"fixed={stats['fixed'][b]['alive']} diverged={n_div}/60 "
              f"[{time.time()-t0:.0f}s]", flush=True)
    ok = all(stats["pair"][b]["pass"] for b in BANDS)
    if all(d == 0 for d in diverged.values()):
        verdict = "S1_inert"
    elif ok:
        verdict = "S1_safe"
    else:
        verdict = "S1_regress"
    payload = {"docs": "1663", "prereg": "docs/1663",
               "authorization": "D-2026-11-18-01 (d)",
               "bands": {b: [s, s + N - 1] for b, s in BANDS.items()},
               "stats": stats, "diverged_per_band": diverged,
               "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "re-certification of COV (coverage_explore+"
                         "advance_sim) after the _sim_view radius fix; quirk "
                         "arm = runtime patch restoring pre-fix semantics; "
                         "default branch untouched (advance_sim=False never "
                         "calls _sim_view)"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
