"""Two robustness checks for the v0.13 marginal-pricing gain.

Part A EXTERNAL VALIDITY: the +0.250 gain was measured on the seven registered
SEED_BANDS. docs/100 retracted a headline for exactly this reason (a lucky
single-band draw), so re-run v0.11 vs marginal on 7 x 80 *fresh* seeds from a
band that intersects nothing in the project (docs/104 §4). Paired per-seed
win/lose counts are reported, not just the aggregate.

Part B IS IT A PRINCIPLE OR A TUNED THRESHOLD: price_scale=1.0 is the value
derived from the ledger (counterfactual cost = move surcharge). If the gain
peaks at some other scale, marginal pricing is just a re-tuned constant.
Scan scale on the REGISTERED bands and compare totals.

Run: .venv\\Scripts\\python.exe scripts\\v013_robustness.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import SEED_BANDS, perturbed_world  # noqa: E402

_PLAN[0] = True

CONDS = ("clean", "p_resource_layout", "p_dynamics", "p_vision",
         "p_hazard", "p_body", "p_scarcity")

# 300_000+ intersects none of: registered eval 0-79, held-out 80-119,
# SEED_BANDS (0-79 / 500-979 / 50_000-50_079), baseline B 1_000-8_999,
# baseline C 100_000-107_999, candidate 1_000_000+, calibration 2_000_000+.
HELD_OUT = {c: range(300_000 + 1_000 * i, 300_000 + 1_000 * i + 80)
            for i, c in enumerate(CONDS)}

SCALES = (0.0, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0)


def episode(cond: str, seed: int, marginal: bool, scale: float = 1.0):
    cfg = perturbed_world(cond, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True, marginal_pricing=marginal,
                        price_scale=scale)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return obs.alive, obs.step


def part_a() -> dict:
    rows = {}
    tot = {"v011": 0.0, "marg": 0.0}
    wins = losses = ties = 0
    print("=== PART A: held-out seeds (7 x 80 fresh worlds) ===", flush=True)
    print(f"{'condition':20s} {'v011':>7s} {'marg':>7s} {'delta':>7s} "
          f"{'win/lose/tie':>14s} {'mean_steps':>11s}", flush=True)
    for cond in CONDS:
        band = list(HELD_OUT[cond])
        n = len(band)
        off = [episode(cond, s, False) for s in band]
        on = [episode(cond, s, True) for s in band]
        a = sum(1 for x, _ in off if x) / n
        b = sum(1 for x, _ in on if x) / n
        w = sum(1 for (x, _), (y, _) in zip(off, on) if y and not x)
        l = sum(1 for (x, _), (y, _) in zip(off, on) if x and not y)
        t = n - w - l
        wins += w
        losses += l
        ties += t
        ms = sum(st for _, st in on) / n
        rows[cond] = {"v011": a, "marg": b, "delta": b - a,
                      "wins": w, "losses": l, "ties": t,
                      "marg_mean_steps": ms, "n": n,
                      "band": [band[0], band[-1]]}
        tot["v011"] += a
        tot["marg"] += b
        print(f"{cond:20s} {a:>7.3f} {b:>7.3f} {b-a:>+7.3f} "
              f"{f'{w}/{l}/{t}':>14s} {ms:>11.1f}", flush=True)
    print(f"{'TOTAL':20s} {tot['v011']:>7.3f} {tot['marg']:>7.3f} "
          f"{tot['marg']-tot['v011']:>+7.3f}", flush=True)
    print(f"paired seeds: wins={wins} losses={losses} ties={ties} "
          f"(n={wins+losses+ties})", flush=True)
    return {"rows": rows, "totals": tot,
            "paired": {"wins": wins, "losses": losses, "ties": ties}}


def part_b() -> dict:
    rows = {}
    totals = {s: 0.0 for s in SCALES}
    print("\n=== PART B: price_scale scan on registered bands ===", flush=True)
    print(f"{'condition':20s} " + " ".join(f"{s:>6.2f}" for s in SCALES),
          flush=True)
    for cond in CONDS:
        band = list(SEED_BANDS[cond])
        n = len(band)
        rows[cond] = {}
        for s in SCALES:
            surv = sum(1 for seed in band
                       if episode(cond, seed, True, s)[0]) / n
            rows[cond][str(s)] = surv
            totals[s] += surv
        print(f"{cond:20s} "
              + " ".join(f"{rows[cond][str(s)]:>6.3f}" for s in SCALES),
              flush=True)
    print(f"{'TOTAL':20s} " + " ".join(f"{totals[s]:>6.3f}" for s in SCALES),
          flush=True)
    return {"scales": list(SCALES), "rows": rows,
            "totals": {str(k): v for k, v in totals.items()},
            "theory_scale": 1.0}


def main() -> None:
    out = {"version": "0.13-robustness",
           "external_validity": part_a(), "price_scan": part_b()}
    p = ROOT / "results" / "curiosity_v013_robustness.json"
    p.write_text(json.dumps(out, indent=2))
    print(f"\nSaved -> {p}")


if __name__ == "__main__":
    main()
