"""docs/1646 -- replace p_body scheduling with two different algorithms.

ALG_exploit: exploit-first -- while any known non-depleted resource exists, go
eat it (bite if in reach else walk straight to it); explore only when all known
food is depleted.
ALG_goeat: when energy < 50, abandon exploration and head straight to the nearest
known non-depleted resource; else defer to base.
Both use only the agent's own ledger + proprioception. Two NEW bands D2/E2.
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

OUT = ROOT / "results" / "pbody_alg_1646.json"
BANDS = {"D2": list(range(7500000, 7500080)),
         "E2": list(range(7550000, 7550080))}
GATE = 1.5
LOW = 50.0
assert HORIZON == 300


def base_kwargs():
    return dict(plan=True, marginal_pricing=True, frontier_pick="cells",
                sweep_cutoff=0.95, deep_sweep=False, harvest_first=True)


class AlgExploit(CuriosityAgent):
    def act(self, obs):
        a0 = super().act(obs)
        known = [(eid, m) for eid, m in self.ents.items()
                 if eid not in self.depleted and m["rem"] > 0]
        if not known:
            return a0  # nothing known => explore (base)
        # nearest known resource
        eid, m = min(known, key=lambda km: math.hypot(
            obs.position[0] - km[1]["x"], obs.position[1] - km[1]["y"]))
        d = math.hypot(obs.position[0] - m["x"], obs.position[1] - m["y"])
        if d <= self.reach_value():
            self._last_forage_id = eid
            return Action.forage()
        return self._move_toward(tuple(obs.position), m["x"], m["y"])


class AlgGoEat(CuriosityAgent):
    def act(self, obs):
        a0 = super().act(obs)
        if obs.energy >= LOW:
            return a0
        known = [(eid, m) for eid, m in self.ents.items()
                 if eid not in self.depleted and m["rem"] > 0]
        if not known:
            return a0
        eid, m = min(known, key=lambda km: math.hypot(
            obs.position[0] - km[1]["x"], obs.position[1] - km[1]["y"]))
        d = math.hypot(obs.position[0] - m["x"], obs.position[1] - m["y"])
        if d <= self.reach_value():
            self._last_forage_id = eid
            return Action.forage()
        return self._move_toward(tuple(obs.position), m["x"], m["y"])


def run_one(seed, arm):
    cfg = perturbed_world("p_body", seed)
    env = ViabilityEnv(cfg)
    cls = {"base": CuriosityAgent, "exploit": AlgExploit,
           "goeat": AlgGoEat}[arm]
    ag = cls(cfg, **base_kwargs())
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
    rows = {}
    stats = {}
    for b, seeds in BANDS.items():
        rows[b] = {}
        for arm in ("base", "exploit", "goeat"):
            rr = [run_one(s, arm) for s in seeds]
            rr.sort(key=lambda r: r["seed"])
            rows[b][arm] = rr
        bb = {r["seed"]: r for r in rows[b]["base"]}
        for arm in ("exploit", "goeat"):
            vv = {r["seed"]: r for r in rows[b][arm]}
            g = sum(1 for s in seeds if vv[s]["surv"] and not bb[s]["surv"])
            l = sum(1 for s in seeds if bb[s]["surv"] and not vv[s]["surv"])
            stats.setdefault(arm, {})[b] = {
                "gained": g, "lost": l, "net": g - l,
                "net_per_80": (g - l) * 80.0 / len(seeds),
                "alive": sum(vv[s]["surv"] for s in seeds),
                "base_alive": sum(bb[s]["surv"] for s in seeds)}
        print(f"band{b} base={stats['exploit'][b]['base_alive']} "
              f"exploit={stats['exploit'][b]['alive']} "
              f"(net{stats['exploit'][b]['net']:+d}) "
              f"goeat={stats['goeat'][b]['alive']} "
              f"(net{stats['goeat'][b]['net']:+d}) [{time.time()-t0:.0f}s]",
              flush=True)

    def passes(arm):
        pb = [b for b in BANDS if stats[arm][b]["net_per_80"] >= GATE]
        nb = [b for b in BANDS if stats[arm][b]["net_per_80"] < -GATE]
        return len(pb) >= 2 and not nb
    pe, pg = passes("exploit"), passes("goeat")
    verdict = ("S1_both_pass" if pe and pg else
               "S1_one_pass" if pe or pg else "S1_both_fail")
    payload = {"docs": "1646", "prereg": "docs/1646",
               "authorization": "owner direct find-other-algorithm",
               "low_window_frozen": LOW, "stats": stats,
               "exploit_pass": pe, "goeat_pass": pg, "verdict": verdict,
               "elapsed_s": round(time.time() - t0, 1), "rows": rows,
               "limits": "p_body de-injected; own ledger only; D2/E2 new bands; "
                         "thresholds pre-declared not tuned"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("VERDICT:", verdict)
    print("wrote", OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())