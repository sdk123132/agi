"""docs/1644 -- p_body starvation attribution (find vs eat) + chosen minimal fix.

Step1: run base on B2/C2, record meals/gained/discovered/empty_forage for dead lives.
Step2: activate ONLY the fix matching the attribution (fix_find or fix_eat).
Frozen gate: >=2 bands net >= +1.5/80, none < -1.5/80.
"""
from __future__ import annotations

import json
import math
import statistics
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

OUT = ROOT / "results" / "pbody_attrib_fix_1644.json"
BANDS = {"B2": list(range(7400000, 7400080)),
         "C2": list(range(7450000, 7450080))}
GATE = 1.5
assert HORIZON == 300


def base_agent(cfg):
    return CuriosityAgent(cfg, plan=True, marginal_pricing=True,
                          frontier_pick="cells", sweep_cutoff=0.95,
                          deep_sweep=False, harvest_first=True)


class FixEatAgent(CuriosityAgent):
    """H_eat fix: when standing-forage and room allows a full bite, eat now
    (do not let harvest_first/plan defer it)."""
    def act(self, obs):
        a0 = super().act(obs)
        branch = (self.last_focus or {}).get("branch", "?") \
            if self.last_focus is not None else "?"
        if a0.kind is ActionType.FORAGE and branch == "forage":
            return a0  # already foraging: keep
        # if the layer chose rest/move but a known resource is in bite range and
        # room allows a full meal, eat now instead
        if obs.energy < self.cfg.max_energy:
            for eid, m in self.ents.items():
                if eid in self.depleted or m["rem"] <= 0:
                    continue
                d = math.hypot(obs.position[0] - m["x"], obs.position[1] - m["y"])
                room = self.cfg.max_energy - obs.energy
                if d <= self.reach_value() and room >= min(self.meal, m["rem"]) - 1e-9:
                    self._last_forage_id = eid
                    return Action.forage()
        return a0


class FixFindAgent(CuriosityAgent):
    """H_find fix: empty view => walk toward nearest known-but-never-bitten
    resource; if none, toward nearest uncovered frontier (own history)."""
    def __init__(self, cfg):
        super().__init__(cfg, plan=True, marginal_pricing=True,
                         frontier_pick="cells", sweep_cutoff=0.95,
                         deep_sweep=False, harvest_first=True)
        self._bitten = set()
        self._cov = {(i * 0.5, j * 0.5) for i in range(41) for j in range(41)}
        self._seenpos = set()

    def act(self, obs):
        self._mark(tuple(obs.position))
        a0 = super().act(obs)
        usable = [e for e in obs.visible_resources
                  if (e.remaining_energy or 0) > 0]
        if not usable and a0.kind is not ActionType.MOVE:
            tgt = self._target(obs)
            if tgt is not None:
                return self._move_toward(tuple(obs.position), tgt[0], tgt[1])
        return a0

    def _mark(self, pos):
        k = (round(pos[0], 3), round(pos[1], 3))
        if k in self._seenpos:
            return
        self._seenpos.add(k)
        r = float(self.cfg.sensor_radius)
        self._cov = {c for c in self._cov
                     if math.hypot(c[0] - pos[0], c[1] - pos[1]) > r}

    def _target(self, obs):
        cands = [(m["x"], m["y"]) for eid, m in self.ents.items()
                 if eid not in self._bitten and eid not in self.depleted
                 and m["rem"] > 0]
        if not cands and self._cov:
            cands = [min(self._cov, key=lambda c: math.hypot(
                c[0] - obs.position[0], c[1] - obs.position[1]))]
        if not cands:
            return None
        return min(cands, key=lambda q: math.hypot(
            q[0] - obs.position[0], q[1] - obs.position[1]))

    def learn_step(self, a, info, obs):
        if info.get("consumed_resource_id"):
            self._bitten.add(info["consumed_resource_id"])
        super().learn_step(a, info, obs)


def run_one(seed, arm):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    if arm == "base":
        ag = base_agent(cfg)
    elif arm == "fix_eat":
        ag = FixEatAgent(cfg, plan=True, marginal_pricing=True,
                         frontier_pick="cells", sweep_cutoff=0.95,
                         deep_sweep=False, harvest_first=True)
    else:
        ag = FixFindAgent(cfg)
    ag.reset()
    obs = env.reset()
    meals = gained = empty = moves = 0
    for _ in range(HORIZON):
        if not obs.alive:
            break
        a = ag.act(obs)
        if a.kind is ActionType.MOVE:
            moves += 1
        r = env.step(a)
        g = float(r.info.get("energy_gained", 0.0) or 0.0)
        if a.kind is ActionType.FORAGE:
            if g > 0:
                meals += 1
                gained += g
            else:
                empty += 1
        ag.learn_step(a, r.info, r.observation)
        obs = r.observation
    return {"seed": seed, "surv": int(bool(obs.alive)), "meals": meals,
            "gained": gained, "empty": empty, "moves": moves,
            "discovered": getattr(ag, "discovered", len(getattr(ag, "ents", {})))}


def main():
    if OUT.exists():
        print("refuse to overwrite:", OUT)
        return 1
    t0 = time.time()
    # Step1 attribution on base
    base_rows = {}
    for b, seeds in BANDS.items():
        base_rows[b] = [run_one(s, "base") for s in seeds]
    dead = [r for b in BANDS for r in base_rows[b] if not r["surv"]]
    med_meals = statistics.median(r["meals"] for r in dead)
    med_disc = statistics.median(r["discovered"] for r in dead)
    low_meal = sum(1 for r in dead if r["meals"] <= 1) / len(dead)
    hi_both = sum(1 for r in dead if r["meals"] >= 3 and r["discovered"] >= 3) / len(dead)
    if hi_both > 0.5:
        hypo, fix = "H_eat", "fix_eat"
    elif low_meal > 0.5:
        hypo, fix = "H_find", "fix_find"
    else:
        hypo, fix = "ambiguous", None
    print(f"attribution: dead={len(dead)} med_meals={med_meals} "
          f"med_disc={med_disc} low_meal_frac={low_meal:.2f} "
          f"hi_both_frac={hi_both:.2f} => {hypo}", flush=True)

    stats = {}
    rows = {"base": base_rows}
    if fix:
        rows[fix] = {}
        for b, seeds in BANDS.items():
            rr = [run_one(s, fix) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[fix][b] = rr
            bb = {r["seed"]: r for r in base_rows[b]}
            vv = {r["seed"]: r for r in rr}
            g = sum(1 for s in seeds if vv[s]["surv"] and not bb[s]["surv"])
            l = sum(1 for s in seeds if bb[s]["surv"] and not vv[s]["surv"])
            stats[b] = {"gained": g, "lost": l, "net": g - l,
                        "net_per_80": (g - l) * 80.0 / len(seeds),
                        "base_alive": sum(bb[s]["surv"] for s in seeds),
                        "fix_alive": sum(vv[s]["surv"] for s in seeds)}
            print(f"band{b} base={stats[b]['base_alive']} fix={stats[b]['fix_alive']} "
                  f"net={stats[b]['net']:+d} (g{g}/l{l}) [{time.time()-t0:.0f}s]",
                  flush=True)
        pass_b = [b for b in BANDS if stats[b]["net_per_80"] >= GATE]
        neg_b = [b for b in BANDS if stats[b]["net_per_80"] < -GATE]
        verdict = "S1_fix_pass" if (len(pass_b) >= 2 and not neg_b) else "S1_fix_fail"
    else:
        verdict = "S1_attrib_ambiguous"
    payload = {"docs": "1644", "prereg": "docs/1644",
               "authorization": "owner direct continue",
               "attribution": {"dead": len(dead), "med_meals": med_meals,
                               "med_discovered": med_disc,
                               "low_meal_frac": low_meal, "hi_both_frac": hi_both,
                               "hypothesis": hypo, "fix_chosen": fix},
               "stats": stats, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "p_body de-injected; only the attribution-matched fix "
                         "activated; B2/C2 new bands; no world truth in fixes"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())