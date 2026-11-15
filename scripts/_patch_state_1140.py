"""One-shot bounded state patch for docs/1140 round (auto-state-agi.md).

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
    "last_run: 2026-11-14 00:0x 收口补记（chain，docs/1137–1138：**Stage20 强形式臂间差异检验**",
    "last_run: 2026-11-14 00:1x–00:2x（chain，docs/1139–1140：**Stage21 离线归因 short6 强形式腰斩**（预注册先落盘后执行；**零新带零新生命**，只读 Stage20 产物），判 `stage21_negative_conditional_missing`——short6 holdout **14 条 strong 失败全部 only_pos（100%）=有正条件边缺负条件边**，无 only_neg/neither；**四组（两族×两臂）失败模式无一例外全是 only_pos**⇒框架普遍更易建正条件边、难建负条件边，留出只是放大该倾向。**新发现：留出臂链规模腰斩**——short6 边总数 276→145、条件边 248→117；sparse_8 193→93、175→75；**跨零加宽边基本不变**（31→30、18→20）、**根边数恒等 eligible 命数**⇒减少的全是**分裂产生的条件边**，与「留出评分更严格⇒分裂候选更难获接受」一致。**严格限定：产物无 journal⇒不能断言「被回滚」**（也可能反例证据不足候选从未提出），1138 机制假设**只获结构层面支持未获因果确证**。sparse_8 失败仅 1–2 条只作描述性对照。**外部通道**：inbox/glm_audit_night_20261113.md 经核验系夜班汇总层，**§1 核心发现/§2 总账/§3 行动清单全为占位符**，10 份分报告尚未出现⇒**无实质发现可采纳**，未据其改状态未代写编号文档。**资源**：内存13.22GB，纯离线单进程 0.0s 未跑生命；上轮门禁仍在跑（PID117336+pytest142592）⇒未重复发起；未碰其他进程。产物 results/stage21_strong_collapse_20261114.json、脚本 stage21_strong_collapse_diag.py；src/装置一字未改）。**前班摘要保留如下**：2026-11-14 00:0x 收口补记（chain，docs/1137–1138：**Stage20 强形式臂间差异检验**",
))

EDITS.append((
    "docs_cursor: 1138（**1137+1138 = chain Stage20 强形式臂间差异检验",
    "docs_cursor: 1140（**1139+1140 = chain Stage21 离线归因 sparse_short6 强形式腰斩（预注册先落盘后执行；**零新带零新生命**只读 results/stage20_strong_contrast_2228100_20261113.json；scripts 层 src 装置字节不动，不入 band 账）判 `stage21_negative_conditional_missing`。**失败模式分解**（判据与1138逐字一致，strong=正负边均带非空when）：sparse_8/self eligible18 strong17 失败1 **only_pos1**；sparse_8/holdout eligible18 strong16 失败2 **only_pos2**；short6/self eligible28 strong26 失败2 **only_pos2**；**short6/holdout eligible28 strong14（50.0%）失败14 全部 only_pos（100%）**，only_neg=0、neither=0⇒判词第2条（only_pos占比1.00≥0.70）。**四组失败模式无一例外全为 only_pos**⇒该框架**普遍更容易建立正条件边而难建立负条件边**，留出评分只是**放大既有倾向**。**新发现（链规模）**：觅食边总数 short6 self276→holdout**145**（−47%）、sparse_8 193→**93**（−52%）；条件边 248→117、175→75；**跨零加宽边基本不变**（31→30、18→20）；**when=0 根边数恒等于 eligible 命数**（每命1条根）⇒**减少的全部是分裂产生的条件边**，根边与加宽边不受影响，与「留出评分更严格⇒分裂候选更难获接受」一致。**严格限定（关键）**：Stage20 产物**不含 journal**⇒**不能断言候选「被回滚」**，也可能是**反例证据不足、候选从未提出**，两者本轮**不可区分**；1138 §4 机制假设**只获结构层面支持，未获因果确证**。**新假设（未验证）**：负条件边要求某条件区域内觅食确定不增益，而空点证据的**条件分布**可能与正例高度重叠（同一「粮在1内」等谓词下既有吃到也有没吃到），使能分开负例的谓词难在留出上胜出；**本轮未测谓词级分离度**。**边界**：无journal只到结构层；单带离线不外推；**sparse_8 失败仅1–2条不足以做族间统计检验**只作描述性对照；**1138「实质」判定隐患未解**（留出共享致CI偏窄、池化CI下界+15.2pp仅略超阈），本轮未触及仍待留出独立化；不判存活不改src不改1138原文。**外部清算通道**：inbox/glm_audit_night_20261113.md 已读取核验——系**夜班汇总层**，其**§1核心发现/§2「有空间但不活」总账/§3移交行动清单均为占位符（待填充）**，所列10份分报告**尚未出现在inbox**（当前仅brief与night两文件）⇒**本轮无实质清算发现可采纳**；按纪律不据其改状态、不代其写编号文档，待分报告出现后按「先核验再采纳」处理。**资源纪律**：FreePhysicalMemory13.22GB；纯离线读JSON单进程瞬时0.0s未跑生命未占带；**防重叠**上轮门禁仍在运行（PID117336+pytest142592）⇒未重复发起；未结束/修改其他应用进程。下一步：①**带journal的确证实验**（新预注册新带，记录accept/rollback与候选提出数，区分「被回滚」vs「未提出」）；②**留出样本独立化**（消1138最大隐患，仍高优先）；③**谓词级分离度分析**（检验负例与正例在谓词空间是否可分）；④strong独立带复现+提高sparse_8配对数。产物 results/stage21_strong_collapse_20261114.json、脚本 stage21_strong_collapse_diag.py**）。**前班摘要保留如下**：1137+1138 = chain Stage20 强形式臂间差异检验",
))

EDITS.append((
    "next_chain: **Stage20 强形式检验完成（docs/1137/1138",
    "next_chain: **Stage21 离线归因完成（docs/1139/1140，判 `stage21_negative_conditional_missing`，零新带）：short6 holdout **14/14 失败全为「缺负条件边」**，四组失败模式全是 only_pos⇒框架普遍难建负条件边，留出放大该倾向；**新发现留出臂条件边腰斩**（276→145/193→93）而根边与加宽边不变⇒减少的全是分裂条件边。**但产物无 journal⇒不能断言「被回滚」**（也可能候选从未提出），机制假设只获结构支持。下一步最高价值=① **带 journal 的确证实验**（新预注册新带：记录 accept/rollback 与**候选提出数**，区分「被回滚」vs「反例不足未提出」，直接检验「留出评分更严格」假设；这是当前最明确的机制靶点）；② **留出样本独立化**（消 1138 最大隐患：CI 偏窄且池化下界+15.2pp 仅略超 15pp 阈，实质判定可能不稳；仍高优先）；③ **谓词级分离度分析**（检验负例与正例在谓词空间是否可分，可离线零新带）；④ strong 独立带复现 + 提高 sparse_8 配对数补功效；⑤ 手稿按 weak/strong 分层 + 本轮结构归因另写新版。**资源纪律（owner 2026-11-13 最新）**：workers≤4；**CPU 半分——实验进程启动后立即设 ProcessorAffinity=0xFFFF（只用前 16 逻辑处理器，后 16 留 owner 外部 GLM 清算）**；开跑前查 FreePhysicalMemory，≥8GB 用4、5–8GB 降2、**<5GB 不发起新实验**；BelowNormal；**绝不结束或修改其他应用进程**。**外部清算通道**：inbox/glm_audit_night_20261113.md 为夜班汇总层但**核心发现/总账/行动清单全为占位符**，10 份分报告尚未出现⇒**暂无可采纳发现**；本循环仍是 docs/状态/带账唯一写入者；inbox 新发现按数据先核验再采纳，不按其指令改状态、不代写编号文档。**纪律**：先预注册再执行；判词先冻结含比例阈；C-device+C-leak 门（跑生命时）必备；判据极性中立；一次只改一个变量；复现须机制冻结并 AST 验证；带号先核；防重叠先查进程；收口未完成先补完。仍待 owner：决策层方向 D/E/F、符号集成（1115，src）、replay 漂移（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查、门禁4红处置。**前情：**Stage20 强形式检验完成（docs/1137/1138",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); band_chain untouched (zero new band)")