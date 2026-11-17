"""docs/1624 s7 gap closure: V-A guard-margin sensitivity sweep.

docs/1624 measured V-A only at out_guard_margin=10.0 and flagged this as the
round's explicit gap -- exactly the single-config mistake owner challenged in D5.
This sweeps the margin on the SAME two bands so the winning config is not an
isolated peak.

Frozen judgement (same as 1622): paired bootstrap CI must exclude 0 on BOTH
bands. Neighbour stability is reported (1382/1621 anti-overfit precedent).
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from viability_agi.environment import ViabilityEnv, ActionType  # noqa: E402
from viability_agi.episode import make_world  # noqa: E402
from invariant_chain_agent import InvariantChainAgent  # noqa: E402

OUT = ROOT / "results" / "out_va_margin_sweep_1624.json"
BANDS = {"J": list(range(6100000, 6100200)),
         "K": list(range(6150000, 6150200))}
MARGINS = (0.0, 5.0, 10.0, 15.0, 20.0, 30.0, 45.0, 60.0)
HORIZON = 300


def run_one(seed, margin=None):
    cfg = make_world(seed)
    env = ViabilityEnv(cfg)
    flags = {} if margin is None else {"out_energy_guard": True,
                                       "out_guard_margin": margin}
    ag = InvariantChainAgent(cfg, precision="mean", certify=True, n_poly=32,
                             **flags)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        headroom_ok = obs.energy < cfg.max_energy
        sr = env.step(a)
        if a.kind == ActionType.FORAGE:
            eid = sr.info.get("consumed_resource_id")
            gain = float(sr.info.get("energy_gained", 0.0) or 0.0)
            ag.bite(tuple(obs.position), eid is not None, eid, obs.step, gain,
                    headroom_ok)
        obs = sr.observation
        if sr.done:
            break
    return {"seed": seed, "surv": int(bool(obs.alive)),
            "guard_block": ag.n_out_guard_block, "cert_out": ag.n_cert_out}


def boot_ci(diffs, n_boot=2000, seed=12345):
    rng = random.Random(seed)
    n = len(diffs)
    if n == 0:
        return (0.0, 0.0)
    means = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n
                   for _ in range(n_boot))
    return (means[int(0.025 * n_boot)], means[int(0.975 * n_boot)])


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    t0 = time.time()
    base = {}
    for b, seeds in BANDS.items():
        base[b] = {r["seed"]: r for r in (run_one(s) for s in seeds)}
        print(f"base band{b} alive={sum(r['surv'] for r in base[b].values())}"
              f" [{time.time()-t0:.0f}s]", flush=True)

    grid = {}
    for m in MARGINS:
        entry = {}
        for b, seeds in BANDS.items():
            rows = [run_one(s, m) for s in seeds]
            var = {r["seed"]: r for r in rows}
            diffs = [var[s]["surv"] - base[b][s]["surv"] for s in seeds]
            lo, hi = boot_ci(diffs)
            gained = sum(1 for d in diffs if d > 0)
            lost = sum(1 for d in diffs if d < 0)
            entry[b] = {"net": sum(diffs), "gained": gained, "lost": lost,
                        "ci_lo": lo, "ci_hi": hi, "positive": lo > 0,
                        "alive": sum(r["surv"] for r in rows),
                        "guard_block": sum(r["guard_block"] for r in rows)}
        entry["both_positive"] = all(entry[b]["positive"] for b in BANDS)
        entry["zero_regression"] = all(entry[b]["lost"] == 0 for b in BANDS)
        grid[m] = entry
        print(f"  margin {m:5.1f}  J net={entry['J']['net']:+3d} "
              f"(g{entry['J']['gained']}/l{entry['J']['lost']})  "
              f"K net={entry['K']['net']:+3d} "
              f"(g{entry['K']['gained']}/l{entry['K']['lost']})  "
              f"both_pos={entry['both_positive']} "
              f"zero_reg={entry['zero_regression']} [{time.time()-t0:.0f}s]",
              flush=True)

    winners = [m for m in MARGINS if grid[m]["both_positive"]]
    clean = [m for m in winners if grid[m]["zero_regression"]]
    # neighbour stability: a winner whose immediate neighbours also win
    stable = []
    for i, m in enumerate(MARGINS):
        if m not in winners:
            continue
        nb = [MARGINS[j] for j in (i - 1, i + 1) if 0 <= j < len(MARGINS)]
        if nb and all(x in winners for x in nb):
            stable.append(m)

    payload = {
        "docs": "1624 s7 gap closure", "prereg": "docs/1622 (V-A), gap noted in 1624",
        "purpose": "avoid repeating the D5 single-config mistake",
        "margins": list(MARGINS), "bands": {k: [v[0], v[-1]] for k, v in BANDS.items()},
        "n_per_band": 200, "grid": grid,
        "winners_both_bands": winners, "zero_regression_winners": clean,
        "neighbour_stable_winners": stable,
        "elapsed_s": round(time.time() - t0, 1),
        "limits": "InvariantChainAgent + make_world single phase, n_poly=32; "
                  "same two bands as 1624 (J/K), NOT additional new bands; "
                  "bootstrap deterministic seed 12345, 2000 resamples",
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("winners:", winners)
    print("zero-regression winners:", clean)
    print("neighbour-stable winners:", stable)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())