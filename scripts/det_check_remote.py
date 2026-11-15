"""Determinism check: run 3 clean seeds with the curiosity agent and print
per-seed steps for comparison against the local x86 run. Server-side helper."""
import json
import subprocess
import sys

subprocess.run([sys.executable, "scripts/curiosity_exploration.py", "--mode",
                "smoke", "--conditions", "clean", "--arms", "curiosity",
                "--n-seeds", "3", "--tag", "det_check"], check=True)
d = json.load(open("results/curiosity_exploration_det_check.json"))
rows = [(r["seed"], r["steps"], r["survived"])
        for r in d["results"]["clean"]["curiosity"]["per_seed"]]
print("PER_SEED", rows)
