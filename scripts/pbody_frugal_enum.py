"""p_body bottleneck: diagnose failure mode + brute-force frugality flags.

The v0.11 baseline survives p_body at 1.25% while the myopic-greedy oracle
survives 31.25% (results/curiosity_v011_formal.json). The oracle never explores;
it only moves to KNOWN resources when gain - travel*step_cost > 0, else rests.
CuriosityAgent pays frontier-discovery movement that p_body (step_cost 3.5 vs
2.5) makes lethal. Hypothesis: the gap is exploration COST, not cost calibration
(the baseline reads true costs from config). This script measures the failure
mode and enumerates existing default-off frugality mechanisms on p_body.

Run:
  .venv/Scripts/python.exe scripts/pbody_frugal_enum.py --mode smoke   # 20 seeds
  .venv/Scripts/python.exe scripts/pbody_frugal_enum.py --mode full    # 80 seeds
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from scripts.floor_feasibility import oracle_episode  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world, SEED_BANDS  # noqa: E402

COND = "p_body"

# Each variant is a kwargs dict for CuriosityAgent (plan=True always). All are
# existing default-off flags; nothing here edits the agent or the baseline.
VARIANTS = {
    "marginal":          dict(plan=True, marginal_pricing=True),
    "marginal_rate":     dict(plan=True, marginal_pricing=True, frontier_pick="rate"),
    "marginal_cells":    dict(plan=True, marginal_pricing=True, frontier_pick="cells"),
    "marginal_nearest":  dict(plan=True, marginal_pricing=True, frontier_pick="nearest"),
    "marginal_rate_rt":  dict(plan=True, marginal_pricing=True, frontier_pick="rate_rt"),
}


def run_variant(kwargs, band):
    surv = 0
    steps_lived = []
    census_sum = Counter()
    disc_frac = []
    for s in band:
        cfg = perturbed_world(COND, s)
        env = ViabilityEnv(cfg)
        ag = CuriosityAgent(cfg, **kwargs)
        ag.reset()
        obs = env.reset()
        for _ in range(HORIZON):
            if not obs.alive:
                break
            a = ag.act(obs)
            r = env.step(a)
            ag.learn_step(a, r.info, r.observation)
            obs = r.observation
        if obs.alive:
            surv += 1
        steps_lived.append(obs.step)
        census_sum.update(ag.census)
        if ag.n_resources > 0:
            disc_frac.append(ag.discovered / ag.n_resources)
    n = len(band)
    return {
        "surv": surv, "n": n, "rate": surv / n,
        "mean_steps": statistics.fmean(steps_lived),
        "mean_disc": statistics.fmean(disc_frac) if disc_frac else 0.0,
        "census": dict(census_sum),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["smoke", "full"], default="smoke")
    ap.add_argument("--oracle", action="store_true", help="also run oracle")
    args = ap.parse_args()

    full_band = list(SEED_BANDS[COND])
    band = full_band if args.mode == "full" else full_band[:20]
    print(f"cond={COND} mode={args.mode} n={len(band)} horizon={HORIZON}")

    rows = {}
    if args.oracle:
        t0 = time.time()
        osurv = 0
        osteps = []
        for s in band:
            env = ViabilityEnv(perturbed_world(COND, s))
            r = oracle_episode(env)
            osurv += int(r["survived"])
            osteps.append(r["steps"])
        rows["oracle"] = {"surv": osurv, "n": len(band),
                          "rate": osurv / len(band),
                          "mean_steps": statistics.fmean(osteps)}
        print(f"{'oracle':16s} rate={osurv/len(band):.3f} "
              f"steps={statistics.fmean(osteps):6.1f}  ({time.time()-t0:.1f}s)")

    for name, kw in VARIANTS.items():
        t0 = time.time()
        r = run_variant(kw, band)
        rows[name] = r
        c = r["census"]
        print(f"{name:16s} rate={r['rate']:.3f} ({r['surv']}/{r['n']}) "
              f"steps={r['mean_steps']:6.1f} disc={r['mean_disc']:.2f} "
              f"forage={c.get('forage',0)} chain={c.get('target_chain',0)} "
              f"front={c.get('target_frontier',0)} rest={c.get('rest_hold',0)+c.get('rest_floor',0)} "
              f"gamble={c.get('gamble_entity',0)}  ({time.time()-t0:.1f}s)")

    out = ROOT / "results" / f"pbody_frugal_enum2_{args.mode}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"cond": COND, "mode": args.mode,
                               "n": len(band), "rows": rows}, indent=2))
    print(f"\nSaved -> {out}")


if __name__ == "__main__":
    main()