"""docs/861: render the numbers of the death-race run straight from the JSON.

No number in the result document is typed by hand; this prints the markdown it needs.
usage: python scripts/axisA_death_race_report.py results/axisA_death_race_20261121_v2.json
"""
from __future__ import annotations

import json
import os
import sys


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        "results", "axisA_death_race_20261121_v2.json")
    d = json.load(open(path, encoding="utf-8"))
    print("<!-- generated from", path, "-->")
    print()
    print("| 族 | 臂 | 死亡@50 | mortality@50 | 终局死亡 | 首次进餐中位 | 从未进食 | spawn 均值 |")
    print("|---|---|---|---|---|---|---|---|")
    for fam, e in d["families"].items():
        for arm in ("A", "B"):
            print("| %s | %s | %d/%d | %.4f | %d | %s | %d | %.4f |"
                  % (fam, arm, e["deaths_before_50"][arm], e["lives_per_arm"],
                     e["mortality50"][arm], e["deaths_final"][arm],
                     e["first_meal_median"][arm], e["never_ate"][arm], e["spawn_mean"]))
    print()
    print("| 族 | Δ(A−B) | 95% CI | MDE | 块数 | 正向块 | 剂量 | 触碰命数 | 判词 |")
    print("|---|---|---|---|---|---|---|---|---|")
    for fam, e in d["families"].items():
        s = e["delta"]
        pos = sum(1 for x in s["block_values"] if x > 0)
        print("| %s | %+.4f | [%+.4f, %+.4f] | %.2f | %d | %d/%d | %.4f | %d | %s |"
              % (fam, s["mean"], s["ci95"][0], s["ci95"][1], s["mde"], s["blocks"],
                 pos, s["blocks"], e["dose_rate"], e["lives_touched"], e["judgement"]))
    print()
    dv = d["device"]
    print("G1: A 臂死亡总数 %d，`death_step` 中位 %.1f，通过=%s"
          % (dv["G1_total_deaths_A"], dv["G1_median_death_step_A"], dv["G1_pass"]))
    print("锚点: 带 %d 的 %s 对照臂死亡 %d，预期 %d，通过=%s"
          % (dv["anchor_band"], d["families"].keys().__iter__().__next__(),
             dv["anchor_deaths"], dv["anchor_expected"], dv["anchor_pass"]))
    print("verdict:", d["verdict"], "| lives", d["lives"], "| seconds", d["seconds"])
    for fam, e in d["families"].items():
        print(fam, "block_values:", e["delta"]["block_values"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
