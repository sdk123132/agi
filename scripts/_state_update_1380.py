"""One-off: prepend the 1379/1380 round to docs_cursor, preserving all history."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = ROOT / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1380（**1379+1380 = D5 离线门诊断（**主线**，近五轮均 chain 本轮补主线欠账；零新带零新世界）判 **G1_gate_fails_upper_bound ⇒ 建议不耗带 5700000–5700979+5750000**。"
    "**为何不能直接用 +43 过门**：H5 的 +43 是 **U1 注入 footing 上的构造性上界**（1341 §5），分量 discovery_timing +19（纯注入＝oracle 知识不可部署）／rhythm_commitment +24（在已知全部资源位置上测得）／path_choice −58（已除名）⇒ 拿它过 +1.5/80 门等于让 oracle 知识冒充可部署增益。"
    "**独立重算先立信度**：自写配对聚合不 import H5 analyze，U1 vs base **114/95/+19**、U2 vs base **138/95/+43** 与 H5 自报**逐位吻合**，800 命三臂 seed 全配对，**零漂移 True**。"
    "**装置口径更正**：产物 801 键中第 801 是 `_meta`（真实 800 命）；R1/R3 计数在 `h5` 子字典非顶层（预注册初稿按顶层写，实测后更正）。"
    "**核心读数**：R3 从未触发层 n=317 clo43/reg38/**net+5**；R3 触发层 n=483 clo95/reg57/**net+38** ⇒ 节律净收益 **38/43≈88% 集中在需已知目标的子集**（R3 触发＝有已知满罐目标＝依赖注入）。"
    "**去注入乐观上界**＝无 R3 层 5/317 线性外推 800 命＝**12.62 < 门槛 15.0**（+1.5/80×800）⇒ **离线门不过**；且该上界是**乐观口径**（无 R3 层本身被选择过），真实余量可能更低。"
    "**跨带稳定性（本轮新增证据）**：6 带净 **[+7,+2,−5,+18,+1,+20]**——**一带为负**（confirm3800000 −5）、**两带 near-zero**（+2、+1，其中 ds1030_5000000 是 240 命大带却只 +1）、**+43 中的 +38 来自两个带**（ds1030_4400000 +18 与 enum1026_s2 +20）⇒ 即便有注入的乐观条件下节律收益也**不跨带稳定**，进一步支持不耗带。"
    "**⚠严格限定（须同引）**：①**未跑去注入臂 ⇒ 没有测到任何可部署增益**，本轮只判「是否值得耗带」；②R3 分层是**观测性非随机化**，R3 触发与命质量正相关，**分层差不是因果效应**；③线性外推假设无 R3 层难度与全集相同**该假设不成立**（选择效应）；④R1 无已知目标时也可能不触发故真实余量可能更低；⑤800 命跨 6 带**不是硬规则3意义的两独立带复现**；⑥零回归判据在此效应族失效（U2 仍 95 回归）是 owner 待决项本轮不改判据。"
    "**建议不代签**：不耗带；**B 单臂不判否证**（无去注入实测臂，若 owner 仍要验须先造去注入臂＝新装置工作）；与 v0.16 K=3 关系未验（1341 §4 第4点）。"
    "**与 H3 关系**：H3 证伪的是「吃完就走」节律承诺（−526），本轮问**罐节律 R1/R3 是不同机制**，不重复 H3 否证也不因 H3 预判 B 臂必负——本轮结论来自 R3 依赖结构与跨带分布，是独立证据。"
    "**门禁复跑（确认 1376 修复后 tests 转绿）仍在后台，日志未落盘 ⇒ 结果未知不预断**。"
    "零新带零新世界，results 只追加，inbox 零字节改动，未改 src/registered_*/既有编号原文。**前值 1378**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1378（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1378 -> 1380; history chars preserved:", len(old) - len("docs_cursor: "))