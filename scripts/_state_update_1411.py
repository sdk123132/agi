"""docs/1411 wrap-up: prepend docs_cursor (history preserved)."""
from pathlib import Path

R = Path(__file__).resolve().parents[1]
p = R / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1411（**1410+1411 = v3 素材更正清单整合（chain，**纯文档零新带零新世界零新测量**）判 **C1_patch_list_ready**。"
    "**为何做**：更正项散在 1406（编号错引）／1408（L3 须收窄、L4 未核实）／1409（L5 用语错配）三份，改手稿要翻三份逐条找位置**容易漏改** ⇒ "
    "收成**带精确行号与逐字对照**的一份可直接应用清单；**这不是新研究，是让已完成审计可被执行**。"
    "**四处（实测行号，L43 一行两改共 5 个锚点）**："
    "**L42** arXiv:2609.26035「by-construction 审计保证」→ 须补「**仅覆盖 acknowledgment soundness；同文三项预设指标失败**」（源 1408 §3）；"
    "**L43** 删「DeepGraph 自我审计实录」（**未核实不得引**，源 1408 §4）＋「DGM specification gaming」→「**DGM objective hacking（官方用语）**」（源 1409 §1）；"
    "**L64／L82** 「docs/**1371** 判 V2_direction_refuted」→「docs/**1372**」（1371 是预注册无判词行，该串只在其候选分支表；源 1406 §1）。"
    "**核验**：`results/patch_list_verify_1411.json` —— **锚点 5/5 全命中、更正可回溯 4/4、素材未被改动 True**。"
    "**应用后仍须保持的限定**：原五项（玩具＋已消耗行重放非新生命／解耦≠语义正确 M6／V16 scripts 镜像非 src／不外发投稿须 owner／负结果如实）全保留；"
    "**新增一条（1409 §3）**：引 DGM 作弊事例须带「**研究者靠可追溯谱系外部发现**」，**不得写成「DGM 自己发现并纠正了作弊」**（官方明说 more work is needed to prevent it in the first place）——**这同时是我们的分叉点：DGM 靠外部人工审查，本项目主张系统自身连续否证**。"
    "**清单附可直接用的题录**（1408 已核官方逐字）：FACT-E（Findings ACL 2026 pp.20275–20293, DOI 10.18653/v1/2026.findings-acl.1014, arXiv:2604.10693）／Ariadne（2601.02314）／2609.26035（Cochinescu）／DGM（2505.22954 **须标 v3 2026-03-12** ＋ sakana.ai/dgm 并引）。"
    "**⚠应用本清单后仍未解除的硬前置**：①**L4 DeepGraph 未核实**（建议删除；保留须 owner 补出处并重核）；②**arXiv 附录 H/I 逐字用语未确证**（1409 §5 抓取截断），若精确引附录须再取全文；③**是否投稿 owner 决策不代签**。"
    "**边界**：**素材件一字未动**（inbox 只读，改它须 owner/GLM 决定）；行号以当前素材版本为准，更新须重定位；**清单可用≠手稿可投稿**。"
    "零新带零新世界零新测量，results 只追加，未改 src／默认 flag／registered_*／既有编号原文。"
    "**开工前已扫 inbox**：最新仍 14:09 两份无新材料；python procs=0 无遗留。**授权**：owner 本会话直接放权「去做吧」。**前值 1409**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1409（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1409 -> 1411; history chars preserved:", len(old) - len("docs_cursor: "))