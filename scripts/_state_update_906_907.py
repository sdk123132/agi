"""One-shot state update for the 906-907 round."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "907",
    "band_cursor": "轴A 新增 **2178000–2178399**（907 死因归因）；其余段见下（2177000 见 905、2176000 见 903）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "908 只量 `in_sight_at_death` 那一格的最后一步账：死时到交互半径的剩余距离 vs 当时还能走几步；≤2 步占多数 → `one_step_short`，否则 `misjudged_range`；带 2179000",
    "last_axisA": "docs/906–907（死因归因：sparse_8 `perception_limited` 65.7% never_saw；短族 `mixed`——saw_but_far 38–43%、in_sight_at_death 27–38%）",
    "last_blocks": "1200 命（3 族 × 400 seed × 1 臂，带 2178000，8.3 s）+ 锚点 200 命",
    "last_mde": "不适用（分类占比；预注册阈值 0.50 才给单因词）",
    "last_verdict_word": "family_split_mixed_no_dominant_perception_limited（sparse_8 单因；短族不给总词）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "901：早死救援 26.9pp 只换 1.25pp 存活；903：多数命死于后段断粮（晚死 63–81%）；"
    "S2=装置已建且已标定（871/874–875）；901：C1 只在存活轴；905：300 步**不是**地板"
    "（地板仅解释 0–0.8%）、衰减毁掉 37.5–43.1%、死命留 4.3–25.2% 在场；"
    "**907：病因分族不统一——sparse_8 `perception_limited`（never_saw 65.7%），"
    "short5/6 `mixed`（saw_but_far 38–43%、in_sight_at_death 27–38%，即三分之一死在食物旁边）**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（906–907，轴A）要点

- **把「没吃到」拆成三种病因，并证明它们不跨族统一**（这是本轮真正的结论）：
  `never_saw` / `in_sight_at_death` / `saw_but_far` / `nothing_left`，有序互斥规则 + 覆盖校验。
- **sparse_8 单因**：`perception_limited`，never_saw **65.7%**，死时到最近有能量资源中位 **4.99** vs 视野 **2.5**
  → 与 524 的半径拐点（4.0 近零、6.0 跳 +0.13）是同一件事。
- **短族不给单因**：`mixed_no_dominant`。最大类 `saw_but_far` 38–43%，
  第二类 **`in_sight_at_death` 27–38%**——**三分之一的命死在食物还在视野里的距离上**（能量必为 0）。
- **判决 `family_split_…`**：按预注册，无两类以上同词就不给总词。**不写「感知是瓶颈」**——
  只有 sparse_8 一族、且是「最近资源」口径。
- **连带否掉一个做法**：既然病因分族不同，「一个旋钮修所有族」不成立——这也给 892/893 的堆叠饱和
  补了一个机理解释（堆的是同一个病因的药）。
- **下一格最值钱**：`in_sight_at_death` 占短族 27–38%，量「差几步」就能判它是差一步饿死还是距离判断错。
"""


def main() -> int:
    text = io.open(PATH, encoding="utf-8").read()
    out, seen = [], set()
    for ln in text.split("\n"):
        m = re.match(r"^([A-Za-z_]+):(.*)$", ln)
        if m and m.group(1) in FIELDS:
            out.append(f"{m.group(1)}: {FIELDS[m.group(1)]}")
            seen.add(m.group(1))
        elif ln.startswith("step_cursor:"):
            out.append(STEP)
            seen.add("step_cursor")
        else:
            out.append(ln)
    missing = (set(FIELDS) | {"step_cursor"}) - seen
    if missing:
        print("REFUSING: missing fields", sorted(missing))
        return 2
    body = "\n".join(out)
    idx = body.find("\n## 本轮")
    if idx < 0:
        print("REFUSING: no round section")
        return 2
    io.open(PATH, "w", encoding="utf-8", newline="\n").write(
        body[:idx + 1] + SECTION + "\n" + body[idx + 1:])
    new = io.open(PATH, encoding="utf-8").read()
    print("updated", len(seen), "fields")
    print(re.search(r"docs_cursor: .*", new).group(0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
