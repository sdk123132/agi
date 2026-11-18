"""docs/1661 -- D4 FORAGE_K multi-band sensitivity: two NEW layout bands
L4/L5 x K in {1,3,8,12}. v3 self-comparison only (K is a design constant,
not a flag). Frozen: per band max_K(alive) - alive(K=3) <= 3/60 and grid
spread <= 5/60 => S1_k_plateau.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from viability_agi.chain import MechLearner
from viability_agi.environment import ViabilityEnv
from viability_agi.episode import run_episode
from viability_agi.perturbations import perturbed_world
import viability_agi.chain.rsi_loop as rl

OUT = ROOT / "results" / "d4_multiband_sens_1661.json"
LEARNER = ROOT / "results/chain_mech_2193000_v040_20261112_r4.json"
BANDS = {"L4": 8200000, "L5": 8250000}
N = 60
K_GRID = (1, 3, 8, 12)


def run_band(data, fam, start, K):
    cls = type(f"V3K{K}", (rl.RSILoopV3Agent,),
               {"FORAGE_K": K, "WANDER_K": 5})
    rows = []
    for s in range(start, start + N):
        learner = MechLearner.from_dict(data["learner"])
        ag = cls(learner, mode="mechanism", seed=s, horizon=3,
                 advance_sim=True, rsi_v3_enabled=True)
        env = ViabilityEnv(perturbed_world(fam, s))
        ep = run_episode(env, ag, horizon=100)
        rows.append({"seed": s, "surv": int(bool(ep.survived)),
                     "meals": ep.resources_consumed})
    rows.sort(key=lambda r: r["seed"])
    return rows


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    data = json.loads(LEARNER.read_text(encoding="utf-8"))
    t0 = time.time()
    out = {}
    verdicts = []
    for b, start in BANDS.items():
        out[b] = {}
        for K in K_GRID:
            rows = run_band(data, "p_resource_layout", start, K)
            out[b][K] = {"alive": sum(r["surv"] for r in rows),
                         "meals": sum(r["meals"] for r in rows),
                         "rows": rows}
            print(f"{b} K={K}: alive {out[b][K]['alive']}/60 "
                  f"[{time.time()-t0:.0f}s]", flush=True)
        best = max(out[b][K]["alive"] for K in K_GRID)
        spread = max(out[b][K]["alive"] for K in K_GRID) - \
            min(out[b][K]["alive"] for K in K_GRID)
        gap = best - out[b][3]["alive"]
        ok = gap <= 3 and spread <= 5 and out[b][3]["alive"] >= 10
        verdicts.append(ok)
        out[b]["plateau"] = {"best": best, "gap_to_K3": gap,
                             "spread": spread, "pass": ok}
    verdict = "S1_k_plateau" if all(verdicts) else "S1_k_spike"
    payload = {"docs": "1661", "prereg": "docs/1661",
               "authorization": "D-2026-11-18-01 (b)",
               "bands": {b: [s, s + N - 1] for b, s in BANDS.items()},
               "k_grid": list(K_GRID), "stats": out, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1),
               "limits": "multi-band sensitivity of the declared FORAGE_K=3 "
                         "design constant; v3 self-comparison; no src change; "
                         "WANDER_K untouched (empirically redundant)"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
