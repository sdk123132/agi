"""One-shot state update for the 914-915 round."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "915",
    "band_cursor": "轴A 新增 **2182000–2182399**（915 点不可逆点）；其余段见下（2181000 见 913）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "916 把同一「朝可见走」规则的阈值抬到窗口之前：T=25 与 T=35 两臂 vs 基线；若有效而 T=5 无效 → 911 的失败是**时机**问题；若仍无效 → 「朝可见走」这个动作本身被否证。带 2183000",
    "last_axisA": "docs/914–915（点不可逆点：door 在死前 **19/21 步（短族）/ 10 步（sparse_8）** 关上；`open_steps` 中位 233/234/154、`never` 0%；911/913 的 T=5 触发点在关门之后 → **是开得太晚，不是方向错**）",
    "last_blocks": "1200 命（3 族 × 400 seed × 1 臂，带 2182000，7.4 s）+ 锚点 200 命",
    "last_mde": "不适用（窗口按 gap 中位阈值判：≤10 narrow / ≥30 wide）",
    "last_verdict_word": "family_split_window_medium_window_narrow（短族 medium 19/21 步，sparse_8 narrow 10 步）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "901：早死救援 26.9pp 只换 1.25pp 存活；903：多数命死于后段断粮；"
    "S2=装置已建且已标定（871/874–875）；901：C1 只在存活轴；905：300 步不是地板、"
    "衰减毁掉 37.5–43.1%、死命留 4.3–25.2%；907：病因分族；909：缺口 1–2 步 / ≥3 步；"
    "911：低油朝可见走零收益、T=7.5 有害；913：朝记忆点走更差；"
    "**915：门在死前 19/21 步（短族）/ 10 步（sparse_8）就关；`open_steps` 中位 233/234/154、"
    "`never` 0% → 前两轮是「开得太晚」不是「方向错」，设计必然被否证**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（914–915，轴A）要点

- **把 911/913 的失败归因分开**：是早就不行，还是动作错？→ 量「最后一次还来得及吃到一口」的步。
- **答案：门在死前 19–21 步（短族）/ 10 步（sparse_8）关闭**（gap 中位 19/21/10）。
  而 911/913 的规则到 `energy ≤ 5`（≈最后 2–3 步）才触发——**动手时门已关**。
- **关键的反证**：`open_steps` 中位 **233/234/154**、`never` **0.0%** →
  在自己知道自己位置的假设下，**几乎整条命门都开着**。所以「设计必然」不成立，
  「换带/换族也没用」那类说法也不成立——是**时机**。
- **副作用解释**：911 里 T=7.5 比 T=5 更差，也统一了——两者都在关窗内，7.5 只是更早开始烧油。
- **与 909 互相印证**：死那一刻还够走到资源的只有 0/0/2.8%。
- **边界**：oracle 坐标 + 直线可达 → 窗口是**上界**，所以「关得太晚」只会更强。
- 下一件：把阈值抬到窗口之前（T=25/35），把「时机」与「动作」彻底分开。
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
