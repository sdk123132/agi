"""V0 + smoke for the stride families (docs/130), before the full run."""
import sys
import numpy as np

sys.path.insert(0, ".")
sys.path.insert(0, "src")

from scripts.curiosity_exploration import CuriosityAgent
from viability_agi.environment import ViabilityEnv
from viability_agi.perturbations import transfer_world

H = 300
THETA = {"sweep_cutoff": 0.95, "top_k_frontier": 12,
         "field_ratio_cap": 5.0, "cal_prior_w": 30.0, "forage_est": 0.6}

# families differ only in max_move_distance
base = transfer_world("same_density", 785_000)
short = transfer_world("stride_short", 785_000)
long_ = transfer_world("stride_long", 785_000)
diff = {}
for f in base.__dataclass_fields__:
    a, b, c = getattr(base, f), getattr(short, f), getattr(long_, f)
    if a != b or a != c:
        diff[f] = (a, b, c)
print("differing fields:", diff)

# baseline invariance
z = np.load("results/l2real_exhaustive_reg_same_density.npz")["mat"]
mine = []
for i in range(40):
    cfg = transfer_world("same_density", 720_000 + i)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True, theta=dict(THETA))
    ag.reset()
    ob = env.reset()
    n = 0
    for _ in range(H):
        if not ob.alive:
            break
        act = ag.act(ob)
        r = env.step(act)
        ag.learn_step(act, r.info, r.observation)
        ob = r.observation
        n += 1
    mine.append(n)
print("V0 default bit-identical (40):", z[2640][:40].tolist() == mine)


def episode(kind, seed, prior, cal):
    cfg = transfer_world(kind, seed)
    env = ViabilityEnv(cfg)
    ag = CuriosityAgent(cfg, plan=True, theta=dict(THETA), cal_stride=cal,
                        stride_prior=prior)
    ag.reset()
    ob = env.reset()
    n = 0
    for _ in range(H):
        if not ob.alive:
            break
        act = ag.act(ob)
        r = env.step(act)
        ag.learn_step(act, r.info, r.observation)
        ob = r.observation
        n += 1
    return n, ag.stride


for kind in ("stride_short", "same_density", "stride_long"):
    out = {}
    for arm, prior, cal in (("dflt", 1.0, False), ("oracle", None, False), ("selfcal", 1.0, True)):
        rows = [episode(kind, 785_000 + i, prior, cal) for i in range(12)]
        out[arm] = (np.mean([r[0] >= H for r in rows]), np.mean([r[0] for r in rows]),
                    np.mean([r[1] for r in rows]))
    print(kind, {k: "alive %.2f steps %.0f stride %.2f" % v for k, v in out.items()})
