"""One-shot bounded state patch for docs/1116 round (auto-state-agi.md).

Manuscript round: zero new band -> band_chain NOT touched.  Updates
no_progress_streak / last_run / docs_cursor / next_chain (4 anchors).
Refuses if any anchor is not unique.  Internal _-prefix script.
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
    "no_progress_streak: 2（2026-11-13 21:0x 复核",
    "no_progress_streak: 0（2026-11-13 21:1x 恢复进展：论文手稿草稿 docs/1116 落盘，属未阻塞实质工作不属规则6禁区）。**前轮复核留档**：2（2026-11-13 21:0x 复核",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续29（chain，docs/1115：符号判据正式集成草案",
    "last_run: 2026-11-13 下午班续32（chain，docs/1116：**论文手稿草稿 v0**（本地撰写不跑实验不占新带不动 src 不外发不投稿）——把已跨带确立成果写成可投稿骨架而非再产素材清单：标题中英/摘要/引言四贡献/框架四机制含张力化解/方法门体系/结果五节（1089 三带 anchor23-rev23-acc18-roll849-errors939；1095 forage2164/3364 占 98.2%；符号两带 587→4 与 166→5；整合两带 988→10 与 763→7；空间前置 sparse_8+27pp/short6−7pp；最小闭环否决 0/5736 与 0/10417）/讨论含黑箱对照表+推断决策耦合死锁+三项不利结果/七项局限（贡献限推断层、符号仅评估层、replay 漂移缺口、单装置、残余错误、⚠️新颖性未查新、⚠️存活显著性未测）/结论/附录 A 证据索引+附录 B 投稿前待办。**1089/1095 数字本轮重新逐项核实产物 JSON**；最大短板=文献查新完全缺失已显式标注；投稿与外发须 owner 授权。本机时钟 21:1x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1115：符号判据正式集成草案",
))

EDITS.append((
    "docs_cursor: 1115（**1115 = chain 符号判据正式集成草案",
    "docs_cursor: 1116（**1116 = chain 论文手稿草稿 v0（本地撰写，不跑实验不占新带不动 src，**不外发不投稿**——对外发送须 owner 明确授权）：把已跨带确立成果组织成可投稿手稿骨架（非再产素材清单）。结构=中英标题/摘要/引言四贡献/框架（主张定义+认证vs可重放张力化解+自迭代回路+符号语义）/方法（漂移装置3相位×100、fit-val切分、C0–C8+G门体系、预注册与跨带纪律）/结果五节/讨论（黑箱对照表+推断决策耦合死锁+三项不利结果）/七项局限/结论/附录A证据索引+附录B投稿前待办。**所有数值逐项核实产物**：1089 anchor23/rev23/acc18/roll849/claims13/errors939/correct7468/coverage8407；1095 forage2164-3364(64.3%)占98.2%、move33-2200、rest6-3834；符号两带587→4(99.3%)、166→5(97.0%)；整合两带988→10(99.0%)、763→7(99.1%)；空间前置sparse_8+27ppCI[14,40]/short6−7ppCI[−19,5]/池化+10ppCI[1,19]；闭环否决0/5736与0/10417存活差0。**诚实标注**：⚠️新颖性未做文献查新（最大短板，投稿前必补相关工作与引用）、⚠️存活显著性未测；贡献限推断层决策层未确立；三项不利结果（细词汇无效1097/相位局部化失败1093/闭环惰性1112）与七项局限全写入。下一步：①文献查新与相关工作（手稿最大短板，可做）；②图表（主张归因/符号对照/跨带一致性）；③owner 定目标会议期刊语言署名；④决策层方向D/E/F、符号集成1115、replay1107、主线采纳K_B=1/v0.15、捕获率追查仍待owner**）。**前班摘要保留如下**：1115 = chain 符号判据正式集成草案",
))

EDITS.append((
    "next_chain: **符号判据正式集成草案已写（docs/1115",
    "next_chain: **论文手稿草稿 v0 已落盘（docs/1116，本地撰写不外发）：完整骨架+已核实数值+七项局限+三项不利结果+证据索引+投稿前待办。**纠正前两轮过保守判断**：论文撰写属未阻塞实质工作（不属规则6禁区：不采纳基线/不改src/不删文件/不外发），owner 北极星含「论文顺带」，故不再判「无方向」。下一步最高价值=① **文献查新与相关工作**（手稿最大短板，⚠️新颖性目前仅内部判断未验证；须检索因果发现/可审计推断/自改进/世界模型相关工作并补引用，可用检索工具，属未阻塞）；② 手稿图表（主张归因图/符号语义对照图/跨带一致性图，当前仅表格）；③ 手稿英文化（若 owner 定英文投稿）；④ owner 定目标会议期刊/语言/署名。仍待 owner：决策层方向 D/E/F（1114）、符号判据正式集成（1115，src）、replay 漂移实施（1107，src）、主线采纳（K_B=1/v0.15）、捕获率递减是否追查（1050/1077 owner-gated）。**前情：**符号判据正式集成草案已写（docs/1115",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced (no_progress_streak / last_run / docs_cursor / next_chain); band_chain untouched")