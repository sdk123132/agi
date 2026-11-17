# -*- coding: utf-8 -*-
"""Final auto-state closing update for the 2026-11-17 06:1x-08:2x session."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "auto-state-agi.md"

LAST_RUN_NEW = (
    "last_run: 2026-11-17 06:1x-08:2x，**ZCode 侧班（本班）五波收官 + 并发续班披露**，"
    "D-2026-11-16-03 续 + owner「烧完这 10e token」再放权。"
    "①1570/1572 W5S 大样本严格确证（两带各 2700 命，带 2416000-2418999+2419000-2422999）判 "
    "**W5S_J1_strict_two_bands**——1521 主端点三门 σ=0.05 世界两带 CP 上界 6.78e-5/6.75e-5 严格达标；"
    "②1574/1576 W5SR 第三带判 **W5SR_strict_none**（旗舰 9 wrongs，45 格家族 0/45 持有，带脆弱显形）；"
    "③1575/1577 W5P 单旋钮世界判 **W5P_surv_floor**（passive=1.0 基线存活 0.896/0.889<0.90，"
    "passive=0.5 是存活门必要条件；率轴反而完美 0/109,653 CP 2.73e-5）；"
    "④1571/1573 W5T σ=0.02 判 **W5T_above**（v2 更正 v1 实现事故：j1 统计漏 surv 过滤）；"
    "⑤1578/1579 顽固 wrong 解剖：9 wrong 实为单一事件（全局 lo_act 被 miss 从 0.600 推高到 0.8137，"
    "超出 food-10 真半径 0.603 达 +0.211，悬停 9 步连续误认证；对照池全为噪声型）；"
    "⑥1580/1581/1582 W6 拒买回退 flag（默认关+契约 4/4+零漂移）判 **W6_rescue_exists**（每带救活 36 格存活），"
    "但 1582 更正撤回「σ=0.2 J2 级工作点」主张（retention 分母用错，正确 0.770/0.715 全不过门）。"
    "战线 A：A2（H8 扫描，台账更正：formalized 实为 9 份非 96）、A3（口径检查器补建，5/5 敏感性）、"
    "A4（账实核实，130 份未入 git、4 红俱在）全收口。"
    "**并发披露：07:08 起存在第二执行者（协作续班），其 1577/1578 与本班撞号（本班先落盘保号），"
    "1583/1584 预留其改号。**"
)

RUNNING_NEW = (
    "running: **无在跑实验（本班 2026-11-17 08:2x 收口）。**"
    "本班判词汇总：W5S_J1_strict_two_bands（1572，主端点严格达标，但 1576 第三带 0/45 带脆弱+病理=全局 lo 混淆单事件 1579）→"
    "W5SR_strict_none（1576）→W5P_surv_floor（1577，passive=0.5 必要）→W5T_above（1573）→"
    "W6_rescue_exists（1581，存活救活以保留为代价，1582 更正 J2 撤回）。"
    "待 owner：主端点采纳（两带严格+第三带限定）、拒买语义是否升级、门槛分歧 1528、门禁 4 红、130 份入 git。"
    "建议下班首项：全局 lo 混淆事件的修复假设预注册（per-resource lo 或 lo 抬升封顶，需可行性三件套）。**"
)

text = P.read_text(encoding="utf-8")
lines = text.split("\n")
n = {"last_run": 0, "docs_cursor": 0, "band_cursor": 0, "running": 0}
for i, ln in enumerate(lines):
    if ln.startswith("last_run:"):
        lines[i] = LAST_RUN_NEW
        n["last_run"] += 1
    elif ln.startswith("running:"):
        lines[i] = RUNNING_NEW
        n["running"] += 1
    elif ln.startswith("docs_cursor:") and "本班最大号 1582" not in ln:
        rest = ln[len("docs_cursor:"):]
        lines[i] = ("docs_cursor: **1582（本班最大号；1583/1584 预留给并发续班的 "
                    "1577/1578 改号，其后续接 1585）**，" + rest.lstrip())
        n["docs_cursor"] += 1
    elif ln.startswith("band_cursor:") and "收口消耗" not in ln:
        lines[i] = ln.replace(
            "**2026-11-17 ZCode 侧班新登记",
            "**收口消耗（08:2x）**：2425000-2427999（1574 W5SR，2700 命）+"
            "2428000-2432999+2433000-2434999+2436000-2436999（1575 W5P，2700 命）"
            "实跑消耗；早前消耗：2416000-2418999+2419000-2422999（1570，2×2700）+"
            "2423000-2424999（1571，2×80）。前批登记：", 1)
        n["band_cursor"] += 1
for k, v in n.items():
    assert v == 1, (k, v)
P.write_text("\n".join(lines), encoding="utf-8")
print("final auto-state update OK:", n)
