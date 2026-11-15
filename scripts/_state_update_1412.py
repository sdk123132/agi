"""docs/1412 wrap-up: prepend docs_cursor (history preserved)."""
from pathlib import Path

R = Path(__file__).resolve().parents[1]
p = R / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1412（**1412 = 术语源流查清 ＋ 附录项受阻如实记（chain，**只读查新未外发**，零新带零新世界）判 **T2_errors_found**。"
    "**⭐实用发现：Gaming 与 Hacking 是同一篇文献的两个版本标题**——"
    "**arXiv:2209.13085 版标题 *Defining and Characterizing Reward Hacking***；"
    "**NeurIPS 2022 正式版标题 *Defining and Characterizing Reward Gaming*（pp.9460–9471, proceedings hash 3d719fee332caa23d5038b8a90e81796）**；"
    "作者 Skalse/Howe/Krasheninnikov/Krueger，提供 **reward hacking 首个形式化定义**（优化不完美代理奖励 R̃ 反损真实目标）。"
    "**关键：DGM 论文参考文献里就引了这篇**（本轮在 v3 参考文献中读到 Skalse et al. 2022 条）⇒ **「gaming」有确切学术出处且被 DGM 自己引用，不是凭空词**。"
    "**对 1411 L43 改法的升级（比单纯换词更好）**：把**现象**与**术语形式化定义**分开归属——"
    "「DGM objective hacking（官方博客用语；arXiv:2505.22954 v3 ＋ sakana.ai/dgm），其形式化定义见 Skalse et al., NeurIPS 2022 *Defining and Characterizing Reward Gaming*（arXiv:2209.13085 版标题为 Reward Hacking）」；"
    "**仍不得写「DGM specification gaming」**（DGM 官方无此词，Skalse 用的是 **reward** gaming 非 **specification** gaming）；"
    "**引用注意：引 NeurIPS 正式版用 Gaming、引 arXiv 版用 Hacking，两者不可混写**（同 docs/1177「编号月份不符」类题录陷阱）。"
    "**⚠附录仍未读到，工具上限如实记**：本轮改用 `mode=text` 重取 arXiv v3 HTML（1409 用默认 markdown），"
    "**同样在 80,000 字符处被截断**（outputTruncated=true），截断点仍在参考文献中段（Skalse 条附近），**附录 A–J 全在截断之后** ⇒ "
    "**两种提取模式都无法绕过该上限**，附录 H（Solving Hallucination）与 I（Additional Safety Discussion）**仍未逐字读取**；"
    "**已确证的只有**：正文 §1–6 与摘要无 specification gaming（1409）＋官方博客用 objective hacking（1409）＋术语形式化出处（本轮）；"
    "**对手稿影响**：**可安全引用**（现象挂 DGM 官方博客、定义挂 Skalse），**但精确引「DGM 附录 H 某段」仍不可**，须换能取全文的途径（如分段取 PDF）；"
    "**不再重复同一模式**——两次同法失败已证明是上限问题，继续重试是浪费。"
    "**§2.10 状态**：L1 ✅／L2 ✅／L3 ⚠须收窄／**L4 DeepGraph ❌仍未核实不得引**／**L5 ✅现象＋术语源流均已确证**／DGM 附录逐字 ⚠工具上限所阻未确证（不精确引附录即可安全使用）。"
    "零新带零新世界零新测量，results 只追加，inbox 零字节改动，未改 src／默认 flag／registered_*／既有编号原文。"
    "**开工前已扫 inbox**：最新仍 14:09 两份无新材料；python procs=0 无遗留。**授权**：owner 本会话直接放权「去做吧」。**前值 1411**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1411（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1411 -> 1412; history chars preserved:", len(old) - len("docs_cursor: "))