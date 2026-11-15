"""One-shot bounded state patch for docs/1113 round (auto-state-agi.md).

Paper-supplement round: zero new band -> band_chain NOT touched.  Updates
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
    "last_run: 2026-11-13 下午班续26（chain，docs/1111–1112：Stage12 选项 A 最小闭环（链预测否决 forage）",
    "last_run: 2026-11-13 下午班续27（chain，docs/1113：论文素材增补——整合 1108/1110/1112 三新发现修正 1106 边界（不改原文硬规则4）。①链旁路修正（1108：链不反馈动作，存活收益非未测而是按当前架构不可能由链改进产生，已确立贡献限推断层）；②oracle 非一致上界（1110：sparse_short6 默认反超贪心 oracle −7pp，决策空间分族异质，决策策略与存活非单调）；③选择偏差陷阱（1112：选项 A 否决 0 触发，链从被决策筛选的经验学习无法超越决策，推断与决策耦合死锁）；核心修正=诚实区分推断层（已确立：方向 b+符号判据+整合）vs 决策层（开放难题）；论文 limitation/结构建议修正（增决策层探索诚实负结果节+耦合死锁讨论）；纯文档不跑实验不占新带不动 src。本机时钟 20:2x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1111–1112：Stage12 选项 A 最小闭环（链预测否决 forage）",
))

EDITS.append((
    "docs_cursor: 1112（**1111+1112 = chain Stage12 选项 A 最小闭环（链预测否决 forage，scripts ChainVetoAgent 默认关闭 flag src 装置字节不动，band 2208100 stride600 3 相位，两族各 100 种子×2 臂 dflt/chain_veto=400 命）判 `stage12_chain_veto_no_help` C0 默认逐位/零漂移过 C1 不过",
    "docs_cursor: 1113（**1113 = chain 论文素材增补（纯文档不跑实验不占新带不动 src，整合 1108/1110/1112 三新发现修正 1106 边界不改原文硬规则4）：①链旁路修正（1108 链不反馈动作⇒存活收益非未测而是按当前架构不可能由链改进产生，已确立贡献限推断层）；②oracle 非一致上界（1110 sparse_short6 默认反超贪心 oracle −7pp CI 含 0，决策空间分族异质，决策策略与存活非单调）；③选择偏差陷阱（1112 选项 A 否决 0 触发，链从被决策筛选的经验学习无「没吃到」主张⇒无法超越决策，推断与决策耦合死锁）。**核心修正：诚实区分推断层（已确立：方向 b 三带+符号判据两带+整合两带）vs 决策层（开放难题，链驱动行动提升存活未确立）**。论文 limitation 修正（推断层 vs 决策层诚实区分+链旁路+选择偏差死锁+replay 缺口+单装置）+结构建议修正（增决策层探索诚实负结果节+耦合死锁讨论节）。所有数字引自产物附路径。下一步：①决策层增量新方向论证（打破选择偏差：反事实/探索样本/预测决策边界外量，先论证可行性再动手，src 须 owner）；②符号判据正式集成草案（src 须 owner）；③replay 漂移实施（owner 拍板）；④论文撰写（owner 取用 1106+1113 素材）。主线仍待 owner 采纳意向（K_B=1/v0.15）**）。**前班摘要保留如下**：1111+1112 = chain Stage12 选项 A 最小闭环（链预测否决 forage，scripts ChainVetoAgent 默认关闭 flag src 装置字节不动，band 2208100 stride600 3 相位，两族各 100 种子×2 臂 dflt/chain_veto=400 命）判 `stage12_chain_veto_no_help` C0 默认逐位/零漂移过 C1 不过",
))

EDITS.append((
    "next_chain: **Stage12 选项 A 最小闭环惰性（docs/1111/1112，判 `stage12_chain_veto_no_help`）",
    "next_chain: **论文素材已增补（docs/1113）：整合 1108 链旁路修正+1110 oracle 非一致上界+1112 选择偏差陷阱，诚实区分推断层（已确立）vs 决策层（开放难题），修正 1106 边界不改原文。架构推断层收口+决策层探索诚实负结果均已成素材。下一步最高价值=① 决策层增量新方向论证（打破选择偏差死锁：反事实/探索样本学习、预测代理决策边界外的量如资源耗尽时机；先写可行性论证文档再决定是否实验，src 须 owner blocking⑭）；② 符号判据正式集成草案（Effect 符号主张类型，src/ 须 owner，只写草案）；③ replay 漂移实施（owner 拍板选项后指定单一 owner，blocking⑭）；④ 论文撰写（owner 取用 docs/1106+1113 素材）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage12 选项 A 最小闭环惰性（docs/1111/1112，判 `stage12_chain_veto_no_help`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); running already 无; band_chain untouched (zero new band)")