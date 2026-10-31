import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
summary = json.loads((ROOT / "results/phase0_baselines/summary.json").read_text(encoding="utf-8"))
cplus = json.loads(
    (ROOT / "results/phase0_planning_reflexcollected/summary.json").read_text(encoding="utf-8")
)["aggregate"]["planning"]
doc = (ROOT / "docs/04_阶段0基线实现与首轮结果.md").read_text(encoding="utf-8")

rows = {}
for line in doc.splitlines():
    if line.startswith("|"):
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        key = cells[0].replace("`", "").replace("*", "").split("（")[0].strip()
        rows[key] = line

aggregate = summary["aggregate"]
problems = []
for name in ("reflex", "qlearning", "planning", "rest", "random"):
    item = aggregate[name]
    line = rows.get(name)
    expected = [f"{item['mean']['steps']:.1f}", f"{item['pstdev']['steps']:.1f}", f"{item['mean']['resources_consumed']:.1f}"]
    if line is None:
        problems.append(f"{name}: no table row found")
        continue
    missing = [value for value in expected if value not in line]
    print(f"{name:10s} steps/sd/food {expected} -> {'OK' if not missing else 'MISSING ' + str(missing)}")
    if missing:
        problems.append(f"{name}: {missing}")

cplus_line = rows.get("planning` + 反射采集（C+，诊断）") or rows.get("+ 反射采集（C+，诊断）")
if cplus_line is None:
    candidates = [line for line in doc.splitlines() if "C+，诊断" in line and line.startswith("|")]
    cplus_line = candidates[0] if candidates else None
expected = [f"{cplus['mean']['steps']:.1f}", f"{cplus['mean']['resources_consumed']:.1f}"]
missing = [value for value in expected if cplus_line is None or value not in cplus_line]
print(f"{'C+':10s} steps/food {expected} -> {'OK' if not missing else 'MISSING ' + str(missing)}")
if missing:
    problems.append(f"C+: {missing}")

print("\nALL CONSISTENT" if not problems else "\nMISMATCH: " + "; ".join(problems))
sys.exit(0 if not problems else 1)
