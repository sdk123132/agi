"""docs/1644 supplement -- fix_route: at low energy, only move if it reaches a
known edible resource within budget (positive net); else rest. Targets the
attributed cause (net-negative moves at low energy). Two bands B2/C2.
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

OUT = ROOT / "results" / "pbody_fix_route_1644.json"
BANDS = {"B2": list(range(7400000, 7400080)),
         "C2": list(range(7450000, 7450080))}
GATE = 1.5
LOW = 50.0
assert HORIZON == 300


class FixRouteAgent(CuriosityAgent):
    def act(self, obs):
        a0 = super().act(obs)
        if a0.kind is ActionType.MOVE and obs.energy < LOW:
            # does this move head toward a known edible resource within budget?
            dx = getattr(a0, "x", 0.0) or 0.0
            dy = getattr(a0, "y", 0.0) or 0.0
            nx, ny = obs.position[0] + dx, obs.position[1] + dy
            best = None
            for eid, m in self.ents.items():
                if eid in self.depleted or m["rem"] <= 0:
                    continue
                d_now = math.hypot(obs.position[0] - m["x"], obs.position[1] - m["y"])
                d_new = math.hypot(nx - m["x"], ny - m["y"])
                if d_new < d_now and (best is None or d_new < best):
                    best = d_new
            if best is None:
                return Action.rest()  # move not toward any edible => conserve
            k = math.ceil(best / max(float(self.cfg.max_move_distance), 1e-9))
            cost = k * (float(self.cfg.passive_energy_cost)
                        + float(self.cfg.move_energy_cost))
            gain = min(self.meal, 25.0)
            if gain - cost <= 0:
                return Action.rest()  # cannot afford to reach => conserve
        return a0


def run_one(seed, arm):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    if arm == "base":
        ag = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                            frontier_pick="cells", sweep_cutoff=0.95,
                            deep_sweep=False, harvest_first=True)
    else:
        ag = FixRouteAgent(cfg, plan=True, marginal_pricing=True,
                           frontier_pick="cells", sweep_cutoff=0.95,
                           deep_sweep=False, harvest_first=True)
    ag.reset()
    obs = env.reset()
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        r = env.step(a)
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return {"seed": seed, "surv": int(bool(obs.alive))}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    t0 = time.time()
    stats = {}
    rows = {}
    for b, seeds in BANDS.items():
        rows[b] = {}
        for arm in ("base", "fix_route"):
            rr = [run_one(s, arm) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
        bb = {r["seed"]: r for r in rows[b]["base"]}
        vv = {r["seed"]: r for r in rows[b]["fix_route"]}
        g = sum(1 for s in seeds if vv[s]["surv"] and not bb[s]["surv"])
        l = sum(1 for s in seeds if bb[s]["surv"] and not vv[s]["surv"])
        stats[b] = {"gained": g, "lost": l, "net": g - l,
                    "net_per_80": (g - l) * 80.0 / len(seeds),
                    "base_alive": sum(bb[s]["surv"] for s in seeds),
                    "fix_alive": sum(vv[s]["surv"] for s in seeds)}
        print(f"band{b} base={stats[b]['base_alive']} fix={stats[b]['fix_alive']} "
              f"net={stats[b]['net']:+d} (g{g}/l{l}) [{time.time()-t0:.0f}s]", flush=True)
    pass_b = [b for b in BANDS if stats[b]["net_per_80"] >= GATE]
    neg_b = [b for b in BANDS if stats[b]["net_per_80"] < -GATE]
    verdict = "S1_fix_pass" if (len(pass_b) >= 2 and not neg_b) else "S1_fix_fail"
    payload = {"docs": "1644 supplement", "prereg": "docs/1644",
               "fix": "fix_route (low-energy move only if reaches edible within budget)",
               "low_window_frozen": LOW, "stats": stats,
               "pass_bands": pass_b, "neg_bands": neg_b, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "p_body; targets attributed net-negative low-energy moves; "
                         "own ledger only; B2/C2 same bands as attribution"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())