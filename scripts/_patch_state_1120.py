"""One-shot bounded state patch for docs/1120 round (auto-state-agi.md).

Reference-completion round: zero new band -> band_chain NOT touched.  Updates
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
    "last_run: 2026-11-13 下午班续35（chain，docs/1119：**论文手稿 v1**",
    "last_run: 2026-11-13 下午班续36（chain，docs/1120：**文献补全与 TTL 先例核实**（公开检索读取未上传仓库数据；不跑实验不占新带不动 src），判 `ttl_precedent_found_novelty_narrowed_again`——1118 遗留问题已核实：**基于时间的知识失效有先例**，arXiv:2604.26970（Karhade 2026-04-22，27pp under review，摘要已读）提出**学习式自适应衰减面**（velocity/volatility 双信号、域/上下文/实体三层、边寿命生存分析、合成KG+Wikipedia107+Synthea1163 实证、统一衰减比不加权差18倍）⇒本框架**固定 TTL 不可称新且比既有方案更简单**（须明示为工程简化，不主张时间衰减贡献）；Chronocept 等佐证该方向成熟。**有利**：arXiv:2606.23608（Zheng/Verma/Gill/Dai/**Spirtes**/**Zhang**，2026-06-22，摘要已读）主张智能体只辅助流程、因果主张须扎根数据/显式假设/形式算法/诊断，与本文可审计取向**同向可引为权威动机支撑**（须区分：其约束 LLM 不得当证据来源，本文约束归纳主张可重放可追溯，本文链由经验归纳正落其允许侧）；arXiv:2608.14567（Almeida&Casals，**已发表 EJAI 2026 SAGE，DOI 10.1177/30504554261426170**，65pp，摘要已读）信念修正实现路线图综述，其**工程实现缺口**正是本文定位落点。**新颖性第三次收窄**：放弃「TTL 无先例」；仍可辩护五项全在组合与实证层（张力工程解法/可审计硬约束组合/符号目标实证/回应公开挑战+跨带/负结果），⚠️组合层是否已有人做过仍未系统查证不得断言唯一。对 1119 提5条修正建议不改原文。本机时钟21:5x，workers=6，AC922未调用，未装依赖）。**前班摘要保留如下**：docs/1119：**论文手稿 v1**",
))

EDITS.append((
    "docs_cursor: 1119（**1119 = chain 论文手稿 v1 修订版",
    "docs_cursor: 1120（**1120 = chain 文献补全与 TTL 先例核实（公开检索读取未上传仓库数据，不跑实验不占新带不动 src）判 `ttl_precedent_found_novelty_narrowed_again`：**1118 遗留「TTL 是否确无先例」已核实——有先例，不利如实记**。①**arXiv:2604.26970**（Karhade，2026-04-22，27pp under review，A级摘要已读）：KG 检索统一衰减是误设，提出**连续衰减面**由 velocity（观测频率）+volatility（观测间取值变化，嵌入距离）参数化，域级/上下文级/实体级三层可学习，边寿命建模为**生存问题**（事件=取值被实质取代而非再观测），实证合成时序KG（HDBSCAN ARI=1.0）+107 Wikipedia+1163 Synthea 病历，统一衰减比不加时间权重差 18 倍。⇒**本框架固定 TTL 不可称新机制，且是既有自适应方案的简化退化版**；诚实定位=「固定窗口 TTL 作为工程简化，与残差即时作废组成双通道，界定漂移装置上认证支持有效范围，跨带检验其机制后果，**不主张时间衰减本身贡献**」。Chronocept（2505.07637）/Temporal KG 综述佐证方向成熟。②**有利：权威可审计对齐** arXiv:2606.23608（Zheng, Verma, Gill, Dai, **Spirtes**, **Zhang**，2026-06-22，A级摘要已读）：批评 LLM 输出当因果边/先验掩盖证据来源，主张智能体只辅助流程不得提供边/方向/先验/约束/结论，因果主张须扎根数据+显式假设+形式算法+诊断+专家决策，causal-learn+ 平台实例化。与本文取向同向可引为动机支撑；**须区分**约束对象（LLM 证据来源 vs 归纳主张可重放可追溯），本文链由交互经验归纳正落其允许的形式算法+数据侧。③**arXiv:2608.14567**（Almeida & Casals，2026-05-29，**已发表 European Journal on AI 2026 SAGE，DOI 10.1177/30504554261426170**，65pp2图 accepted manuscript，A级摘要已读）：From Doyle to AGM 信念修正综述+实现路线图，以 Doyle&London1980 分类为种子梳理计算起源→AGM→当代，为「综合历史洞见与形式保证的稳健计算蓝图」奠基⇒**其工程实现缺口正是本文定位落点**，相关工作权威综述引用。**新颖性第三次收窄表**：可作废认证（1117 放弃）/合流首创（1117-1118 放弃）/**TTL 无先例（本轮放弃）**；仍可辩护五项全在组合与实证层：张力工程解法（证据入支持集非条件使可作废与逐位可重放并存）/可审计硬约束组合（纯obs+哈希锚定+序列化往返+默认逐位+零漂移）/符号目标实证5–28%→0.15–0.29%两带/回应公开挑战+跨带复现/负结果耦合死锁。⚠️组合层是否已有人做过仍未系统查证，第三轮定向查新仍非系统综述不得断言唯一。对 1119 五条修正建议（补综述DOI+TTL先例句/新增可审计立场第四段引Zheng/失效触发表述改明示简化/局限新增未做TTL对比实验/参考文献补全），不改原文硬规则4。仍待精读：Doyle1979原文、B级5条（2510.12033/2602.23545/Huang2019/2607.13104/2509.26255）。下一步：①按建议更新手稿 v2；②剩余精读；③图表；④owner定投稿去向。仍待owner：决策层D/E/F、符号集成1115、replay1107、主线采纳K_B=1/v0.15**）。**前班摘要保留如下**：1119 = chain 论文手稿 v1 修订版",
))

EDITS.append((
    "next_chain: **论文手稿 v1 已落盘（docs/1119",
    "next_chain: **文献补全完成第三轮（docs/1120，判 ttl_precedent_found_novelty_narrowed_again）：**TTL 有先例（KG 自适应衰减更精细），固定 TTL 须明示为工程简化不主张贡献**；获权威可审计对齐（Zheng/Spirtes/Zhang 2606.23608）与已发表信念修正实现路线图综述（2608.14567，DOI 10.1177/30504554261426170）。新颖性已三次收窄，剩余主张全在组合与实证层。下一步最高价值=① **按 1120 §5 五条建议更新手稿 v2**（补综述 DOI 与 TTL 先例说明、新增可审计立场段引 Zheng et al.、失效触发表述改明示简化、局限增未做 TTL 对比实验、参考文献题录补全）；② 剩余精读（Doyle1979 原文、B级5条 2510.12033/2602.23545/Huang2019/2607.13104/2509.26255）；③ 手稿图表；④ owner 定投稿去向与语言署名。仍待 owner：决策层方向 D/E/F（1114）、符号判据正式集成（1115，src）、replay 漂移实施（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查（owner-gated）。**前情：**论文手稿 v1 已落盘（docs/1119",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); band_chain untouched")