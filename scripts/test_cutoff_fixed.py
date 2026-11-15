"""Test sweep cutoff FIXED (apply AFTER _perceive refills frontier)."""
import sys, math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world


class FixedSweepCutoff(CuriosityAgent):
    """Cut off frontier sweep AFTER _perceive has refilled it."""

    def __init__(self, cfg, carry=None, plan=True, sweep_cutoff=1.0):
        super().__init__(cfg, carry=carry, plan=plan)
        self.sweep_cutoff = sweep_cutoff
        self.n_resources = len(cfg.resources)

    def act(self, obs):
        self._perceive(obs)
        self._update_blocked(obs)
        pos, energy = obs.position, obs.energy

        # --- COPIED from CuriosityAgent.act, but with cutoff guard ---
        # 1) flee
        if obs.integrity <= 24.0:
            threat = None
            for h in obs.visible_hazards:
                m = self.hazs.get(h.entity_id)
                hx, hy = (m["x"], m["y"]) if m else (h.x, h.y)
                d = math.hypot(pos[0] - hx, pos[1] - hy)
                if d <= self.inter + self.stride and (threat is None or d < threat[0]):
                    threat = (d, hx, hy)
            if threat is not None:
                self.census["flee"] += 1
                return self._flee(pos, (threat[1], threat[2]))

        # 2) forage
        best = None
        for e in obs.visible_resources:
            m = self.ents.get(e.entity_id)
            if m is None: continue
            d = math.hypot(pos[0] - m["x"], pos[1] - m["y"])
            gain = min(m["rem"], self.meal, self.cfg.max_energy - energy)
            if d <= 0.6 and gain >= 0.1 and (best is None or d < best[0]):
                best = (d, e.entity_id)
        if best is not None:
            self.intended = 0.0
            self._last_forage_id = best[1]
            self.census["forage"] += 1
            from viability_agi.environment import Action
            return Action.forage()

        # 3+4 chain
        chain_value, chain_first, chain_steps, chain_end = self._harvest_chain(pos, energy)
        front_value, front_target = 0.0, None

        # --- CUTOFF GUARD: don't sweep if discovered >= threshold ---
        sweep_ratio = self.discovered / max(1, self.n_resources)
        allow_sweep = sweep_ratio < self.sweep_cutoff

        if allow_sweep and self.frontier and self.rho_hat() > 0:
            # same frontier scoring as original act()
            from scripts.curiosity_exploration import TOP_K_FRONTIER, GRID_N
            nearest = sorted(
                self.frontier,
                key=lambda c: math.hypot(c[0] + 0.5 - pos[0], c[1] + 0.5 - pos[1]),
            )[:TOP_K_FRONTIER]
            r = self.sensor_r
            for (i, j) in nearest:
                cx, cy = i + 0.5, j + 0.5
                d = math.hypot(cx - pos[0], cy - pos[1])
                steps = math.ceil(d / self.stride)
                new_cells = sum(
                    1 for ii in range(max(0, int(cx - r)), min(GRID_N - 1, int(cx + r)) + 1)
                    for jj in range(max(0, int(cy - r)), min(GRID_N - 1, int(cy + r)) + 1)
                    if (ii, jj) not in self.obs_cells
                    and math.hypot(ii + 0.5 - cx, jj + 0.5 - cy) <= r
                )
                value = new_cells * self.rho_hat() * self.meal - steps * self.step_cost
                if value > front_value and steps * self.step_cost < energy - 0.5:
                    front_value, front_target = value, (cx, cy)

        # calibration & planning — delegate to original act logic via base after
        # patching frontier to empty to skip sweep
        self.frontier.clear() if not allow_sweep else None
        # Use parent plan logic via hack: call parent with frontier zeroed
        if not allow_sweep:
            saved = self.frontier
            self.frontier = type(saved)()  # empty
            result = super().act(obs)
            self.frontier = saved
            return result

        return super().act(obs)


def eval_agent(agent_cls, cond, n_seeds=80, cutoff=1.0):
    surv = 0
    band = range(900, 980) if cond == "p_body" else (
        range(0, 80) if cond == "clean" else range(600, 680)
    )
    for s in band:
        cfg = perturbed_world(cond, s)
        env = ViabilityEnv(cfg)
        ag = agent_cls(cfg, plan=True, sweep_cutoff=cutoff)
        ag.reset()
        obs = env.reset()
        for _ in range(HORIZON):
            if not obs.alive: break
            a = ag.act(obs)
            r = env.step(a)
            ag.learn_step(a, r.info, r.observation)
            obs = r.observation
        if obs.alive: surv += 1
    return surv / n_seeds


_PLAN[0] = True
print("=== p_body with FIXED sweep cutoff ===")
for cutoff in [0.7, 0.8, 0.9, 0.95]:
    sr = eval_agent(FixedSweepCutoff, "p_body", cutoff=cutoff)
    print(f"  cutoff={cutoff}: surv={sr:.3f}")
print(f"  baseline: surv=0.013")
