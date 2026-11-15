"""docs/1272: shadow-ledger early-window probe (death_step//2, avoid energy floor).

Reuses docs/1268 P2 preview interface but probes at death_step//2 (mid-trajectory,
energy still sufficient) instead of death_step-5 (docs/1269 energy floor). Adds
sim-None floor detection: S3 (no headroom) requires sim None < 0.5; S4 flags floor.

Run: .venv/Scripts/python.exe scripts/shadow_early_probe.py --workers 4
"""
from __future__ import annotations

import ctypes; k = ctypes.windll.kernel32; k.SetProcessAffinityMask(k.GetCurrentProcess(), 0xFFFF)

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "src", ROOT / "inbox"):
    sys.path.insert(0, str(p))

from curiosity_exploration import HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from glm_p2_run_20261114 import P2Agent, V015  # noqa: E402
from shadow_budget_probe import budget_locked_seeds  # noqa: E402


def quant(vals, q):
    if not vals:
        return None
    s = sorted(vals)
    return round(s[min(len(s) - 1, int(q * len(s)))], 3)


def probe_one(task):
    seed, death_step, rem, deficit = task
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    ag = P2Agent(cfg, mode="p1", **V015)
    ag.reset()
    obs = env.reset()
    target = max(1, death_step // 2)  # early window
    for _ in range(HORIZON):
        if not obs.alive or ag.t >= target:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    probe_energy = round(float(obs.energy), 3)
    ids, bel = ag._p2_known()
    preview_alive = False
    sim_gained = sim_end = None
    n_known = len(ids)
    if ids:
        got = ag._p2_funnel(tuple(obs.position), obs.energy, ids, bel)
        if got is not None:
            _order, sim, _acts = got
            sim_gained = round(float(sim.get("gained", 0.0)), 3)
            sim_end = round(float(obs.energy + sim.get("gained", 0.0)
                                  - cfg.passive_energy_cost * (HORIZON - ag.t)), 3)
            preview_alive = sim_end is not None and sim_end > 0
    return {"seed": seed, "death_step": death_step, "rem_sum": rem,
            "deficit": deficit, "probe_step": ag.t, "probe_energy": probe_energy,
            "n_known": n_known, "preview_alive": preview_alive,
            "sim_gained": sim_gained, "sim_end_energy": sim_end}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/shadow_early_probe_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    seeds = budget_locked_seeds()
    n = len(seeds)
    with Pool(args.workers) as pool:
        results = pool.map(probe_one, seeds)
    n_preview_alive = sum(1 for r in results if r["preview_alive"])
    n_sim_none = sum(1 for r in results if r["sim_end_energy"] is None)
    frac = round(n_preview_alive / n, 4) if n else None
    sim_none_frac = round(n_sim_none / n, 4) if n else None
    probe_energies = [r["probe_energy"] for r in results]
    count_ok = abs(n - 144) / 144 <= 0.05
    if not count_ok or n == 0:
        verdict = "S5_device_error"
    elif sim_none_frac >= 0.5:
        verdict = "S4_device_floor"
    elif frac >= 0.3:
        verdict = "S1_shadow_headroom"
    elif frac > 0:
        verdict = "S2_shadow_limited"
    else:
        verdict = "S3_shadow_no_headroom"
    payload = {"n_budget_locked": n, "count_vs_1265_ok": count_ok,
               "n_preview_alive": n_preview_alive, "preview_alive_frac": frac,
               "n_sim_none": n_sim_none, "sim_none_frac": sim_none_frac,
               "probe_energy_quantiles": {"p10": quant(probe_energies, 0.1),
                                          "p50": quant(probe_energies, 0.5),
                                          "p90": quant(probe_energies, 0.9)},
               "window": "death_step//2", "verdict": verdict,
               "sample": results[:20], "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("n_budget_locked=%s count_ok=%s" % (n, count_ok))
    print("n_preview_alive=%s frac=%s | n_sim_none=%s sim_none_frac=%s" % (
        n_preview_alive, frac, n_sim_none, sim_none_frac))
    print("probe_energy q=%s" % payload["probe_energy_quantiles"])
    print("VERDICT=%s elapsed=%ss -> %s" % (verdict, payload["elapsed_s"], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())