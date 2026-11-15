"""7-world registered-band comparison: baseline v0.11 vs a frugality variant.

Hard rule 1: the baseline is never silently changed. This script runs the
registered v0.11 baseline AND a default-off variant on all 7 registered
conditions x 80 seeds, so the net effect on the band sum is visible. Used to
test whether the p_body improvement (marginal_cells) regresses other worlds.

Run:
  .venv/Scripts/python.exe scripts/pbody_variant_7world.py --variant marginal_cells
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world, SEED_BANDS  # noqa: E402

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")

VARIANTS = {
    "baseline":      dict(plan=True),
    "marginal":      dict(plan=True, marginal_pricing=True),
    "marginal_cells": dict(plan=True, marginal_pricing=True, frontier_pick="cells"),
}


def run_cond(cond, kw, offset=0):
    band = [s + offset for s in SEED_BANDS[cond]]
    surv = 0
    for s in band:
        cfg = perturbed_world(cond, s)
        env = ViabilityEnv(cfg)
        ag = CuriosityAgent(cfg, **kw)
        ag.reset(); obs = env.reset()
        for _ in range(HORIZON):
            if not obs.alive: break
            a = ag.act(obs); r = env.step(a)
            ag.learn_step(a, r.info, r.observation); obs = r.observation
        surv += int(obs.alive)
    return surv, len(band)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="marginal_cells", choices=list(VARIANTS))
    ap.add_argument("--offset", type=int, default=0,
                    help="shift all bands for an independent replication")
    args = ap.parse_args()
    kw = VARIANTS[args.variant]
    print(f"variant={args.variant} offset={args.offset} kwargs={kw}")
    print(f"{'cond':20s} {'baseline':>10s} {args.variant:>14s} {'delta':>8s}")
    base_sum = var_sum = 0.0
    rows = {}
    for cond in CONDS:
        t0 = time.time()
        b, n = run_cond(cond, VARIANTS["baseline"], args.offset)
        v, _ = run_cond(cond, kw, args.offset)
        br, vr = b / n, v / n
        base_sum += br; var_sum += vr
        rows[cond] = {"baseline": br, "variant": vr,
                      "base_surv": b, "var_surv": v, "n": n}
        print(f"{cond:20s} {br:>10.3f} {vr:>14.3f} {vr-br:>+8.3f}  ({time.time()-t0:.1f}s)")
    print("-" * 56)
    print(f"{'SUM':20s} {base_sum:>10.4f} {var_sum:>14.4f} {var_sum-base_sum:>+8.4f}")
    out = ROOT / "results" / f"pbody_7world_{args.variant}_off{args.offset}.json"
    out.write_text(json.dumps({"variant": args.variant, "offset": args.offset,
                               "kwargs": kw,
                               "conds": rows, "base_sum": base_sum,
                               "var_sum": var_sum}, indent=2))
    print(f"Saved -> {out}")


if __name__ == "__main__":
    main()