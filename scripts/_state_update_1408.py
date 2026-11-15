"""docs/1408 wrap-up: prepend docs_cursor (history preserved)."""
from pathlib import Path

R = Path(__file__).resolve().parents[1]
p = R / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1408（**1407+1408 = §2.10 新增外部文献逐条核实（chain，**只读查新未外发**，零新带零新世界）判 **T2_errors_found**。"
    "**为何做**：1406 标记的**投稿前硬前置**；实测这些标识在 docs/ 中只出现于 1406（我刚写的审计件）⇒ **从未核实**；"
    "本仓库有查新查出错的真先例（1177/1179 编号月份不符、deKleer 标题须更正）⇒ 不能默认新条目可靠。"
    "**逐条结果（官方页面为真值）**："
    "**L1 FACT-E ✅确认**——Sun/Zuo/Xie/Gao/Gong/Ma 2026, Findings of ACL 2026, **pp.20275–20293**, San Diego, DOI 10.18653/v1/2026.findings-acl.1014, arXiv:2604.10693；"
    "**L2 Project Ariadne ✅确认且转述准确**——arXiv:2601.02314, Sourena Khanzadeh, 2026-01-05，摘要原文确含 **\"Reasoning Theater\"**、Causal Decoupling、violation density ρ 至 **0.77**、Ariadne Score；"
    "**L3 arXiv:2609.26035 ⚠存在但表述须收窄**（见下）；"
    "**L4 DeepGraph 自我审计实录 ❌未找到** ⇒ **记未核实、投稿前不得引**（返回的是 Deep Graph Anomaly Detection 综述等不相关条目；**不推定不存在**）；"
    "**L5 DGM ⚠原文确认**（arXiv:2505.22954 v1 2025-05-29／**v3 2026-03-12**，引用须标版本；SWE-bench 20.0→50.0%、Polyglot 14.2→30.7%）**但摘要未提 specification gaming** ⇒ 须查全文定位，本轮只到摘要级；"
    "L6 §2.5–2.9 沿用 1337 骨架已在 1325 核过不重核。"
    "**⚠L3 最重要更正**：素材概括为「by-construction 审计保证」，**原文口径窄得多**——该保证**仅指 acknowledgment soundness 一项**（真实模型 100%），"
    "**同文明说 expression-fidelity／contradiction-separation／provenance margins 三项预设指标 fail**，manipulation 结果 **selection-dependent**，按 60 facts 聚类时两判据仍未解决；"
    "作者自记 supported conclusions 仅限三项 ⇒ **手稿须写「其 by-construction 保证仅覆盖 acknowledgment soundness；同文报告三项预设指标失败」**，"
    "**这与本项目四不变量只保记账级高度同构，是 §2.10 最有力同路人证据，但必须如实带其失败项否则是选择性引用**。"
    "**投稿前硬前置状态更新**：§2.10 题录核实**完成 4/6**（L4 未核实、L5 须查全文）；**1406 的编号错引 1371→1372 仍待改**；是否投稿仍是 owner 决策不代签。"
    "**限定须同引**：只读查新**未把本仓库任何内容发给外部服务**；以 arXiv abs／ACL Anthology 官方页面为真值；**未找到≠不存在**；L5 只到摘要级；不改素材件与 v0–v2／v8 原文；**核实通过≠手稿可投稿**。"
    "零新带零新世界零新测量，results 只追加，inbox 零字节改动，未改 src／默认 flag／registered_*／既有编号原文。"
    "**开工前已扫 inbox**：最新仍 14:09 两份无新材料；python procs=0 无遗留。**授权**：owner 本会话直接放权「去做吧」＋负载明列「§2.10 题录核实与补引」为待办。**前值 1406**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1406（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1406 -> 1408; history chars preserved:", len(old) - len("docs_cursor: "))