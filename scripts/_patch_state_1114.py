"""One-shot bounded state patch for docs/1114 round (auto-state-agi.md).

Feasibility-argument round: zero new band -> band_chain NOT touched.  Updates
last_run / docs_cursor / next_chain (3 anchors).  Refuses if any anchor is not
unique.  Internal _-prefix script.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

EDITS = []

EDITS.append((
    "last_run: 2026-11-13 下午班续27（chain，docs/1113：论文素材增补",
    "last_run: 2026-11-13 下午班续28（chain，docs/1114：决策层增量可行性论证——打破选择偏差死锁方向甄别。源码核实代理已追踪资源剩余 c_remaining（:108–109）+耗尽 c_consumed（:203）+_claim 已用耗尽（:135）⇒预测耗尽在决策边界内无增量。方向甄别：死路 A 预测耗尽/B 否决空点（1112 已证）/C 预测增益数值（代理可自算）均镜像既有决策必惰性；可行 D 主动探索样本（打破选择偏差但探索代价 vs 收益不确定）/E 跨命跨相位迁移（须先证稳定可迁移因果结构，1093 警示不稳健）；F 重新定位推断层（链作可审计解释非决策驱动，已确立贡献自足）。诚实结论：决策层增量开放难题无现成可行候选，推断层自足；建议 owner 选项 1 接受推断层定位（推荐）/选项 2 探索 D 先可行性预实验/选项 3 探索 E 先论证结构存在性，不建议盲目再试镜像闭环；纯论证不跑实验不占新带不动 src，src 改动留 owner blocking⑭。本机时钟 20:3x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1113：论文素材增补",
))

EDITS.append((
    "docs_cursor: 1113（**1113 = chain 论文素材增补（纯文档不跑实验不占新带不动 src，整合 1108/1110/1112 三新发现修正 1106 边界不改原文硬规则4）",
    "docs_cursor: 1114（**1114 = chain 决策层增量可行性论证（纯论证不跑实验不占新带不动 src，源码核实+机制分析）：打破 1112 选择偏差死锁方向甄别。源码核实代理已追踪 c_remaining（:108–109）+c_consumed（:203）+_claim 用耗尽（:135）⇒预测耗尽在边界内。**死路**：A 预测耗尽/B 否决空点（1112 证）/C 预测增益数值（代理可自算 min(剩余,25,油箱)）均镜像既有决策必惰性。**可行但有代价/不确定**：D 主动探索样本打破选择偏差（探索代价 vs 收益须先验，稀疏世界可能净负，有空间前置须重定义为探索+链反馈 vs 纯探索净收益）；E 跨命跨相位迁移（须先证漂移世界稳定可迁移因果结构，1093 警示不稳健）。**F 重新定位推断层**：链作可审计因果解释非决策驱动，已确立贡献自足，架构能在推断层成立不必强求决策层存活收益。**诚实结论：决策层增量开放难题无现成可行候选；推断层（方向 b+符号判据+整合跨带确立）自足是论文核心**。对 owner 建议：选项 1 接受推断层定位（推荐，证据最支撑）/选项 2 探索 D 先小带可行性预实验/选项 3 探索 E 先离线论证结构存在性；不建议盲目再试镜像闭环。src 改动留 owner blocking⑭。下一步等 owner 定方向（D/E/F）；主线仍待 owner 采纳意向（K_B=1/v0.15）**）。**前班摘要保留如下**：1113 = chain 论文素材增补（纯文档不跑实验不占新带不动 src，整合 1108/1110/1112 三新发现修正 1106 边界不改原文硬规则4）",
))

EDITS.append((
    "next_chain: **论文素材已增补（docs/1113）",
    "next_chain: **决策层增量可行性论证已写（docs/1114）：死路 A/B/C（镜像既有决策必惰性）；可行 D 主动探索/E 跨命迁移（有代价不确定）；F 重新定位推断层（自足）。诚实结论=决策层增量开放难题无现成候选，推断层自足是论文核心。**研究到达 owner 决策边界**：chain 推断层已收口（方向 b+符号判据+整合跨带确立+论文素材 1106/1113），决策层增量须 owner 定方向（选项 1 接受推断层定位推荐/选项 2 探索 D/选项 3 探索 E）。下一步=等 owner 对决策层方向（D/E/F）与主线采纳（K_B=1/v0.15）的意向；无 owner 意向时不盲目铺量（镜像闭环必惰性，D/E 须先论证）。可做的无阻塞收尾：①符号判据正式集成草案（src 须 owner，只写草案）；②replay 漂移实施建议已备（1107，owner 拍板）；③论文撰写（owner 取用 1106+1113+1114 素材）。**前情：**论文素材已增补（docs/1113）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); running already 无; band_chain untouched (zero new band)")