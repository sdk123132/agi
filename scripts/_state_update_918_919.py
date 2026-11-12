"""One-shot state update for the 918-919 round."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "919",
    "band_cursor": "轴A 新增 **2184000–2184399**（919 资源管理/空间账）；其余段见下（2183000 见 917）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "920 收割时点：每命第 1 相（0–100 步）摄入占全程份额，并检验它是否预测存活（分位对比 + 配对差）；成立 → 杠杆是早期收割优先级；不成立 → 100 步内可达上限本身不够，问题交回世界（衰减幅度/相长）。带 2185000",
    "last_axisA": "docs/918–919（`not_stranding`：d3 **0.84–1.55** < d1 5.5–6.2；但世界到第 3 相只剩 **38.9–50 / 600**，第 3 相摄入仅 0–10.6% → 瓶颈是**衰减前没吃完**，不是空间够不着）",
    "last_blocks": "1200 命（3 族 × 400 seed × 1 臂，带 2184000，7.1 s）+ 锚点 200 命",
    "last_mde": "不适用（空间账按 Δd 中位阈值判：≥5 自我困死 / <2 否证）",
    "last_verdict_word": "not_stranding（三族 Δd 全负：−4.21/−4.50/−3.26；世界能量 600→213→50）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "901：早死救援 26.9pp 只换 1.25pp 存活；903：多数命死于后段断粮；"
    "S2=装置已建且已标定（871/874–875）；901：C1 只在存活轴；905：300 步不是地板、"
    "衰减毁掉 37.5–43.1%、死命留 4.3–25.2%；907：病因分族；909：缺口 1–2 步 / ≥3 步；"
    "911/913/917：三条手写补油规则全负（917 剂量-反应单调 → `action_refuted`）；"
    "915：门在死前 10–21 步关；"
    "**919：`not_stranding`——第 3 相起点离粮仅 0.84–1.55（比开局近），"
    "但世界只剩 38.9–50/600、第 3 相摄入 0–10.6% → 瓶颈是「衰减前没吃完」，不是空间**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（918–919，轴A）要点

- **检验「自我困死」**：第 3 相开始时离最近有能量资源多远？→ **0.84–1.55**，比开局（5.5–6.2）**更近**。
  `Δd` 三族全负（−4.21/−4.50/−3.26）→ 判决 **`not_stranding`**，假设被否证。
- **但世界已经空了**：剩余能量 600 → **213** → **50 / 38.9**（第 3 相只剩 6%–8%）；
  第 3 相摄入只占全程 **0–10.6%**。它不是不吃，是**没什么可吃**。
- **把账拼起来**：全程摄入 330、所需 355 → 差 ~25；而**衰减销毁了 256**。
  缺的那 25，正是**第一相没抢在衰减前吃掉的部分**。
- **这解释了 911/913/917 为什么全败**：它们在只剩 6%–8% 能量的相里调度动作，注定无用。
- **三次修正后的瓶颈位置**：不是死前几步、不是空间够不着，是**时间轴上的早期收割**。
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
