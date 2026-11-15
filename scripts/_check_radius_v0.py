"""V0 execution-validity check for docs/127 (run BEFORE the full experiment)."""
import sys
import numpy as np

sys.path.insert(0, ".")
sys.path.insert(0, "src")

from viability_agi.perturbations import transfer_world
import scripts.l2real_radius as R

# 1) the three families differ ONLY in interaction_radius
base = transfer_world("same_density", 720000)
tight = transfer_world("reach_tight", 720000)
wide = transfer_world("reach_wide", 720000)
fields = [f for f in base.__dataclass_fields__] if hasattr(base, "__dataclass_fields__") else []
diffs = {}
for f in fields:
    a, b, c = getattr(base, f), getattr(tight, f), getattr(wide, f)
    if a != b or a != c:
        diffs[f] = (a, b, c)
print("fields differing across families:", {k: v for k, v in diffs.items()})
print("radii:", base.interaction_radius, tight.interaction_radius, wide.interaction_radius)

# 2) the dflt arm on same_density must reproduce docs/125's npz baseline row
z = np.load("results/l2real_exhaustive_reg_same_density.npz")["mat"]
ref = z[2640][:60].tolist()
mine = [R.run_episode(("dflt", "same_density", 720000 + i))[0] for i in range(60)]
print("V0 dflt == npz default row (60 worlds):", ref == mine)

# 3) smoke the new families with all three arms
for kind, _ in R.FAMILIES:
    row = []
    for arm in ("dflt", "oracle_cfg", "selfcal"):
        r = [R.run_episode((arm, kind, 720000 + i)) for i in range(12)]
        row.append("%s alive=%.2f reach=%.2f" % (arm, np.mean([x[0] >= 300 for x in r]),
                                                 np.mean([x[1] for x in r])))
    print(kind, " | ".join(row))
