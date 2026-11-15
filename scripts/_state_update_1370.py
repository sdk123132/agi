"""One-off: prepend the 1369/1370 round to docs_cursor, preserving all history."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = ROOT / "auto-state-agi.md"
text = p.read_text(encoding="utf-8")
lines = text.split("\n")

NEW = (
    "docs_cursor: 1370（**1369+1370 = D1内缩+W6同位排除实测轮（chain，owner 本会话直接放权「去做吧」范围内）判 **A5_no_headroom**（预注册地板门命中，不计成败）。"
    "**核心反证：任务前提被实测否证**——基线同位流 IN **0/486**（不是「同位平凡通道占绝对多数」），"
    "根因 `max_dist(p)=1.000000000000001 > r=1.0`，超出 **+1.11e-15（约5ULP）**，200/200 抽样全判否、`==r` 一例都没有 ⇒ "
    "「1-ULP 翻转致同位误判为 IN」**方向相反**，舍入是把它挡在门外。"
    "**D1 内缩单独反而制造缺陷**：同位 0→**486**（全部变平凡自认证）、多点 7→**261**（判据整体放宽非单纯修数值）⇒ **D1 不单独启用**（预注册「发现新反证如实记录不硬上」）。"
    "**W6 才是有效件**：w6_only 与 both 同位均 0，both 下 food-12 三点锚（sep≈1.11668782）为真；"
    "**但验收锚形式满足不构成改进证据**（基线本就 0，无空间），故不判 A1、不主张采纳。"
    "四条件对照 base/margin_only/w6_only/both 同位 0/486/0/0、多点 7/261/7/261。"
    "**⚠自纠一处口径**：预注册写 δ=r·m32=0.004838572376311356，实现与实测 δ=r·(1−cos(π/32))=**0.004815273327803071**，两者不等（m32 是另一种裕度定义），契约锁 L5 专锁此区别；最小分离/δ 实测 **29.82 倍**（原估 51.7 倍按错 δ 算，一并更正）。"
    "**判据门三次 RED 保留不删**：v1 三变量全钉死判 tautology_always_true（我写错，常量算术非可满足性问题）→ v2 放开 r 仍恒真（前置条件把 ap/δ 钉成 r 线性函数）→ **v3 口径纠正判 criteria_screened_advisory 3/3**，如实标注 expected=tautology_always_true（D1 内缩本就是算术恒等式即确定性安全性质，硬套 healthy_reachable 属制度补丁④禁止的自加约束）；W6 两分支 sep>δ 与 sep≤δ 均 GREEN 可达非死代码，四变异体全抓。"
    "**硬规则1全套**：双 flag 默认关（cert_in_margin/cert_in_w6）、契约测试 **5 锁全过**（L1默认几何逐位/L2基线同位非IN/L3内缩制造平凡通道/L4W6去平凡保分离/L5δ常数区别）、默认分支逐位、**零漂移 True**（两次产物JSON全等）、两文件均不在 registered_artifacts.json。"
    "**⚠层级更正（重要）**：任务负载称 D1/D8「改 src 判据」，**实测认证 IN/OUT 判据不在 src**——src 无 cert_in/n_cert_in/认证区域实现，`ConvexRegion` 只在 `scripts/invariant_chain_agent.py:50`，IN 判据本体在 `scripts/certified_curiosity_agent.py:140` ⇒ **本轮落点是 scripts 层，不假称 src 判据已改**。"
    "**限定须同引**：判据单元级（只 hit 盘交、无 visibility flip 半平面）非全装置重跑、**不测存活不主张存活增益**（1210/1171 决策层否证不翻案）、A5 不计成败、δ 单值未做剂量扫描、未核 V16「4.29% ULP翻转率」与 V15「同位占绝对多数」原始装置故只报本装置不宣称推翻其全文。"
    "**建议不代签**：D1 不单独启用；W6 留默认关可选件但无空间证明收益故不主张采纳；若仍推 D1 须先换基线同位确实误判为 IN 的装置（外接多边形或不同 n_poly）否则是无空间施工。"
    "**另本轮完成 owner 直接授权的 GitHub 备份**：提交 d4a7c3c，push 407e756..d4a7c3c fast-forward 到 origin/main（owner 确认私有、只传代码与文档）；核验本地领先远端 0、**本次提交删除项 0**、新增 1181 文件、远端原有 30 个 logs/algo_lab 跟踪文件仍在（未 git rm）；logs/ 893MB 与 algo_lab/ 418MB 加入 .gitignore 仅本地保留磁盘未删；无凭据泄漏、无 results/inbox 泄漏、未 force push。"
    "零新带零新世界，未改 registered_*/既有编号原文。**前值 1368**（"
)

idx = None
for i, l in enumerate(lines):
    if l.startswith("docs_cursor:"):
        idx = i
        break
assert idx is not None, "docs_cursor line not found"
old = lines[idx]
assert old.startswith("docs_cursor: 1368（"), old[:40]
tail = old[len("docs_cursor: "):]          # "1368（...."
lines[idx] = NEW + tail
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor updated 1368 -> 1370; history preserved:", len(tail), "chars of old value kept")