"""One-shot state update for the 904-905 round (field replacement, no header retype)."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "905",
    "band_cursor": "轴A 新增 **2177000–2177399**（905 能量账）；其余段见下（2176000 见 903、2175000 见 901）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "906 死时离「仍有能量的资源」有多远、那资源整条命里是否被看见过（三档：never_saw / saw_did_not_go / ran_out_en_route）；带 2178000",
    "last_axisA": "docs/904–905（能量账：300 步**不是**地板——`floor_not_binding` 三族，地板只解释 0–0.8% 的死；衰减毁掉 37.5–43.1% 能量；死命留 4.3–25.2%）",
    "last_blocks": "1200 命（3 族 × 400 seed × 1 臂，带 2177000，8.6 s）+ 锚点 200 命",
    "last_mde": "不适用（地板判定为占比阈值：≥0.50 才判 floor_infeasible）",
    "last_verdict_word": "floor_not_binding（三族；恒等式残差 0.00e+00、锚点 36/36）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "**901：早死救援 26.9pp 只换 1.25pp 存活**；**903：多数命死于后段断粮（晚死占 63–81%，"
    "断粮中位 44–49 步）**；S2=装置已建且已标定（871/874–875）；**901：C1 只在存活轴起作用**；"
    "**905：300 步不是世界地板（floor_not_binding，地板仅解释 0–0.8% 的死），"
    "可用约 650 vs 所需 342–427；衰减毁掉 37.5–43.1% 的能量；死命把 4.3–25.2% 留在场上"
    "（sparse_8 最多）→ 约束在「拿到」，不在「有没有」**；S3=未动；"
    "S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（904–905，轴A）要点

- **把 903 的怀疑变成可判的账**：逐命记「吃到 / 被衰减毁掉 / 留在场上」，
  恒等式 `intake+decayed+left == 600` 在 500 条命上**残差 0.00e+00**（G2 先过，再谈结论）。
- **判决 `floor_not_binding`（三族）**：地板只解释 **0.83% / 0.00% / 0.58%** 的死。
  从任一条命看，世界曾持有约 **650** 能量，300 步在实测移动率下只需 **342–427**。
  → **903 §4 记的「300 步可能不可行」被否证**。
- **两个新事实**：① 两次 ×0.5 衰减**毁掉 37.5%–43.1%** 的世界能量（225–259/600）——
  非平稳本身就是一笔重税；② 死命把能量留在场上：中位 **8.3% / 4.3% / 25.2%**，
  sparse_8（视野 2.5、存活 0.14）留得最多 → 可达性是它的瓶颈。
- **幸存者收支自洽**：`50+intake ≥ required` 在 160/160、195/195、56/56 全成立，
  富余中位 60–69。
- **读法陷阱已写进文档**：幸存者摄入中位 340 与所需中位 355 **不能相减**（不同子集），
  自洽只能逐命做。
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
