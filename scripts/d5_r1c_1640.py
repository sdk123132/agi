"""docs/1640 -- D5 opportunity-cost fix R1c: only allow the full-tank batch wait
when there is NO uncovered area left to explore (wait then has no opportunity
cost). Coverage ledger from the agent's OWN visited positions, 0.5 grid.

Three bands L/M (repair targets) + Y (holdout). Arms base / R1 / R1c.
Frozen gate: >=2 bands net >= +1.5/80, none < -1.5/80, and R1c lost <= R1 lost on L/M.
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
sys.path.insert(0, str(ROOT / "inbox"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON  # noqa: E402
from viability_agi.environment import ViabilityEnv, ActionType, Action  # noqa: E402
from viability_agi.perturbations import perturbed_world  # noqa: E402
from glm_h5_device_20261114 import H5Agent, MARGIN_DEFAULT  # noqa: E402

OUT = ROOT / "results" / "d5_r1c_1640.json"
BANDS = {"L": list(range(6600000, 6600080)),
         "M": list(range(6650000, 6650080)),
         "Y": list(range(7200000, 7200080))}
GATE = 1.5
assert HORIZON == 300


class R1CAgent(H5Agent, CuriosityAgent):
    def __init__(self, cfg, mode="r1"):
        super().__init__(cfg, plan=True, marginal_pricing=True,
                         frontier_pick="cells", sweep_cutoff=0.95,
                         deep_sweep=False, harvest_first=True)
        self._h5_init(mode="u2", margin=MARGIN_DEFAULT)
        self.r1_mode = mode
        self._cov_uncovered = {(i * 0.5, j * 0.5) for i in range(41)
                               for j in range(41)}
        self._cov_seen = set()

    def reset(self):
        super().reset()
        self._h5_counters_reset()
        self._cov_uncovered = {(i * 0.5, j * 0.5) for i in range(41)
                               for j in range(41)}
        self._cov_seen = set()

    def _cov_mark(self, pos):
        key = (round(pos[0], 3), round(pos[1], 3))
        if key in self._cov_seen:
            return
        self._cov_seen.add(key)
        r = float(self.cfg.sensor_radius)
        self._cov_uncovered = {c for c in self._cov_uncovered
                               if math.hypot(c[0] - pos[0], c[1] - pos[1]) > r}

    def _move_toward(self, pos, tx, ty):
        a = self._h5_move_toward(pos, tx, ty)
        return a if a is not None else super()._move_toward(pos, tx, ty)

    def act(self, obs):
        self._cov_mark(tuple(obs.position))
        a0 = super().act(obs)
        branch = (self.last_focus or {}).get("branch", "?") \
            if self.last_focus is not None else "?"
        if a0.kind is ActionType.FORAGE and branch == "forage":
            eid = (self.last_focus or {}).get("target_id")
            m = self.ents.get(eid) if eid is not None else None
            if m is not None:
                room = float(self.cfg.max_energy) - float(obs.energy)
                rem = self._rem_of(m)
                need = min(self.meal, rem)
                gain = min(rem, self.meal, room)
                if gain < need - 1e-9:
                    if self.r1_mode == "r1c" and self._cov_uncovered:
                        # still unexplored area => waiting has opportunity cost;
                        # do NOT block, let the decision layer explore/eat elsewhere
                        return a0
                    self.h5_r1_blocks += 1
                    self._last_forage_id = None
                    self.intended = 0.0
                    return Action.rest()
            return a0
        return a0


def run_one(seed, arm):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    if arm == "base":
        ag = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                            frontier_pick="cells", sweep_cutoff=0.95,
                            deep_sweep=False, harvest_first=True)
    else:
        ag = R1CAgent(cfg, mode=arm)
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
            "end_energy": obs.energy,
            "r1_blocks": getattr(ag, "h5_r1_blocks", 0),
            "uncov_end": len(getattr(ag, "_cov_uncovered", set()))}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    t0 = time.time()
    rows = {}
    stats = {}
    for b, seeds in BANDS.items():
        rows[b] = {}
        for arm in ("base", "r1", "r1c"):
            rr = [run_one(s, arm) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
        bb = {r["seed"]: r for r in rows[b]["base"]}
        for arm in ("r1", "r1c"):
            vv = {r["seed"]: r for r in rows[b][arm]}
            g = sum(1 for s in seeds if vv[s]["surv"] and not bb[s]["surv"])
            l = sum(1 for s in seeds if bb[s]["surv"] and not vv[s]["surv"])
            stats.setdefault(arm, {})[b] = {
                "gained": g, "lost": l, "net": g - l,
                "net_per_80": (g - l) * 80.0 / len(seeds),
                "alive": sum(vv[s]["surv"] for s in seeds)}
        print(f"band{b} r1 net={stats['r1'][b]['net']:+d} "
              f"r1c net={stats['r1c'][b]['net']:+d} "
              f"(g{stats['r1c'][b]['gained']}/l{stats['r1c'][b]['lost']}) "
              f"[{time.time()-t0:.0f}s]", flush=True)

    pass_b = [b for b in BANDS if stats["r1c"][b]["net_per_80"] >= GATE]
    neg_b = [b for b in BANDS if stats["r1c"][b]["net_per_80"] < -GATE]
    reg_red = all(stats["r1c"][b]["lost"] <= stats["r1"][b]["lost"]
                  for b in ("L", "M"))
    verdict = "S1_r1c_pass" if (len(pass_b) >= 2 and not neg_b and reg_red) \
        else "S1_r1c_fail"
    payload = {"docs": "1640", "prereg": "docs/1640",
               "authorization": "D-2026-11-17-04 item 2",
               "stats": stats, "pass_bands": pass_b, "neg_bands": neg_b,
               "regression_reduced_LM": reg_red, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "coverage from OWN visited positions only; R1c blocks "
                         "wait only when uncovered empty; p_body de-injected; "
                         "Y holdout; grid 0.5 pre-declared"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())