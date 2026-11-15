"""docs/1413 wrap-up: prepend docs_cursor (history preserved)."""
from pathlib import Path

R = Path(__file__).resolve().parents[1]
p = R / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1413（**1413 = L4「DeepGraph 自我审计实录」定案（chain，**只读查新未外发**，零新带零新世界）判 **T3_not_found_confirmed**。"
    "**两种检索假设都无匹配**：1408 按**学术论文**查（DeepGraph self-audit LLM agent audit trail paper）❌；"
    "**本轮换假设按工程记录/博文查**（「实录」措辞暗示非论文；中文关键词 \"DeepGraph\" AI agent 自我审计 实录 博客 工程记录）❌ "
    "⇒ **这是与 1408 不同的检索路径不是重复劳动**。"
    "**同名项已逐一排除**：DeepGraph 图变换器（北大×微软 Graphormer 深度瓶颈）／DeepGraph「选中即问」（知识图谱语义查询工具）／"
    "DeepGraph 课题组（贵州师大欧卫华团队，离散点异常检测）／Deep Graph Anomaly Detection 综述（TKDE 2025）／Deep Graph MCP Integration（代码依赖分析）"
    "⇒ **「DeepGraph」是被多方复用的名字，但没有一个对应「AI agent 自我审计实录」**。"
    "**定案与建议：从 §2.10 删除该条**（1411 L43 改法已含此建议，本轮补足证据）——"
    "理由①投稿引用必须可溯源，查不到出处是**学术诚信风险**比少一条引用严重；②§2.10 论点已有**四条扎实支撑**（FACT-E／Ariadne／2609.26035／DGM objective hacking ＋ Skalse 形式化定义）**删它不削弱论证**。"
    "**仍保留余地：不断言它不存在**——若 owner/GLM 有准确出处（URL/DOI/完整标题）**补出后重核即可加回**；本轮结论是「查不到」不是「不存在」。"
    "**⭐§2.10 硬前置全部收口**：L1 ✅题录齐／L2 ✅\"Reasoning Theater\" 原文可引／L3 ✅存在但表述须收窄／**L4 ✅定案建议删除**／L5 ✅现象＋术语源流均确证／DGM 附录逐字 ⚠工具上限所阻（不精确引附录即可安全使用）"
    "⇒ **文献核实工作至此全部有结论**；**剩余唯一动作是应用 1411 四处更正**（含本轮补强的 L43），**属 owner/GLM 决定，本循环不代改素材件**。"
    "**方法论小结**：1408 判「未核实」时未直接建议删除是对的（当时只查一种假设）；**本轮换假设再查后才定案**——"
    "**先穷尽合理检索路径再给处置建议**，既不一次查不到就判死刑，也不无限重试同一路径（1412 附录项已记「两次同法失败即停止」）。"
    "零新带零新世界零新测量，results 只追加，inbox 零字节改动，未改 src／默认 flag／registered_*／既有编号原文。"
    "**开工前已扫 inbox**：最新仍 14:09 两份无新材料；python procs=0 无遗留。**授权**：owner 本会话直接放权「去做吧」。**前值 1412**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1412（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1412 -> 1413; history chars preserved:", len(old) - len("docs_cursor: "))