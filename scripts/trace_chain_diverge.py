"""Trace every chain decision on seed 915: single vs multi, show when they diverge."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.curiosity_exploration import CuriosityAgent, HORIZON, _PLAN
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import perturbed_world


cfg = perturbed_world("p_body", 915)

# v0.11 (plan + multichain)
_PLAN[0] = True
ag = CuriosityAgent(cfg, plan=True)
ag.reset()
env = ViabilityEnv(cfg)
obs = env.reset()

prev_step = 0
for _ in range(HORIZON):
    if not obs.alive:
        print(f"DEAD at t={obs.step}")
        break
    t = obs.step
    pos = obs.position
    energy = obs.energy

    # Before acting: compute both chains
    single = ag._harvest_chain(pos, energy)
    multi = ag._search_best_chain(pos, energy)

    # Only print when they give DIFFERENT first targets
    if single[1] != multi[1] and (t <= 50 or t % 20 == 0):
        print(f"t={t:3d} E={energy:5.1f} known={len(ag.ents):2d} "
              f"single_first={single[1]} single_steps={single[2]} "
              f"multi_first={multi[1]} multi_steps={multi[2]}")

    a = ag.act(obs)
    r = env.step(a)
    ag.learn_step(a, r.info, r.observation)
    obs = r.observation

print(f"\nv0.11 total: steps={obs.step} alive={obs.alive}")
print(f"census: {dict(ag.census)}")

# Now run v0.10 (same but with _search_best_chain replaced by _harvest_chain)
print("\n=== v0.10 (plan but single chain) ===")
_PLAN[0] = True
class v010Agent(CuriosityAgent):
    def act(self, obs):
        # Temporarily force _search_best_chain to return single chain
        real_search = self._search_best_chain
        def fake_search(pos, energy, max_hops=8):
            return self._harvest_chain(pos, energy, max_hops)
        self._search_best_chain = fake_search
        result = super().act(obs)
        self._search_best_chain = real_search
        return result

ag2 = v010Agent(cfg, plan=True)
ag2.reset()
env2 = ViabilityEnv(cfg)
obs2 = env2.reset()

for _ in range(HORIZON):
    if not obs2.alive:
        print(f"DEAD at t={obs2.step}")
        break
    a = ag2.act(obs2)
    r = env2.step(a)
    ag2.learn_step(a, r.info, r.observation)
    obs2 = r.observation

print(f"v0.10 total: steps={obs2.step} alive={obs2.alive}")
print(f"census: {dict(ag2.census)}")
