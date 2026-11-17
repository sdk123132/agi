import sys, json, math, types
from pathlib import Path
ROOT = Path(".").resolve()
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "inbox"))
import importlib.util
spec = importlib.util.spec_from_file_location("g", "scripts/d5_r1g_1632.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
from scripts.curiosity_exploration import CuriosityAgent
from viability_agi.environment import ViabilityEnv, ActionType
from viability_agi.perturbations import perturbed_world

prev = json.load(open("results/d5_r1only_repro_1626.json", encoding="utf-8"))
for band in ("L", "M"):
    bb = {r["seed"]: r for r in prev["rows"][band]["base"]}
    vv = {r["seed"]: r for r in prev["rows"][band]["R1only"]}
    reg = [s for s in bb if bb[s]["surv"] and not vv[s]["surv"]]
    print("== band", band, "regressed:", reg)
    for s in reg[:2]:
        cfg = perturbed_world("p_body", s)
        env = ViabilityEnv(cfg); ag = m.R1GAgent(cfg, mode="r1g"); ag.reset()
        obs = env.reset(); events = []

        def act_dbg(self, o):
            a0 = CuriosityAgent.act(self, o)
            branch = (self.last_focus or {}).get("branch", "?") \
                if self.last_focus is not None else "?"
            if a0.kind is ActionType.FORAGE and branch == "forage":
                eid = (self.last_focus or {}).get("target_id")
                mm = self.ents.get(eid) if eid is not None else None
                if mm is not None:
                    room = float(self.cfg.max_energy) - float(o.energy)
                    rem = self._rem_of(mm); need = min(self.meal, rem)
                    gain = min(rem, self.meal, room)
                    if gain < need - 1e-9:
                        passive = max(float(self.cfg.passive_energy_cost), 1e-9)
                        k = math.ceil(max(0.0, need - room) / passive)
                        proj = float(o.energy) - k * passive
                        events.append((o.step, round(o.energy, 1), round(need, 1),
                                       round(room, 1), k, round(proj, 1)))
            return a0
        ag.act = types.MethodType(act_dbg, ag)
        for _ in range(300):
            if not obs.alive:
                break
            a = ag.act(obs); r = env.step(a)
            ag.learn_step(a, r.info, r.observation); obs = r.observation
        print(" seed", s, "blocks(step,E,need,room,k,proj):")
        for e in events[:10]:
            print("   ", e)
        if events:
            print("   n_blocks", len(events), "min_proj", min(e[5] for e in events),
                  "max_k", max(e[4] for e in events))