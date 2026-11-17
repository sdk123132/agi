import json
import sys
import importlib.util
from pathlib import Path

ROOT = Path(".").resolve()
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "inbox"))

spec = importlib.util.spec_from_file_location("sw", "scripts/d5_sweep_1621.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

d = json.loads(Path("results/d5_sweep_1621.json").read_text(encoding="utf-8"))
R = d["results"]

# 1) are R1only and both@40 literally the same mechanism at high margin?
print("=== R1only vs both@40 vs both@60: per-band identity ===")
a = R["R1only"]["score"]["bands"]
b = R["both@40"]["score"]["bands"]
c = R["both@60"]["score"]["bands"]
same_ab = all(a[k]["net"] == b[k]["net"] for k in a)
print("R1only == both@40 (all six bands):", same_ab)
print("R1only == both@60 (all six bands):",
      all(a[k]["net"] == c[k]["net"] for k in a))
print("dose R1only:", R["R1only"]["score"]["dose"],
      " both@40:", R["both@40"]["score"]["dose"],
      " both@60:", R["both@60"]["score"]["dose"])

# 2) zero-drift recheck on a sample of the winning config
print()
print("=== zero-drift recheck: R1only, first 100 seeds ===")
base = json.loads(Path("inbox/glm_h5_base_20261114.json").read_text(encoding="utf-8"))
seeds = sorted(m.SEEDS)[:100]
rows = [m.run_one(s, 25, True, False) for s in seeds]
cl = sum(1 for r in rows if r["surv"] and not base[str(r["seed"])]["surv"])
rg = sum(1 for r in rows if base[str(r["seed"])]["surv"] and not r["surv"])
print("recomputed net on 100 seeds:", cl - rg, "(closures %d / regressions %d)" % (cl, rg))

# 3) monotonic trend of margin in the both family
print()
print("=== both family: net vs margin (is the trend monotone?) ===")
M = (0, 5, 10, 15, 20, 25, 30, 40, 60)
vals = [R[f"both@{x}"]["score"]["total_net"] for x in M]
print(list(zip(M, vals)))
inc = sum(1 for i in range(1, len(vals)) if vals[i] >= vals[i - 1])
print("non-decreasing steps: %d / %d" % (inc, len(vals) - 1))