"""Summarize the lifelong carry-over ablation JSONs (server-side helper)."""
import glob
import json
import os

rows = []
for path in sorted(glob.glob("results/curiosity_lifelong_*_ab.json")):
    d = json.load(open(path))
    name = os.path.basename(path)
    parts = name.replace("curiosity_lifelong_", "").replace("_ab.json", "").split("_")
    cond, mode = "_".join(parts[:-1]), parts[-1]
    avg_l = sum(x["learned_survival"] for x in d["by_life"]) / len(d["by_life"])
    avg_f = sum(x["fresh_survival"] for x in d["by_life"]) / len(d["by_life"])
    last = [x for x in d["by_life"] if x["life"] >= 6]
    late_l = sum(x["learned_survival"] for x in last) / len(last)
    late_f = sum(x["fresh_survival"] for x in last) / len(last)
    rows.append((cond, mode, avg_l, avg_f, late_l, late_f, d["n_traj"]))

print(f"{'condition':20s} {'mode':7s} {'avgL':>6s} {'avgF':>6s} {'dl':>6s} "
      f"{'lateL':>6s} {'lateF':>6s} {'dL':>6s}  traj")
for c, m, al, af, ll, lf, n in rows:
    print(f"{c:20s} {m:7s} {al:6.3f} {af:6.3f} {al-af:+6.3f} "
          f"{ll:6.3f} {lf:6.3f} {ll-lf:+6.3f}  {n}")
