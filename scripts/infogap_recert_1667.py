"""docs/1667 -- re-measure the p_body information gap on the current
generation (v0.15-equivalent diagnostic config, docs/1644-1655 lineage).
Three arms x two NEW bands X2/Y2 x 80 lives. inject_fullinfo machinery
imported verbatim from docs/1012's script. Diagnostic only.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from scripts._pbody_fullinfo_diag import inject_fullinfo  # noqa: E402
from scripts.floor_feasibility import oracle_episode  # noqa: E402
from viability_agi.environment import ViabilityEnv  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

OUT = ROOT / "results" / "infogap_current_1667.json"
BANDS = {"X2": 8600000, "Y2": 8650000}
N = 80
V015EQ = dict(plan=True, marginal_pricing=True, frontier_pick="cells",
              sweep_cutoff=0.95, deep_sweep=False, harvest_first=True)
assert HORIZON == 300


def run_normal_fullinfo(cfg, arm):
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, **V015EQ)
    ag.reset()
    if arm == "fullinfo":
        inject_fullinfo(ag, cfg)
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return int(bool(obs.alive))


def run_oracle(cfg):
    env = ViabilityEnv(cfg)
    return int(bool(oracle_episode(env)["survived"]))


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    t0 = time.time()
    rows = {}
    stats = {}
    gaps = {}
    for b, start in BANDS.items():
        rows[b] = {}
        for arm in ("normal", "fullinfo", "oracle"):
            rr = []
            for s in range(start, start + N):
                cfg = perturbed_world("p_body", s)
                if arm == "oracle":
                    surv = run_oracle(cfg)
                else:
                    surv = run_normal_fullinfo(cfg, arm)
                rr.append({"seed": s, "surv": surv})
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
            stats.setdefault(arm, {})[b] = sum(r["surv"] for r in rr)
        n = {r["seed"]: r["surv"] for r in rows[b]["normal"]}
        f = {r["seed"]: r["surv"] for r in rows[b]["fullinfo"]}
        o = {r["seed"]: r["surv"] for r in rows[b]["oracle"]}
        info_up = sum(1 for s in n if f[s] and not n[s])
        info_dn = sum(1 for s in n if n[s] and not f[s])
        gaps[b] = {"info_up": info_up, "info_dn": info_dn,
                   "info_gap": info_up - info_dn,
                   "plan_up": sum(1 for s in o if o[s] and not f[s]),
                   "plan_dn": sum(1 for s in o if f[s] and not o[s])}
        print(f"band{b}: normal={stats['normal'][b]} "
              f"fullinfo={stats['fullinfo'][b]} oracle={stats['oracle'][b]} "
              f"info_gap={gaps[b]['info_gap']:+d} [{time.time()-t0:.0f}s]",
              flush=True)
    vals = [gaps[b]["info_gap"] for b in BANDS]
    if all(v >= 12 for v in vals):
        verdict = "S1_gap_persists"
    elif all(abs(v) <= 3 for v in vals):
        verdict = "S1_gap_small"
    else:
        verdict = "S1_partial"
    payload = {"docs": "1667", "prereg": "docs/1667",
               "authorization": "D-2026-11-18-01 (c)",
               "bands": {b: [s, s + N - 1] for b, s in BANDS.items()},
               "config": V015EQ, "stats": stats, "gaps": gaps,
               "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "diagnostic only (fullinfo = oracle-info cheat, not "
                         "deployable); v0.15-equivalent config, KBTrigger "
                         "out of scope; inject_fullinfo reused verbatim "
                         "from docs/1012"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
