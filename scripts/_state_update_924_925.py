"""One-shot state update for the 924-925 round."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "925",
    "band_cursor": "轴A 新增 **2188000–2188599**（925 动作构成，600 seed）；其余段见下（2187000 见 923）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 已挂起）",
    "no_progress_streak": "0",
    "next_axisA": "926 把 I1 换成 move_steps：按第 1 相移动步数分层，再看 I1 是否仍预测存活；I1 失效 → 移动才是本体、I1 是影子；仍成立 → 两者各自带信息。带 2189000",
    "last_axisA": "docs/924–925（动作构成：高 I1 的命 **move +10~13 步 / idle −6~−9 / forage −2.6~−4.3 / meals −2.8~−4.6**，六格方向全一致 →「早期收割」其实是**移动的代理**；carrier 词因 idle/move 互补而分裂，以差值表为准）",
    "last_blocks": "1800 命（3 族 × 600 seed × 1 臂，带 2188000，13.5 s）+ 锚点 200 命",
    "last_mde": "不适用（标准化差 d + bootstrap CI；carrier 需两层同时排除 0）",
    "last_verdict_word": "family_split_carrier_is_exploring_carrier_is_waiting（词分裂源于 idle/move 互补的测量冗余；实体结论：早期收割=移动代理）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "901：早死救援 26.9pp 只换 1.25pp 存活；903：多数命死于后段断粮；"
    "S2=装置已建且已标定（871/874–875）；901：C1 只在存活轴；905：300 步不是地板、"
    "衰减毁掉 37.5–43.1%；907：病因分族；909：缺口 1–2 步 / ≥3 步；"
    "911/913/917：三条手写补油规则全负（`action_refuted`）；915：门在死前 10–21 步关；"
    "919：`not_stranding`，第 3 相只剩 38.9–50/600；921：第 1 相摄入与存活正相关（short5 +0.239）；"
    "923：分层后 short5 剩 +0.076~0.096（全跨 0）、sparse_8 2/3 层过门；"
    "**925：把「早期收割」拆开——高 I1 = 移动 +10~13 步、觅食/餐数反而 −3~−5、首餐不更早 → "
    "它是移动的代理，不是觅食努力；柴油箱算术（移动多→出手时更空→每口更划算）为假设**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（924–925，轴A）要点

- **不再写规则，先拆动作**。第 1 相六维度 × 两层的带符号差值，**三族同形**：
  `move +10~13`、`idle −6~−9`、**`forage −2.6~−4.3`、`meals −2.8~−4.6`**、`first_meal` 不更早（部分层更晚）。
- **结论：「早期收割」是移动的代理，不是觅食努力。** 之前把它读成「更努力吃」是错的。
- **机制假设（未测）**：`_forage` 收益 = `min(25, 余量, Emax−能量)`，移动多 → 出手时油箱更空 →
  同一口吃得更多。所以 I1 高是「每口更划算」的副产物。
- **自曝一处预注册缺陷**：`idle_steps` 与 `move_steps` 互补（三者相加=100），
  当两个独立维度投票等于一件事投两票 → carrier 词在 short5/short6 分裂是**测量冗余**，不是族间差异。
  **以带符号差值表为准。**
- **给 911/913/917 的失败补了机制解释**：它们都在**低油**阶段加移动（2.5/步，最贵时），
  而真正与摄入相关的是**高油**阶段移动（油箱空得快、每口更划算）。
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
