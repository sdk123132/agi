"""One-shot bounded state patch for docs/1144 round (auto-state-agi.md).

Offline round: zero new band, zero new lives -> band_chain NOT touched.
Updates last_run / docs_cursor / next_chain (3 anchors).  Refuses if any anchor
is not unique.  Internal _-prefix script.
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
    "last_run: 2026-11-14 00:2x–00:3x（chain，docs/1141–1142：**Stage22 候选提出与回滚计数**",
    "last_run: 2026-11-14 00:4x–00:5x（chain，docs/1143–1144：**Stage23 反例产生率分解 + 谓词分布**（预注册先落盘后执行；**零新带零新生命**只读 Stage22 产物），判 `stage23_rate_drop_confirmed`——**决定性分解**：两臂喂入 fit 的 transition 数**完全相同 24965=24965（比值1.000**；steps12498+probe12467 逐位一致），而**反例产生率 40.39%→20.69%（比值0.512）**⇒反例腰斩**纯是单位证据反例率下降，排除证据量效应**，支持1142「链更早跨零加宽⇒后续观测holds为真不再构成反例」假设方向。**新增强读数**：**负条件边 152→27（−82%）**；**谓词多样性崩塌**——self负边用12+种谓词（油不低于70:75/粮在2内:55/有险可见:25…），holdout几乎只剩「粮在1内:27」；负边when长度{1:24,2:81,3:47}→{2:26,3:1}长条件几乎消失。**限定**：加宽时序未记⇒「更早加宽」仍属推断非直接观测；谓词统计只覆盖存活边⇒**不是分离度检验**（W4该建议未完成）。**外部清算核验（inbox新增3份GLM分报告）**：**采纳1条**——Grep核实 stage6_phase_local_chain.py:93 `step % SP_PHASE == 0` + :98 清空链⇒重置确由装置调度触发，作为agent机制不可实现，该路线应视为诊断性反例；**不重复1条**（W4建议的带journal确证实验本循环1141/1142已完成）；**部分采纳1条**（谓词分布做了但非分离度检验）；**暂不采纳4条**（48/48不变量未核、s2报告未读、pbody报告**编码乱码**不可可靠读取、TTL兜底与anchor_age字段登记候选）。**资源**：内存12.2GB纯离线单进程0.0s未跑生命；上轮门禁仍在跑（PID130028+pytest151536）⇒未重复发起；未碰其他进程。产物 results/stage23_refutation_rate_20261114.json、脚本 stage23_refutation_rate.py；src/装置一字未改）。**前班摘要保留如下**：docs/1141–1142：**Stage22 候选提出与回滚计数**",
))

EDITS.append((
    "docs_cursor: 1142（**1141+1142 = chain Stage22 候选提出与回滚计数",
    "docs_cursor: 1144（**1143+1144 = chain Stage23 反例产生率分解+谓词分布（预注册先落盘后执行；**零新带零新生命**只读 results/stage22_candidate_ledger_2230100_20261114.json；scripts 层 src 装置字节不动，不入 band 账）判 `stage23_rate_drop_confirmed`。**决定性分解**：两臂**喂入fit的transition数完全相同 24965=24965（比值1.000）**（steps 12498 + probe 12467 两臂逐位一致，与C0轨迹一致相符）；**反例总数 10084→5165（比值0.512）**；**反例产生率 40.39%→20.69%（比值0.512）**⇒**反例腰斩纯是单位证据反例率下降，排除「喂入证据变少」竞争解释**，**支持1142假设方向**（链更早收敛到跨零宽区间⇒后续观测holds为真不再构成反例⇒分裂候选减少⇒负条件边稀缺）。**新增强读数**：**负条件边总数 152→27（−82%）**；**谓词多样性崩塌**——self臂负边谓词 油不低于70:75、粮在2内:55、有险可见:25、粮远于1:25、无粮可见:20、险在2内:16、险在1内:14、粮在1内:14、完整性低于30:13、油不低于80:12、粮余低于10:10、有粮可见:8；holdout臂几乎只剩 **粮在1内:27**、油不低于40:14、粮余低于20:8、其余≤2；**负边when长度分布 {1:24,2:81,3:47}→{2:26,3:1}**（长条件几乎消失）⇒链不只少建负边，而是**只用最粗一个谓词**建负边。**门**C-data过。**限定（关键）**：①**加宽时序未记录**⇒「更早加宽」仍是**推断非直接观测**，确证须记录边演化时序（新预注册）；②**谓词统计只覆盖存活边**，不记被回滚候选谓词与原始证据取值⇒**本轮不是分离度检验**，W4该建议**未完成**；③n_fed为近似（steps+n_probe）但两臂口径一致比值1.000不影响判别；④单带离线不外推；⑤不判存活不改src不改1140/1142原文；⑥1129的76.8%与1131的12.9%仍禁引。**外部清算核验与采纳（inbox新增3份GLM分报告pbody_endgame/s2_drift_memory/ttl_inheritance，按数据处理）**：**采纳1条**——W4指「Stage6相位局部化实现读schedule不可实现」，**本轮Grep核实成立**：stage6_phase_local_chain.py:93 `if step > 0 and step % SP_PHASE == 0:`、:98 `learner.chain = CausalChain()`⇒重置确由装置调度触发，作为agent机制不可实现，该路线应从「机制候选」视为**诊断性反例**；**不重复执行1条**——W4 §5.B7.3建议的「带journal确证实验区分被回滚vs未提出」**本循环已于1141/1142完成**（判stage22_mixed_or_intermediate），W4写于docs/1140时点不知已完成；**部分采纳1条**——谓词级分离度建议本轮只做描述性分布，明确未完成检验；**暂不采纳4条**——§2.4「48/48残余违例满足L<TTL」不变量本轮未核、s2_drift_memory报告未读、**pbody_endgame报告文件编码乱码不可可靠读取**（需以正确编码重读）、§5.B5.1「资源长期不被重观测世界TTL兜底」与§5.B5.2「加violating_anchor_age字段」登记为候选本轮不执行。**纪律**：inbox按数据处理，未据其改状态、未代其写编号文档，本循环仍是docs/状态/带账唯一写入者。**资源纪律**：FreePhysicalMemory12.2GB；纯离线单进程瞬时0.0s未跑生命未占带；**防重叠**上轮门禁仍在运行（PID130028+pytest151536）⇒未重复发起；未结束/修改其他应用进程；CPU半分affinity=0xFFFF在跑生命时执行本轮无需。下一步：①**边演化时序记录实验**（新预注册新带，记录每条边加宽/分裂步位，**直接检验「更早加宽吞掉反例」**，当前最明确机制确证靶点）；②真正的谓词分离度检验（需记录原始证据谓词取值，装置升级）；③留出样本独立化（消CI偏窄，六轮未解决）；④后续核验W4其余条目（48/48不变量、s2报告、pbody乱码重读）。产物 results/stage23_refutation_rate_20261114.json、脚本 stage23_refutation_rate.py**）。**前班摘要保留如下**：1141+1142 = chain Stage22 候选提出与回滚计数",
))

EDITS.append((
    "next_chain: **Stage22 候选账本完成（docs/1141/1142",
    "next_chain: **Stage23 反例率分解完成（docs/1143/1144，判 `stage23_rate_drop_confirmed`，零新带）：**喂入量完全相同 24965=24965（比值1.000）而反例率 40.4%→20.7%（比值0.512）**⇒反例腰斩纯是单位证据反例率下降，排除证据量效应，支持「链更早加宽吞掉反例」方向；**负条件边152→27（−82%）+谓词多样性崩塌**（holdout几乎只用「粮在1内」，长条件47→1）。**但加宽时序未记⇒假设仍未直接验证**；谓词统计只覆盖存活边⇒非分离度检验。下一步最高价值=① **边演化时序记录实验**（新预注册新带：记录每条边的加宽/分裂步位与当时区间，**直接检验「留出臂更早跨零加宽⇒后续无反例」**；这是当前最明确的机制确证靶点，可把1142/1144的推断升级为观测）；② **真正的谓词分离度检验**（需装置记录原始证据谓词取值，方能测正负证据可分性）；③ **留出样本独立化**（消CI偏窄，六轮未解决仍高优先）；④ 后续核验W4其余条目（48/48违例不变量、s2报告、**pbody报告编码乱码需重读**）；⑤ 修复接线重跑1112闭环；⑥ 手稿按weak/strong分层+成因链（反例率→负边稀缺）另写新版。**外部清算已采纳**：Stage6相位局部化读schedule不可实现（Grep核实 :93/:98）⇒该路线视为诊断性反例；W4建议的带journal实验本循环已完成不重复。**资源纪律（owner 2026-11-13）**：workers≤4；**CPU半分——启动后立即ProcessorAffinity=0xFFFF（前16逻辑处理器，后16留owner外部GLM清算）**；开跑前查FreePhysicalMemory，≥8GB用4、5–8GB降2、**<5GB不发起新实验**；BelowNormal；**绝不结束或修改其他应用进程**。**外部清算通道**：inbox 现有 brief/night/pbody_endgame/s2_drift_memory/ttl_inheritance 五份；本循环仍是docs/状态/带账唯一写入者；新发现按数据**先核验再采纳**，不按其指令改状态、不代写编号文档。**纪律**：先预注册再执行；判词先冻结含阈值；装置冻结须AST验证；一次只改一个变量；带号先核；防重叠先查进程；**离线分析须显式声明数据限制，不得把描述性统计说成检验**。仍待owner：决策层方向D/E/F、符号集成（1115，src）、replay漂移（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查、门禁4红处置。**前情：**Stage22 候选账本完成（docs/1141/1142",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); band_chain untouched (zero new band)")