"""One-shot bounded state patch for docs/1132 round (auto-state-agi.md).

Offline-correction round: zero new band, zero new lives (memory <5GB, owner rule
forbids new experiments) -> band_chain NOT touched.  Updates last_run /
docs_cursor / next_chain (3 anchors).  Refuses if any anchor is not unique.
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
    "last_run: 2026-11-13 下午班续43（chain，docs/1130–1131：**Stage17 跨命留出判别**",
    "last_run: 2026-11-13 下午班续44（chain，docs/1132：**更正——Stage17 崩塌是判据假象**（纯离线零新带零新生命）。**资源纪律**：开轮前查可用物理内存 **4.68GB<5GB**，按 owner 2026-11-13 指示**本轮不发起任何新实验**，只做离线分析；未启动实验进程、未结束或修改其他应用进程。判 `both_confounds_present_drop_not_attributable`——**混杂一（决定性）判据极性依赖**：旧判据只认「正边+when非空负边」，但根主张符号由首见证据决定，Stage17 先跑留出⇒根为负、条件子边为正=**镜像形态**被漏判；极性中立判据重算同批产物 **31/31=100%**（sparse_8 12/12、**short6 19/19**，全部 negRoot+posCond，posRoot+negCond=0）⇒**1131 的「12.9%崩塌」与「short6 归零」均为判据假象**。**混杂二链作用域同时改动**：Stage16 每命一链（learner 在 agent __init__）vs Stage17 每族一链累积（run_family 建一个 learner 传入 run_life，留出+20学习共享），文本核对四项全真⇒**两变量同时变，76.8%→12.9% 不可归因于跨命留出**，1131「乐观偏差撑起」归因证据不足。**不夸大**：100% 是弱命题（根与条件子边异号），31 命无一为双侧条件形态，**不得写成完整判别能力已确立**。产物 results/stage18_polarity_scope_20261113.json、脚本 stage18_polarity_scope_diag.py；不改 1129/1131 原文；src/装置一字未改；耗时 0.03s）。**前班摘要保留如下**：docs/1130–1131：**Stage17 跨命留出判别**",
))

EDITS.append((
    "docs_cursor: 1131（**1130+1131 = chain Stage17 跨命留出判别",
    "docs_cursor: 1132（**1132 = chain 更正：Stage17 崩塌是判据假象（纯离线零新带零新生命，只读 Stage17 产物+两份脚本文本；**不改 1129/1131 原文**硬规则4）判 `both_confounds_present_drop_not_attributable`。**资源纪律遵守**：开轮前 FreePhysicalMemory=**4.68GB<5GB**⇒按 owner 2026-11-13 指示**本轮不发起任何新实验**，纯离线（0.03s），未启动实验进程、未结束/修改其他应用进程。**混杂一（决定性）判据极性依赖**：docs/1128 判据只认「正区间边 + when 非空负区间边」，但根主张符号由**首见觅食证据**决定；Stage17 先跑留出命首步多为空点⇒**根为负**、反例分裂出的条件子边为**正**=镜像形态被漏判。**极性中立判据**（无条件根与有条件子边异号）重算同批产物：**31/31=100%**（sparse_8 12/12、sparse_short6 **19/19**；negRoot+posCond **31**、posRoot+negCond **0**）⇒**1131 的「条件分裂 12.9% 崩塌」与「short6 归零 0/19」均系判据假象**。实例：short6 末态根 C02 when=[] [-3.5,-1.0]，条件子边 C06 when=['粮在1内'] [23.0,25.0] sup95——正是按「粮在1内」区分吃到/没吃到。**混杂二链作用域同时改动**（文本核对四项全真）：Stage16 learner 建于 agent __init__ 且每命新建 agent⇒**per-life 链**；Stage17 run_family 建**一个** learner 传入 run_life，留出+20 学习命共享⇒**per-family 累积链**（journal accept19/roll428、15/302 印证）⇒**验证来源与链作用域两变量同时变**，**76.8%→12.9% 不可归因于跨命留出**，1131「乐观偏差撑起 76.8%」**归因证据不足**，乐观偏差是否存在**仍未测定**。**更正表（原文不改）**：1131 降幅归因作废、short6 归零作废、乐观偏差归因证据不足；1131 §5 自批判词过宽仍成立且更严重（还极性依赖）；1129「链有判别能力」的**降级理由不成立**但**也不得恢复为已确立**。**不夸大**：极性中立 100% 是**弱命题**（根与某条件子边异号），31 命**无一**为「正负边均带非空条件」的强形式⇒可写「留出评分下仍产生条件性区分（弱形式 31/31）」，**不可写「完整判别能力已确立」**。**下一步**：①判据改**极性中立+强弱两级**（weak=根与条件子边异号；strong=正负边均带非空条件），判词含**比例阈+bootstrap CI 下界+分族**；②**作用域单变量化**（先固定 per-life 链只改验证来源，再单独测 per-family 累积链）；③留出扩到≥30 命/族；④均须新预注册新带且**开跑前查内存<5GB 不发起**。**本会话第三次自我更正**（1126 度量缺陷→1131 乐观偏差归因→本轮判据极性+作用域混杂）；教训：判据须对首见证据符号不敏感、一次只改一个变量、正负结果都先质疑度量。产物 results/stage18_polarity_scope_20261113.json、脚本 stage18_polarity_scope_diag.py**）。**前班摘要保留如下**：1130+1131 = chain Stage17 跨命留出判别",
))

EDITS.append((
    "next_chain: **⚠ Stage17 跨命留出后判别大幅退化（docs/1130/1131",
    "next_chain: **⚠⚠ Stage17「崩塌」已查明为判据假象（docs/1132，判 both_confounds_present_drop_not_attributable）：极性中立判据下 **31/31=100%**（short6 19/19，非归零），旧判据漏判镜像形态（根负+条件正）；且**链作用域 per-life→per-family 同时改动**⇒76.8%→12.9% **不可归因于留出**，1131 乐观偏差归因证据不足。**100% 属弱命题**（根与条件子边异号），强形式（正负边均带条件）0 命，**不得称完整判别能力已确立**。下一步最高价值=① **判据改极性中立 + 强弱两级 + 比例阈/CI/分族**，并**作用域单变量化**（先固定 per-life 链只改验证来源：同命 vs 跨命留出；再单独测 per-family 累积链），留出≥30 命/族；新预注册新带；② 独立带复现（硬规则3）；③ 修复接线上重跑 1112 最小闭环；④ 手稿整体重审（C4 成因开放；**1129 的 76.8% 与 1131 的 12.9% 均不可直接引用**，须以修好判据后的读数为准）。**资源纪律（owner 2026-11-13）**：workers≤4；开跑前查 FreePhysicalMemory，≥8GB 用 4、5–8GB 降 2、**<5GB 本轮不发起新实验**（本轮 4.68GB 故纯离线）；实验进程低于正常优先级；**绝不结束或修改其他应用进程**。**纪律**：先预注册再执行；C-device+C-leak 门必备；判据须极性中立且含比例阈与 CI；一次只改一个变量；对自家正负结果都先质疑度量（本会话已三次自我更正）。仍待 owner：决策层方向 D/E/F、符号集成（1115，src）、replay 漂移（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查、门禁4红处置。**前情：**⚠ Stage17 跨命留出后判别大幅退化（docs/1130/1131",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); band_chain untouched (zero new band)")