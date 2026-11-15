"""docs/1379 follow-up: per-band stability + zero-drift check."""
import json
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parents[1]
j = json.loads((R / "results" / "d5_offline_gate_1379.json").read_text(encoding="utf-8"))

print("--- per-band u2 net ---")
for b, v in j["per_band_u2_net"].items():
    print("  %-22s n=%3d clo=%3d reg=%3d net=%+3d base_surv=%3d arm_surv=%3d"
          % (b, v["n"], v["closures"], v["regressions"], v["net"],
             v["base_surv"], v["arm_surv"]))
nets = [v["net"] for v in j["per_band_u2_net"].values()]
print("band nets", nets, "| positive", sum(1 for x in nets if x > 0), "of", len(nets))
print("upper bound", round(j["deployable_optimistic_upper_bound_800"], 3),
      "gate", j["gate_scaled_800"])

src = (R / "scripts" / "d5_offline_gate_probe.py").read_text(encoding="utf-8")
src = src.replace("d5_offline_gate_1379.json", "d5_offline_gate_1379_rerun.json")
tmp = R / "scripts" / "_d5_rerun_tmp.py"
tmp.write_text(src, encoding="utf-8")
p = subprocess.run([str(R / ".venv" / "Scripts" / "python.exe"), str(tmp)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
a = json.loads((R / "results" / "d5_offline_gate_1379.json").read_text(encoding="utf-8"))
b = json.loads((R / "results" / "d5_offline_gate_1379_rerun.json").read_text(encoding="utf-8"))
print("rerun exit", p.returncode, "ZERO_DRIFT", a == b)