"""One-shot bounded state patch for docs/1118 round (auto-state-agi.md).

Full-text reading round: zero new band -> band_chain NOT touched.  Updates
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
    "last_run: 2026-11-13 下午班续33（chain，docs/1117：**文献查新与新颖性再评估**",
    "last_run: 2026-11-13 下午班续34（chain，docs/1118：**关键文献全文精读**（公开读取未上传仓库数据；不跑实验不占新带不动 src），判 `differentiation_confirmed_position_upgraded`——1117 差异主张经全文核实**成立**：①arXiv:2606.22449 正文§1–§11 完整读取，**确为纯理论/立场文**（有 SCM 形式化与梯度更新式13，**无实现/无数据集/无实验/无基线**，§8 六指标为提议，§11 自述 unified theoretical framework；参考文献列表抓取截断已标注）；②**载体相反**：该文 θ'←θ'−η∇δ + policy gradient 是参数化梯度路线，本仓库是符号主张链（无分布无梯度）⇒「拒绝概率黑箱」取向正相反非重复；③该文无证据撤回机制/无可重放约束/无哈希审计。**更有力定位发现**：该文 §10 六项公开挑战中至少三项对应本仓库已做工作（持续因果自演化避免表示漂移↔TTL+即时作废+零漂移+C0；失败驱动知识获取「remains an important open research problem」↔反例驱动加宽分裂+可读根因归因1095+符号语义两带；长程因果记忆↔哈希链，部分）⇒论文定位升级为「**对其公开挑战的符号化可审计可重放实例化+跨带实证+负结果边界**」而非「提出新框架」。JTMS/ATMS 完整机制页读取：同构须承认（证立失效→撤回→依赖导向回溯），差异可辩护（维护动作-效果因果主张非命题句子/JTMS明确不懂语义、从经验归纳非IE断言、残差+TTL双通道失效、when纯obs可重放、哈希锚点；ATMS有多假设集本框架无）。⚠️Doyle1979原文与Forbus&deKleer全书未读，定时过期是否有先例待核。对手稿提5条修正建议不改1116/1117原文（硬规则4）。本机时钟21:3x，workers=6，AC922未调用，未装依赖）。**前班摘要保留如下**：docs/1117：**文献查新与新颖性再评估**",
))

EDITS.append((
    "docs_cursor: 1117（**1117 = chain 文献查新与新颖性再评估",
    "docs_cursor: 1118（**1118 = chain 关键文献全文精读（公开读取未上传仓库数据，不跑实验不占新带不动 src）判 `differentiation_confirmed_position_upgraded`：**1117 差异主张经全文核实成立**。**2606.22449 全文核实（A级，正文§1–§11完整，参考文献截断已标注）**：确为纯理论/立场文——§3 时变SCM+结构演化算子Φ、§5 五步闭环+差异δ_t式12+**梯度下降式13**+policy gradient、§8 六指标（式16–19）**明确为提议无实测**、§11 自述 unified theoretical framework；**无实验节/无数据集/无基线/无实现细节**。**关键差异**：①**载体相反**——该文参数化神经梯度路线，本仓库符号主张链（when纯obs→do→then清晰区间，无分布无梯度），「拒绝概率黑箱」取向正相反；②无「支持枯竭→主张作废→重归纳」离散撤回机制（只有连续δ梯度更新）；③无可重放性约束（无纯obs要求/无序列化往返检验）；④无哈希链审计锚定；⑤评测未落地 vs 本仓库已执行C0–C8+跨带复现。**定位升级（更有力）**：该文§10 公开挑战↔本仓库贡献对应表——持续因果自演化（保持不变机制避免表示漂移）↔TTL+即时作废+零漂移+C0默认逐位（三带1089）；**失败驱动知识获取（原文明列 remains an important open research problem）↔反例驱动加宽/分裂+接受回滚+可读根因归因（1095）+符号语义两带（1099/1101）已实证**；长程因果记忆↔哈希链（部分，单装置300步长程未测）。⇒论文定位由「提出新框架」改为「**对2606.22449公开挑战的符号化、可审计、可重放实例化，以冻结判词+跨独立种子带复现检验机制层可行性，并报告决策层负结果划定边界**」——概念先在显式承认，我们填其明确承认的空缺，更诚实更有说服力。**JTMS/ATMS机制核实（A级完整页）**：依赖网络二部图、IN/OUT标注、in-list/out-list、enable/retract-assumption、矛盾handler、依赖导向回溯；JTMS单假设集**明确不理解句子语义**，ATMS多environments+no-good剪枝。同构须承认（可作废非新机制）；差异表：维护动作-效果因果主张vs命题句子、从经验归纳vs IE断言、残差+TTL双通道vs逻辑矛盾、when纯obs可重放、哈希锚点、ATMS有多假设集本框架无。⚠️未读Doyle1979原文与Forbus&deKleer全书，「定时过期」是否确无先例待核；B级7条仍待精读；非系统综述不得断言唯一性。对手稿5条修正建议（定位表述/相关工作三段/贡献C1–C4重写/新增与符号证立维护对照表/局限补未读项），不改1116/1117原文硬规则4。下一步：①按修正建议更新手稿（相关工作节+贡献重写+对照表）；②Doyle原文与B级精读；③图表；④owner定投稿去向。仍待owner：决策层D/E/F、符号集成1115、replay1107、主线采纳K_B=1/v0.15**）。**前班摘要保留如下**：1117 = chain 文献查新与新颖性再评估",
))

EDITS.append((
    "next_chain: **文献查新已完成初步一轮（docs/1117",
    "next_chain: **关键全文精读完成（docs/1118，判 differentiation_confirmed_position_upgraded）：差异主张经全文核实成立——2606.22449 确为纯理论文（无实现无实验，载体是梯度式与本仓库符号路线相反）；**论文定位升级为「回应其 §10 公开挑战的符号化可审计实例化+跨带实证+负结果边界」**（其 §10 明列失败驱动知识获取为 open problem，本仓库已有实证）。JTMS 同构须承认、差异已列表核实。下一步最高价值=① **按 1118 §3 五条修正建议更新手稿**（新增相关工作三段：证立维护谱系/自演化因果框架/在线因果学习；贡献重写 C1 张力工程解法 C2 符号目标实证 C3 回应公开挑战 C4 负结果；新增与符号证立维护对照表；定位改「回应公开挑战的实例化」）；② Doyle 1979 原文与 B 级 7 条精读（核「定时过期」是否有先例）；③ 手稿图表（主张归因/符号对照/跨带一致性）；④ owner 定投稿去向与语言署名。仍待 owner：决策层方向 D/E/F（1114）、符号判据正式集成（1115，src）、replay 漂移实施（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查（owner-gated）。**前情：**文献查新已完成初步一轮（docs/1117",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); band_chain untouched")