"""docs/1275: shadow caliber-corrected probe (window=death_step-probe_step).

Fixes docs/1273 full-horizon budget caliber: preview survives to death_step (not
HORIZON=300), uses plan_actions window param + sim['survive']. Quantifies the real
shadow-flag rescuable upper bound for 144 budget_locked lives.

Run: .venv/Scripts/python.exe scripts/shadow_caliber_probe.py --workers 4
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
from glm_ba_optimal import beam_orders_full, plan_actions  # noqa: E402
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
    target = max(1, death_step // 2)
    for _ in range(HORIZON):
        if not obs.alive or ag.t >= target:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    probe_step = ag.t
    probe_energy = round(float(obs.energy), 3)
    window = max(1, death_step - probe_step)  # survive to death_step, not 300
    ids, bel = ag._p2_known()
    n_known = len(ids)
    survive = 0
    sim_energy = sim_gained = sim_moves = None
    sim_none = True
    if ids:
        sub = ag._p2_sub(tuple(obs.position), obs.energy, ids, bel)
        if sub is not None and sub.n > 0 and sub.m_cap >= 0:
            orders = beam_orders_full(sub, width=800, max_orders=8)
            best = None
            for (o, _s, _M) in orders[:8]:
                actions, sim, reason = plan_actions(sub, o, mode="avoid",
                                                    start=tuple(obs.position),
                                                    energy0=obs.energy, window=window)
                if sim is None:
                    continue
                if best is None or (sim["gained"], -sim["moves"]) > (best["gained"], -best["moves"]):
                    best = sim
            if best is not None:
                sim_none = False
                survive = int(best.get("survive", 0))
                sim_energy = round(float(best.get("energy", 0.0)), 3)
                sim_gained = round(float(best.get("gained", 0.0)), 3)
                sim_moves = best.get("moves")
    return {"seed": seed, "death_step": death_step, "rem_sum": rem, "deficit": deficit,
            "probe_step": probe_step, "probe_energy": probe_energy, "window": window,
            "n_known": n_known, "preview_survive": survive, "sim_none": sim_none,
            "sim_energy": sim_energy, "sim_gained": sim_gained, "sim_moves": sim_moves}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/shadow_caliber_probe_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    seeds = budget_locked_seeds()
    n = len(seeds)
    with Pool(args.workers) as pool:
        results = pool.map(probe_one, seeds)
    n_survive = sum(r["preview_survive"] for r in results)
    n_sim_none = sum(1 for r in results if r["sim_none"])
    frac = round(n_survive / n, 4) if n else None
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
               "n_preview_survive": n_survive, "preview_survive_frac": frac,
               "n_sim_none": n_sim_none, "sim_none_frac": sim_none_frac,
               "probe_energy_quantiles": {"p10": quant(probe_energies, 0.1),
                                          "p50": quant(probe_energies, 0.5),
                                          "p90": quant(probe_energies, 0.9)},
               "caliber": "window=death_step-probe_step, sim['survive']",
               "verdict": verdict, "sample": results[:20],
               "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("n_budget_locked=%s count_ok=%s" % (n, count_ok))
    print("n_preview_survive=%s frac=%s | n_sim_none=%s sim_none_frac=%s" % (
        n_survive, frac, n_sim_none, sim_none_frac))
    print("probe_energy q=%s" % payload["probe_energy_quantiles"])
    print("VERDICT=%s elapsed=%ss -> %s" % (verdict, payload["elapsed_s"], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())