"""One-shot state update for the 922-923 round."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "923",
    "band_cursor": "轴A 新增 **2187000–2187599**（923 出生点分层，600 seed）；其余段见下（2186000 见 921）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "924 动作构成分解：在 sparse_8 的 near/far 层内比 I1 高/低两组的进食步数、移动步数、首餐时点、餐间隔，弄清「早期收割多」对应哪种行为；已知动作构成才谈干预。带 2188000",
    "last_axisA": "docs/922–923（分层拆混杂：corr(spawn,I1) 0.23–0.33；short5 三层 +0.096/+0.083/+0.076 全不过门 →「被出生点吸收一大半但没归零」；short6 仅近层过门；sparse_8 **2/3 层过门且远层最强 +0.215**）",
    "last_blocks": "1800 命（3 族 × 600 seed × 1 臂，带 2187000，12.8 s）+ 锚点 200 命",
    "last_mde": "0.05（层内存活差）；每格 127–180 命，CI 宽约 ±0.15，故「过门=强证据、不过门=弱证据」",
    "last_verdict_word": "family_split_association_explained_by_spawn_association_survives_stratification_partial_within_strata（short5 的登记词比数据强硬，以点估计为准）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "901：早死救援 26.9pp 只换 1.25pp 存活；903：多数命死于后段断粮；"
    "S2=装置已建且已标定（871/874–875）；901：C1 只在存活轴；905：300 步不是地板、"
    "衰减毁掉 37.5–43.1%、死命留 4.3–25.2%；907：病因分族；909：缺口 1–2 步 / ≥3 步；"
    "911/913/917：三条手写补油规则全负（`action_refuted`）；915：门在死前 10–21 步关；"
    "919：`not_stranding`，第 3 相只剩 38.9–50/600；921：第 1 相收割与存活正相关（short5 +0.239 成立）；"
    "**923：分层后 short5 仅剩 +0.076~0.096（全跨 0）、short6 仅近层过门、sparse_8 2/3 过门（远层 +0.215）"
    "→ 早期收割「部分运气、部分不是」，尚不可当杠杆**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（922–923，轴A）要点

- **把 921 明写的混杂真正拆了一次**：记 spawn，按近/中/远三层，层内再按 I1 中位分组。
  每格 127–180 命（样本从 400 提到 600 就是为此）。
- **混杂是真的**：corr(spawn, I1) = 0.296 / 0.332 / 0.230。
- **short5 被吸收一大半但没归零**：三层点估计 **+0.096 / +0.083 / +0.076**（未分层时 +0.239），
  但三层 CI 全跨 0 → 按预注册记 `association_explained_by_spawn`。
  **这个登记词比数据强硬，文档里明写：以点估计为准。**
- **short6**：只有近层过门（+0.189），中层 0.054、远层 −0.038 → 更像运气。
- **sparse_8 反直觉**：**2/3 层过门，且远层最强（+0.215）** —— 出生点越远，早期收割的差别越值钱。
  这一格不能靠猜解释，下一步先看动作构成。
- **结论**：早期收割从「候选杠杆」降级为「部分运气、部分不是」，分族形态不同。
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
