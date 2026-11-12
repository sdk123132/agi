"""One-shot state update for the 902-903 round.

Field-by-field replacement instead of rewriting the whole header: the band lists are long and
retyping them is how a cursor line silently loses a segment.
"""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "last_run": "2026-11-12（本机时钟；与并行会话的时钟分歧见 870）",
    "docs_cursor": "903",
    "band_cursor": "轴A 新增 **2176000–2176399**（903 存活瓶颈）；其余段见下（2175000–2175399 见 901）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "904 逐命能量账：记总摄入 / 总支出（被动+移动）/ 分相摄入，判「300 步存活在完美觅食下是否可行」（算术地板）与「后段找不到 vs 不肯走」；带 2177000",
    "last_axisA": "docs/902–903（存活瓶颈：>50 步死亡中 99.4–99.6% 饿死、断粮中位 44–49 步；晚期死亡占 63–81%）",
    "last_blocks": "2400 命（3 族 × 400 seed × 2 臂，带 2176000，17.9 s）+ 锚点 200 命",
    "last_mde": "不适用（机制诊断，判据为份额与中位数阈值，不是效应量）",
    "last_verdict_word": "late_death_is_starvation + foraging_gap（三族一致；锚点 36/36）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869 三块种子复现）；非 oracle 惯性规则未拿到（869）；"
    "**901：早死救援 26.9pp 只换 1.25pp 存活**；**903：被救的命被推到 234–300 步，"
    "死因是后半程饿死，断粮中位 44–49 步**；S2=装置已建且已标定（871/874–875）；"
    "**901：C1 只在存活轴起作用（sparse_8 +0.0875），death<50 上恒零**；"
    "**903：存活瓶颈定位到「后段持续觅食」——晚期死亡占 63–81%，最后 50 步只吃 1–2 餐**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（902–903，轴A）要点

- **换问题不换纪律**：901 的交互点估计 +0.03、分辨率 0.11，再跑 2×2 多半还是 below_resolution；
  于是先问「存活到底被什么控制」。判据、阈值、放弃条件全部先写死（902）。
- **死亡结构被翻过来了**：晚期死亡（>50 步）占 **63%–81%**，中位死在 **244–278 步**（终点 300），
  早死只占 19–37%。**整条线追了七轮的 23–30 步悬崖，其实只占死亡的两三成。**
- **死因单一**：>50 步死亡中 **99.4%–99.6% 是饿死**，危险接触中位 **0**；
  死时距上一餐 **44–49 步**，最后 50 步只吃 1–2 餐 → 判决 `late_death_is_starvation + foraging_gap`。
- **被救的命去哪了**：救援把命从 25 步推到 p25 253/268/169、中位 290/300/234.5；
  800 条被救的命里只有 46 条真正活到 300。→ 901 的「26.9pp→1.25pp」有了机制解释。
- **下一个怀疑（未验证）**：`E0=50, Emax=100`、两次 ×0.5 衰减、总量 600，
  粗算 300 步存活接近**不可行**（同 p_scarcity 那类地板）。本轮没记逐命总收入，所以只写怀疑，
  下一轮用能量账判。
"""


def main() -> int:
    text = io.open(PATH, encoding="utf-8").read()
    lines = text.split("\n")
    out, seen = [], set()
    for ln in lines:
        m = re.match(r"^([A-Za-z_]+):(.*)$", ln)
        if m and m.group(1) in FIELDS:
            key = m.group(1)
            out.append(f"{key}: {FIELDS[key]}")
            seen.add(key)
        elif ln.startswith("step_cursor:"):
            out.append(STEP)
            seen.add("step_cursor")
        else:
            out.append(ln)
    missing = (set(FIELDS) | {"step_cursor"}) - seen
    if missing:
        print("REFUSING: fields not found in header:", sorted(missing))
        return 2
    idx = "\n".join(out).find("\n## 本轮")
    if idx < 0:
        print("REFUSING: no '## 本轮' section")
        return 2
    body = "\n".join(out)
    new = body[:idx + 1] + SECTION + "\n" + body[idx + 1:]
    io.open(PATH, "w", encoding="utf-8", newline="\n").write(new)
    print("updated", len(seen), "fields; inserted round section")
    print(re.search(r"docs_cursor: .*", new).group(0))
    print(re.search(r"no_progress_streak: .*", new).group(0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
