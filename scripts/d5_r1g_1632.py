"""docs/1632 -- D5 continuation: regression attribution + mechanism-derived
survivable-wait guard R1g, three bands (L/M repair targets + R holdout).

R1g: the R1 batch-bite wait is only allowed when waiting is survivable:
    need   = min(meal, rem)
    room   = max_energy - energy
    k_wait = ceil((need - room)/passive)
    allow  = energy - k_wait*passive > margin   (margin=10.0, V-A prior, NOT tuned)
All inputs proprioceptive / own ledger. No world truth.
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

OUT = ROOT / "results" / "d5_r1g_1632.json"
BANDS = {"L": list(range(6600000, 6600080)),
         "M": list(range(6650000, 6650080)),
         "R": list(range(6900000, 6900080))}
GATE = 1.5
GUARD_MARGIN = 10.0
assert HORIZON == 300


class R1GAgent(H5Agent, CuriosityAgent):
    def __init__(self, cfg, mode="r1"):
        super().__init__(cfg, plan=True, marginal_pricing=True,
                         frontier_pick="cells", sweep_cutoff=0.95,
                         deep_sweep=False, harvest_first=True)
        self._h5_init(mode="u2", margin=MARGIN_DEFAULT)
        self.r1_mode = mode          # "r1" plain, "r1g" guarded

    def reset(self):
        super().reset()
        self._h5_counters_reset()

    def _move_toward(self, pos, tx, ty):
        a = self._h5_move_toward(pos, tx, ty)
        return a if a is not None else super()._move_toward(pos, tx, ty)

    def act(self, obs):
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
                    if self.r1_mode == "r1g":
                        passive = max(float(self.cfg.passive_energy_cost), 1e-9)
                        k_wait = math.ceil(max(0.0, need - room) / passive)
                        proj = float(obs.energy) - k_wait * passive
                        if proj <= GUARD_MARGIN:
                            return a0     # waiting would starve: take the nibble
                    self.h5_r1_blocks += 1
                    self._last_forage_id = None
                    self.intended = 0.0
                    return Action.rest()
            return a0
        # R3 always off in both arms
        return a0


def run_one(seed, arm):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    if arm == "base":
        ag = CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                            frontier_pick="cells", sweep_cutoff=0.95,
                            deep_sweep=False, harvest_first=True)
    else:
        ag = R1GAgent(cfg, mode=arm)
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
            "end_energy": obs.energy, "integrity": obs.integrity,
            "r1_blocks": getattr(ag, "h5_r1_blocks", 0)}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    # --- Step1 attribution from 1629 product ---
    prev = json.loads((ROOT / "results" / "d5_r1only_repro_1626.json")
                      .read_text(encoding="utf-8"))
    attr = {}
    for b in ("L", "M"):
        bb = {r["seed"]: r for r in prev["rows"][b]["base"]}
        vv = {r["seed"]: r for r in prev["rows"][b]["R1only"]}
        reg = [s for s in bb if bb[s]["surv"] and not vv[s]["surv"]]
        gai = [s for s in bb if vv[s]["surv"] and not bb[s]["surv"]]
        def prof(ss):
            if not ss:
                return {"n": 0}
            starve = sum(1 for s in ss if vv[s]["end_energy"] <= 0.0)
            blocked = sum(1 for s in ss if vv[s]["r1_blocks"] > 0)
            return {"n": len(ss), "starved": starve, "blocked": blocked}
        attr[b] = {"regressed": prof(reg), "gained": prof(gai)}
    print("attribution:", json.dumps(attr), flush=True)

    t0 = time.time()
    rows = {}
    stats = {}
    for b, seeds in BANDS.items():
        rows[b] = {}
        for arm in ("base", "r1", "r1g"):
            rr = [run_one(s, arm) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
        bb = {r["seed"]: r for r in rows[b]["base"]}
        for arm in ("r1", "r1g"):
            vv = {r["seed"]: r for r in rows[b][arm]}
            g = sum(1 for s in seeds if vv[s]["surv"] and not bb[s]["surv"])
            l = sum(1 for s in seeds if bb[s]["surv"] and not vv[s]["surv"])
            stats.setdefault(arm, {})[b] = {
                "gained": g, "lost": l, "net": g - l,
                "net_per_80": (g - l) * 80.0 / len(seeds),
                "alive": sum(vv[s]["surv"] for s in seeds),
                "base_alive": sum(bb[s]["surv"] for s in seeds)}
        print(f"band{b} base={stats['r1'][b]['base_alive']} "
              f"r1 net={stats['r1'][b]['net']:+d} "
              f"r1g net={stats['r1g'][b]['net']:+d} "
              f"(g{stats['r1g'][b]['gained']}/l{stats['r1g'][b]['lost']}) "
              f"[{time.time()-t0:.0f}s]", flush=True)

    pass_b = [b for b in BANDS if stats["r1g"][b]["net_per_80"] >= GATE]
    neg_b = [b for b in BANDS if stats["r1g"][b]["net_per_80"] < -GATE]
    reg_reduced = all(stats["r1g"][b]["lost"] <= stats["r1"][b]["lost"]
                      for b in ("L", "M"))
    # attribution support: regressed starved&blocked share > gained share
    support = False
    for b in ("L", "M"):
        r_, g_ = attr[b]["regressed"], attr[b]["gained"]
        if r_.get("n", 0) and g_.get("n", 0):
            rs = (r_["starved"] + r_["blocked"]) / (2 * r_["n"])
            gs = (g_["starved"] + g_["blocked"]) / (2 * g_["n"])
            support = support or rs > gs
    if not support:
        verdict = "S1_attribution_weak"
    elif len(pass_b) >= 2 and not neg_b and reg_reduced:
        verdict = "S1_r1g_pass"
    else:
        verdict = "S1_r1g_fail"

    payload = {"docs": "1632", "prereg": "docs/1632",
               "authorization": "owner direct d5-continue",
               "guard_margin_frozen": GUARD_MARGIN,
               "attribution": attr, "attribution_supports": support,
               "stats": stats, "pass_bands": pass_b, "neg_bands": neg_b,
               "regression_reduced_LM": reg_reduced, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "margin=10 taken from V-A prior, NOT tuned on L/M; "
                         "R is holdout; attribution is observational not causal; "
                         "p_body device, de-injected"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())