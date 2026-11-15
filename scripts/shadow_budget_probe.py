"""docs/1268: shadow-ledger budget flag offline-gate probe (zero new band).

For each budget_locked dead life (docs/1265: rem_sum >= passive_floor_deficit),
rollout a P2Agent to death_step-5, then run the BA-planner preview (_p2_funnel,
belief-only) to test whether an optimal harvest chain could survive. Quantifies
the shadow-flag rescuable upper bound (preview-alive but actually-dead fraction).

Run: .venv/Scripts/python.exe scripts/shadow_budget_probe.py --workers 4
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

DEFICIT = ROOT / "inbox" / "glm_t3_deficit_20261114.json"
PROBE_WINDOW = 5  # preview at death_step - 5


def budget_locked_seeds():
    j = json.loads(DEFICIT.read_text(encoding="utf-8"))
    out = []
    for s, r in j.items():
        if s.startswith("_"):
            continue
        rem = float(r.get("rem_sum", 0.0) or 0.0)
        deficit = float(r.get("passive_floor_deficit", 0.0) or 0.0)
        nrem = int(r.get("n_rem", 0) or 0)
        if nrem > 0 and rem > 0 and rem >= deficit:
            out.append((int(s), int(r["death_step"]), rem, deficit))
    return out


def probe_one(task):
    seed, death_step, rem, deficit = task
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    ag = P2Agent(cfg, mode="p1", **V015)
    ag.reset()
    obs = env.reset()
    target = max(1, death_step - PROBE_WINDOW)
    for _ in range(HORIZON):
        if not obs.alive or ag.t >= target:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    # preview at current belief state
    ids, bel = ag._p2_known()
    preview_alive = False
    sim_gained = sim_end = sim_moves = None
    n_known = len(ids)
    if ids:
        got = ag._p2_funnel(tuple(obs.position), obs.energy, ids, bel)
        if got is not None:
            _order, sim, _acts = got
            sim_gained = round(float(sim.get("gained", 0.0)), 3)
            sim_moves = sim.get("moves")
            sim_end = round(float(obs.energy + sim.get("gained", 0.0)
                                  - cfg.passive_energy_cost * (HORIZON - ag.t)), 3)
            # preview-alive: sim end energy > 0 (rough upper bound)
            preview_alive = sim_end is not None and sim_end > 0
    return {"seed": seed, "death_step": death_step, "rem_sum": rem,
            "deficit": deficit, "probe_step": ag.t, "n_known": n_known,
            "preview_alive": preview_alive, "sim_gained": sim_gained,
            "sim_end_energy": sim_end, "sim_moves": sim_moves,
            "actual_alive": int(bool(obs.alive))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    dst = ROOT / "results/shadow_budget_probe_20261114.json"
    if dst.exists():
        print("REFUSING to overwrite", dst); return 2
    t0 = time.time()
    seeds = budget_locked_seeds()
    n = len(seeds)
    with Pool(args.workers) as pool:
        results = pool.map(probe_one, seeds)
    n_preview_alive = sum(1 for r in results if r["preview_alive"])
    frac = round(n_preview_alive / n, 4) if n else None
    count_ok = abs(n - 144) / 144 <= 0.05
    if not count_ok or n == 0:
        verdict = "S4_device_error"
    elif frac >= 0.3:
        verdict = "S1_shadow_headroom"
    elif frac > 0:
        verdict = "S2_shadow_limited"
    else:
        verdict = "S3_shadow_no_headroom"
    payload = {"n_budget_locked": n, "count_vs_1265_ok": count_ok,
               "n_preview_alive": n_preview_alive, "preview_alive_frac": frac,
               "probe_window": PROBE_WINDOW, "verdict": verdict,
               "sample": results[:20], "elapsed_s": round(time.time() - t0, 1)}
    dst.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("n_budget_locked=%s count_ok=%s" % (n, count_ok))
    print("n_preview_alive=%s frac=%s" % (n_preview_alive, frac))
    print("VERDICT=%s elapsed=%ss -> %s" % (verdict, payload["elapsed_s"], dst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())