"""One-shot bounded state patch for docs/1117 round (auto-state-agi.md).

Novelty-check round: zero new band -> band_chain NOT touched.  Updates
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
    "last_run: 2026-11-13 下午班续32（chain，docs/1116：**论文手稿草稿 v0**",
    "last_run: 2026-11-13 下午班续33（chain，docs/1117：**文献查新与新颖性再评估**（公开检索，未上传任何仓库数据；不跑实验不占新带不动 src），判 `novelty_claim_narrowed`——**不利结论如实记**：①「可作废认证」与 Doyle(1979) JTMS 证立/撤回机制**高度同构**（支持失效→信念撤回→依赖导向回溯），宣称新机制不成立；②「因果推断与自迭代合流」顶层构想已由 **arXiv:2606.22449**（Yu&Inamura，2026-06-21，已读摘要原文）提出（因果世界建模+干预推理+持续认知精炼），但该文自述为**概念与理论基础**、评测范式仅「建议」，未见跨带实证；③arXiv:2006.07461（Javed/White/Bengio，已读摘要）在线移除伪特征，思想层与残差作废相近须引。**新颖性收窄**：放弃「没人做过/首创」绝对表述，改为「JTMS 式证立维护在可重放因果效果模型上的实例化 + 哈希链审计与跨带实证纪律 + 符号判据实证 + 负结果精确刻画」；论文定位建议从「提出新框架」改为「在可审计约束下实例化并实证检验已被提出的构想并报告决策层边界」。证据分级 A（2 篇已读摘要）/B（题录待精读）/C（二手线索）；⚠️一轮初步查新非系统综述不得断言唯一性。对 1116 提修正建议不改原文（硬规则4）。本机时钟 21:2x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1116：**论文手稿草稿 v0**",
))

EDITS.append((
    "docs_cursor: 1116（**1116 = chain 论文手稿草稿 v0",
    "docs_cursor: 1117（**1117 = chain 文献查新与新颖性再评估（公开检索未上传仓库数据，不跑实验不占新带不动 src）判 `novelty_claim_narrowed`：**原「没人做过」概念层不成立**。①**JTMS 重叠**：Doyle(1979) 真值维护系统记录证立、支持失效即撤回信念、依赖导向回溯——与本框架认证锚点枯竭→作废→重归纳**机制骨架同构**，「可作废认证是新机制」须放弃；可辩护差异=维护对象是动作-效果因果主张（非命题信念）、强制 when 纯观测使离线重判逐位一致、哈希链证据锚定、TTL+矛盾双通道实体级失效（须精读全文后定稿）。②**合流构想已有先例**：arXiv:2606.22449（Yu&Inamura 2026-06-21，A级已读摘要）提出因果世界建模+干预驱动推理+持续认知精炼的自演化框架，但自述 conceptual and theoretical foundation、评测范式仅建议，未见实现与跨带实证；本仓库差异=可运行实现+冻结判词树+跨带复现+明确负结果。③arXiv:2006.07461（Javed/White/Bengio 2020，A级）在线检测移除伪特征，「相关性随时间不恒定即失效信号」与残差作废思想相近，必引并区分。**收窄后可辩护主张**：可审计约束下的实例化（张力工程解法）/哈希链+判词树+跨带实证纪律（⚠️相对判断待系统查证）/符号判据实证（错误率5–28%→0.15–0.29%）/推断-决策耦合死锁负结果刻画。**论文定位建议**：由「提出新框架」改为「在可审计约束下实例化并实证检验已被提出的构想，并报告决策层边界」（实证+证伪型论文在概念文密集环境中有独立价值）。B级待精读7条（2606.23608智能体时代因果发现/2510.12033CausalTrace/2602.23545因果POMDP漂移/Huang2019非平稳因果发现/2607.13104自改进综述/2509.26255ExoPredicator/2608.14567信念修正综述）。对1116提5条修正建议（摘要引言去绝对新颖性/新增相关工作节/贡献1改工程解法并承认JTMS谱系/局限6改为已初步查新/讨论补与符号证立维护对照），不改原文硬规则4。下一步：①精读A/B级全文+引文滚雪球（尤其2606.22449是否含实现、JTMS谱系差异核实）；②按修正建议更新手稿相关工作与贡献表述；③手稿图表；④owner定投稿去向。仍待owner：决策层D/E/F、符号集成1115、replay1107、主线采纳K_B=1/v0.15**）。**前班摘要保留如下**：1116 = chain 论文手稿草稿 v0",
))

EDITS.append((
    "next_chain: **论文手稿草稿 v0 已落盘（docs/1116",
    "next_chain: **文献查新已完成初步一轮（docs/1117，判 novelty_claim_narrowed）：**「没人做过」概念层不成立**——可作废认证与 JTMS(Doyle1979) 同构、合流构想已由 arXiv:2606.22449 提出（概念文无实证）。新颖性已收窄为「可审计实例化+跨带实证+符号判据+负结果刻画」，论文定位建议改为实证+证伪型。下一步最高价值=① **精读关键全文并做引文滚雪球**（2606.22449 是否含实现与实验、JTMS/ATMS 谱系与本框架差异核实、2006.07461 区分；B级7条待精读；未读全文不得定稿差异主张）；② 按 1117 §4 五条修正建议更新手稿（新增相关工作节、贡献表述去绝对新颖性、补与符号证立维护对照）；③ 手稿图表（主张归因/符号对照/跨带一致性）；④ owner 定投稿去向与语言署名。仍待 owner：决策层方向 D/E/F（1114）、符号判据正式集成（1115，src）、replay 漂移实施（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查（owner-gated）。**前情：**论文手稿草稿 v0 已落盘（docs/1116",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); band_chain untouched")