"""One-shot state update for the 908-909 round."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "909",
    "band_cursor": "轴A 新增 **2179000–2179399**（909 最后一里路）；其余段见下（2178000 见 907、2177000 见 905）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "910 低油承诺规则：`if energy ≤ T and 视野内有资源: 朝它走一步`，T=0（基线）/5/7.5 三臂，非 oracle；预注册判「sparse_8 的 in_sight 死（97.2% 差 ≤2 步）应大量转活，短族（差 ≥3 步）转活更少」，分族差异本身是判据；带 2180000",
    "last_axisA": "docs/908–909（最后一里路：`could_have_reached` 三族 **0%/0%/2.8%**；sparse_8 **97.2% 差 1–2 步**、短族 **55% 差 ≥3 步** → `family_split_far_short_one_step_short`）",
    "last_blocks": "1200 命（3 族 × 400 seed × 1 臂，带 2179000，7.4 s）+ 锚点 200 命",
    "last_mde": "不适用（分类占比；子集 ≥30 条才判该族）",
    "last_verdict_word": "family_split_far_short_one_step_short（无「够得着没去」；缺口 = 1–2 步 / ≥3 步）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "901：早死救援 26.9pp 只换 1.25pp 存活；903：多数命死于后段断粮（晚死 63–81%）；"
    "S2=装置已建且已标定（871/874–875）；901：C1 只在存活轴；905：300 步**不是**地板、"
    "衰减毁掉 37.5–43.1%、死命留 4.3–25.2%；907：病因分族（sparse_8 看不见 65.7%，"
    "短族看见到不了 38–43% + 死在食物旁 27–38%）；**909：`could_have_reached` 三族 0/0/2.8%"
    "——不是决策问题；缺口可量化：sparse_8 差 1–2 步（97.2%）、短族差 ≥3 步（55%）**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（908–909，轴A）要点

- **907 留的那个问题有答案了**：`in_sight_at_death` 那批命，`could_have_reached` 在三族是
  **0% / 0% / 2.8%**（合计约 1 条）→ **不是「看见了不去」，是走不过去**。
- **缺口可量化、且分族不同**：sparse_8 **97.2% 只差 1–2 步**（中位 2，约 5 点能量）；
  短族 **55% 差 ≥3 步**（中位 3，≥7.5 点）。「死在食物旁边」不是一件事。
- **判决 `family_split_far_short_one_step_short`**：按预注册，族间不同词不给总词。
- **这条线第一次给出可写成策略改动的读数**（一个 5–7.5 点的能量缺口），前面几轮都是「某类占比」。
- 四轮拼起来：903 后段断粮 → 905 不是地板 → 907 分族病因 → **909 差一两步的油**。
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
