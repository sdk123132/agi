"""docs/1642 -- migrate V-A energy-guard idea to p_body CuriosityAgent.

At act end: if chosen MOVE has projected energy <= margin AND current energy is
low (< max_energy*0.5) => rest instead (conserve). margin=10, window=50 pre-declared.
Two NEW bands Z/A2. Arms base / VA_mig.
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
sys.path.insert(0, str(ROOT / "scripts"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType, Action  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402

OUT = ROOT / "results" / "va_pbody_mig_1642.json"
BANDS = {"Z": list(range(7300000, 7300080)),
         "A2": list(range(7350000, 7350080))}
GATE = 1.5
MARGIN = 10.0
LOW_WIN = 50.0
assert HORIZON == 300


class VAMigAgent(CuriosityAgent):
    def __init__(self, cfg):
        super().__init__(cfg, plan=True, marginal_pricing=True,
                         frontier_pick="cells", sweep_cutoff=0.95,
                         deep_sweep=False, harvest_first=True)
        self.n_guard = 0

    def act(self, obs):
        a0 = super().act(obs)
        if a0.kind is ActionType.MOVE and obs.energy < LOW_WIN:
            d = math.hypot(getattr(a0, "x", 0.0) or 0.0,
                           getattr(a0, "y", 0.0) or 0.0)
            k = math.ceil(d / max(float(self.cfg.max_move_distance), 1e-9))
            proj = float(obs.energy) - k * (
                float(self.cfg.passive_energy_cost)
                + float(self.cfg.move_energy_cost))
            if proj <= MARGIN:
                self.n_guard += 1
                return Action.rest()
        return a0


def run_one(seed, arm):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    if arm == "base":
        ag = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                            frontier_pick="cells", sweep_cutoff=0.95,
                            deep_sweep=False, harvest_first=True)
    else:
        ag = VAMigAgent(cfg)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return {"seed": seed, "surv": int(bool(obs.alive)),
            "end_energy": obs.energy, "guard": getattr(ag, "n_guard", 0)}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    t0 = time.time()
    rows = {}
    stats = {}
    for b, seeds in BANDS.items():
        rows[b] = {}
        for arm in ("base", "VA_mig"):
            rr = [run_one(s, arm) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
        bb = {r["seed"]: r for r in rows[b]["base"]}
        vv = {r["seed"]: r for r in rows[b]["VA_mig"]}
        g = sum(1 for s in seeds if vv[s]["surv"] and not bb[s]["surv"])
        l = sum(1 for s in seeds if bb[s]["surv"] and not vv[s]["surv"])
        stats[b] = {"gained": g, "lost": l, "net": g - l,
                    "net_per_80": (g - l) * 80.0 / len(seeds),
                    "base_alive": sum(bb[s]["surv"] for s in seeds),
                    "va_alive": sum(vv[s]["surv"] for s in seeds),
                    "guard_triggers": sum(vv[s]["guard"] for s in seeds)}
        print(f"band{b} base={stats[b]['base_alive']} va={stats[b]['va_alive']} "
              f"net={stats[b]['net']:+d} (g{g}/l{l}) "
              f"guard={stats[b]['guard_triggers']} [{time.time()-t0:.0f}s]",
              flush=True)
    dose = sum(stats[b]["guard_triggers"] for b in BANDS)
    pass_b = [b for b in BANDS if stats[b]["net_per_80"] >= GATE]
    neg_b = [b for b in BANDS if stats[b]["net_per_80"] < -GATE]
    if dose == 0:
        verdict = "S1_mig_no_dose"
    elif len(pass_b) >= 2 and not neg_b:
        verdict = "S1_mig_pass"
    else:
        verdict = "S1_mig_fail"
    payload = {"docs": "1642", "prereg": "docs/1642",
               "authorization": "owner direct continue",
               "margin_frozen": MARGIN, "low_window_frozen": LOW_WIN,
               "stats": stats, "dose": dose, "pass_bands": pass_b,
               "neg_bands": neg_b, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "p_body de-injected; V-A idea migrated as low-energy "
                         "move guard; coverage NOT migrated (1641 not对症); "
                         "margin/window pre-declared not tuned"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())