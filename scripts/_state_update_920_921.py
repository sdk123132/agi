"""One-shot state update for the 920-921 round."""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "auto-state-agi.md")

FIELDS = {
    "docs_cursor": "921",
    "band_cursor": "轴A 新增 **2186000–2186399**（921 早期收割关联；原定 2185000 已被 763/764 用作拟合带端点）；其余段见下（2184000 见 919）",
    "running": "无",
    "round_line": "axisA（下一轮；owner 指示 RSI 的 S4/S5 挂起）",
    "no_progress_streak": "0",
    "next_axisA": "922 拆混杂：重跑并记录 spawn 距离，按 spawn 近/中/远分层，层内再比 I1 高低与存活；层内仍成立 → 关联不只来自运气，可进干预；层内消失 → 杠杆在世界（spawn 分布）。带 2187000",
    "last_axisA": "docs/920–921（早期收割关联：short5 **+0.2391 [0.1174,0.3608]** 成立；short6 +0.0789、sparse_8 +0.0892 均跨 0 → 不可判定（方向同正）→ `family_split_…`）",
    "last_blocks": "1200 命（3 族 × 400 seed × 1 臂，带 2186000，8.7 s）+ 锚点 200 命",
    "last_mde": "0.05（存活差）；分组用族内三分位，每组 ≥60",
    "last_verdict_word": "family_split_early_harvest_association_no_early_harvest_edge（short5 成立；另两族跨 0 记不可判定）",
}
STEP = (
    "step_cursor: S1=装置量得到 do 层（865/869）；非 oracle 惯性未拿到（869）；"
    "901：早死救援 26.9pp 只换 1.25pp 存活；903：多数命死于后段断粮；"
    "S2=装置已建且已标定（871/874–875）；901：C1 只在存活轴；905：300 步不是地板、"
    "衰减毁掉 37.5–43.1%、死命留 4.3–25.2%；907：病因分族；909：缺口 1–2 步 / ≥3 步；"
    "911/913/917：三条手写补油规则全负（917 剂量-反应单调 → `action_refuted`）；"
    "915：门在死前 10–21 步关；919：`not_stranding`，第 3 相只剩 38.9–50/600；"
    "**921：第 1 相收割量与存活正相关——short5 +23.9pp 成立，short6/sparse_8 方向同正但 CI 跨 0（不可判定）**；"
    "S3=未动；S4=探针已认证（867）+ 灵敏度已标定（873），未测候选，**按 owner 指示挂起**；S5=未开始"
)

SECTION = """## 本轮（920–921，轴A）要点

- **把 919 的时间轴结论变成可检验的一句话**：第 1 相（衰减前）吃得多的命是否更活？
- **short5 成立**：按族内三分位，高组存活 0.581 vs 低组 0.342，**+0.2391 [0.1174,0.3608]**。
- **short6 / sparse_8 不可判定**：+0.0789 [−0.0447,+0.2023]、+0.0892 [−0.0231,+0.2133]，
  CI 跨 0，**方向同正**。按红线不读成反向，也不升级成跨族结论。
- **人群口径**：只取活过第 100 步的命（排除 69/44/163），否则 `I1` 与结局同源会造相关。
  sparse_8 有 163/400 死在 100 前——与 907「看不见」一致，也是它功效最弱的原因。
- **仍是关联**：没记 spawn 距离，无法排除「命好」。下一轮先拆混杂再谈干预——
  连续三轮手写规则全崩之后，不再急着上规则。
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
