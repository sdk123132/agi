"""One-shot state update for the 912-913 round."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "913",
    "band_cursor": "轴A 新增 **2181000–2181399**（913 记忆回访三臂）；其余段见下（2180000 见 911）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "914 点不可逆点：对每条死命从死亡倒推「最后一个仍可救的步」（能量 ≥ 走到最近有能量资源 + 1 次 forage 的开销），报它距终点与距首餐的步数；若普遍远早于死亡 → 911/913 的失败是设计必然，杠杆在更上游；带 2182000",
    "last_axisA": "docs/912–913（记忆回访：M−A **−0.037/−0.025/−0.015** 三族 CI 全负，M−V short5 −0.030；`memory_no_edge`；**低油时走(2.5/步)被等(1.0/步)支配**）",
    "last_blocks": "3600 命（3 族 × 400 seed × 3 臂，带 2181000，18.4 s）+ 锚点 200 命",
    "last_mde": "0.05（存活）；伤害条款 = 早死升幅 ≥0.05 且 CI 排 0（本轮三族均未触发）",
    "last_verdict_word": "memory_no_edge（登记词）+ 实测 M−A 三族显著为负（存活 −1.5~−3.7pp）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "901：早死救援 26.9pp 只换 1.25pp 存活；903：多数命死于后段断粮；"
    "S2=装置已建且已标定（871/874–875）；901：C1 只在存活轴；905：300 步不是地板、"
    "衰减毁掉 37.5–43.1%、死命留 4.3–25.2%；907：病因分族（sparse_8 看不见 65.7%，短族看见到不了）；"
    "909：缺口 1–2 步（sparse_8）/ ≥3 步（短族）；911：低油朝可见走→零收益、T=7.5 有害；"
    "**913：低油朝记忆点走→更差（M−A 三族显著为负）→ 两条「补油」路线全关；"
    "共同机制：低油时走 2.5/步 被等 1.0/步 支配，真杠杆在更上游**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（912–913，轴A）要点

- **只换一件事**：把「朝看得见的走」换成「朝记住的位置走」（同一阈值 T=5、同一装置、同一带，
  可见臂同带并跑作配对）。**M 臂剂量 39%–49%**——它确实在「什么都看不见」时提供了目标，不是没生效。
- **结果更差**：`M−A` 三族 **−0.037 / −0.025 / −0.015，CI 全在 0 以下**；short5 上 `M−V` 也显著为负
  （−0.030 [−0.0525,−0.01]）。判决词按预注册记 **`memory_no_edge`**，
  但**词表里没有「伤存活」这一档**（伤害条款只管早死率），所以这条必须在文档里明写。
- **两轮合起来是一个更一般的结论**：911（朝可见）与 913（朝记忆）**都失败且都伴随更大剂量**，
  共同点不是朝哪走，是**走**本身——低油时走 2.5/步，等只 1.0/步，**走被等支配**。
- **909 的账为什么不能直接当杠杆**：它按移动步折算出「差 1–2 步」，天然把「走」当可行补法。
- **907 的「缺记性」假设被否证**（至少以这种用法）；sparse_8 的预先预测（记忆应无增量）也成立。
- **下一件**：点不可逆点——若大多数命在远早于死亡时就已无救，那么这两轮的失败是**设计必然**，
  真杠杆在更上游。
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
