"""One-shot state update for the 916-917 round."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "917",
    "band_cursor": "轴A 新增 **2183000–2183399**（917 阈值前移三臂）；其余段见下（2182000 见 915）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "918 资源管理假设：量第 1 相与第 3 相开始时「到最近有能量资源的距离」分布，以及每相摄入与空间分布；若第 3 相距离普遍拉大 → 是早期吃空附近资源导致后段够不着（资源管理问题），不是感知/最后一里路",
    "last_axisA": "docs/916–917（阈值前移到 25/35：三族**全崩**，ΔB −0.182/−0.155/−0.058、ΔC −0.320/−0.302/−0.098，剂量 0.50–0.76 → `action_refuted`；「朝可见资源走」整条路线关闭）",
    "last_blocks": "3600 命（3 族 × 400 seed × 3 臂，带 2183000，14.5 s）+ 锚点 200 命",
    "last_mde": "0.05（存活）；伤害条款 = 早死升幅 ≥0.05 且 CI 下界 >0（六格全部触发）",
    "last_verdict_word": "action_refuted（三族两臂全负、伤害六格全触发、剂量-反应单调）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "901：早死救援 26.9pp 只换 1.25pp 存活；903：多数命死于后段断粮；"
    "S2=装置已建且已标定（871/874–875）；901：C1 只在存活轴；905：300 步不是地板、"
    "衰减毁掉 37.5–43.1%、死命留 4.3–25.2%；907：病因分族；909：缺口 1–2 步 / ≥3 步；"
    "911/913：T=5 与记忆回访均无效或更差；915：门在死前 10–21 步关（机会存在）；"
    "**917：把触发提前到 25/35 → 三族全崩（−0.18~−0.32），剂量-反应单调 → "
    "「朝可见资源走」动作被否证；三条手写补油路线全部关闭；"
    "下一步转向「早期吃空附近资源 → 后段够不着」的资源管理假设**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（916–917，轴A）要点

- **判决性对照**：915 说门在死前 10–21 步关，911 的规则却到 2–3 步才动手。
  那就**只改动手时刻、不动动作**（T=25 / T=35）。
- **结果：塌方，而且单调**。short5 0.448 → 0.265 → **0.128**；short6 0.522 → 0.367 → 0.220；
  sparse_8 0.105 → 0.048 → **0.007**。剂量 0.50–0.76，伤害条款**六格全部触发**。
- **判决 `action_refuted`**：「朝可见资源走」不是时机问题，是动作问题。
  与 911（T=5）、913（记忆）合起来，**三条手写补油路线全部关闭**。
- **为什么毒**：规则隔一步就把「在资源旁吃一口（1.0）」换成「再走一步（2.5）」，
  视野里永远有下一个诱人目标 → 只会走、不会吃。阈值越高越像「只会走路」。
- **915 的窗口读数仍成立**，但它只回答「机会存在」，不回答「这个动作能用」。
- **下一步**：转向资源管理假设——是不是**早期把附近吃空**，导致第 3 相附近无粮。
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
