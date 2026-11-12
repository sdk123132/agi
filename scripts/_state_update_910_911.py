"""One-shot state update for the 910-911 round."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "911",
    "band_cursor": "轴A 新增 **2180000–2180399**（911 低油承诺三臂）；其余段见下（2179000 见 909）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "912 回访/记忆测试：低油时朝**曾经见过但当前不可见**的资源位置走（记忆），对比本轮的「朝当前可见位置走」；若记忆臂有效而可见臂无效，则 907 的 `saw_but_far` 从「导航问题」精确成「记忆问题」；带 2181000",
    "last_axisA": "docs/910–911（低油承诺规则：触发 12–25% 但存活零收益；T=7.5 早死 +0.0600/+0.0575 → `rule_burns_fuel`；T=5 `gap_not_cashed`；伤害条款按原文重算已更正）",
    "last_blocks": "3600 命（3 族 × 400 seed × 3 臂，带 2180000，18.2 s）+ 锚点 200 命",
    "last_mde": "0.05（存活）；伤害条款 = 早死升幅 ≥0.05 且 CI 排 0",
    "last_verdict_word": "gap_not_cashed（T=5）+ rule_burns_fuel（T=7.5，short5 +0.0600 / sparse_8 +0.0575）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "901：早死救援 26.9pp 只换 1.25pp 存活；903：多数命死于后段断粮（晚死 63–81%）；"
    "S2=装置已建且已标定（871/874–875）；901：C1 只在存活轴；905：300 步不是地板、"
    "衰减毁掉 37.5–43.1%、死命留 4.3–25.2%；907：病因分族（sparse_8 看不见 65.7%，短族看见到不了）；"
    "909：`could_have_reached` 0/0/2.8%，缺口 = 1–2 步（sparse_8）/ ≥3 步（短族）；"
    "**911：把缺口当杠杆去补 → 零收益；T=7.5 反而更早死（早死 +0.0600/+0.0575）"
    "→ 「低油冲刺」路线关闭；909 的账少算了 forage 那 1.0，真实需求是 3 步的钱**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（910–911，轴A）要点

- **把 909 的数字变成规则，问它能不能兑现**：`energy ≤ T 且视野内有资源 → 朝最近可见资源走一步`，T=5/7.5。
- **答：不能。** 规则**确实触发**（12%–25% 的命被接管），存活差三族全负，无一过门 → `gap_not_cashed`；
  **T=7.5 主动有害**：早死率 short5 **+0.0600 [0.0375,0.0825]**、sparse_8 **+0.0575 [0.035,0.08]** → `rule_burns_fuel`。
- **原因写清了**：909 的 `steps_affordable` 只算移动（2.5/步），漏了最后 `forage` 那一步（1.0）——
  真实需求是 **3 步的钱**；低油时走路 2.5/步、站着 1.0/步，**追一个够不着的目标等于提前烧光**。
  C 臂比 B 臂更差，正好是这个机制的预测。
- **自首一处实现错**：伤害条款漏了「≥0.05」的幅度条件，按原文重算后 **B 不判伤害**（原运行器判了）。
  更正单独落 `_verdictfix.json`，主结果文件不动。修正方向对我不利，照写。
- **一句要留住的话**：909 的测量没错，**错的是「缺口存在 ⇒ 朝它走就能补」**。测量与干预是两件事。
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
