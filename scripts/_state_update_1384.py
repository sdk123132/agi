"""docs/1384 wrap-up: zero-drift check + prepend docs_cursor (history preserved)."""
import json
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parents[1]
src = (R / "scripts" / "cert_n_sensitivity_probe.py").read_text(encoding="utf-8")
src = src.replace("cert_n_sensitivity_1383.json", "cert_n_sensitivity_1383_rerun.json")
tmp = R / "scripts" / "_cert_nsens_rerun_tmp.py"
tmp.write_text(src, encoding="utf-8")
p = subprocess.run([str(R / ".venv" / "Scripts" / "python.exe"), str(tmp)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
a = json.loads((R / "results" / "cert_n_sensitivity_1383.json").read_text(encoding="utf-8"))
b = json.loads((R / "results" / "cert_n_sensitivity_1383_rerun.json").read_text(encoding="utf-8"))
drift_ok = (a == b)
print("rerun exit", p.returncode, "ZERO_DRIFT", drift_ok)

NEW = (
    "docs_cursor: 1384（**1383+1384 = 认证 IN 判据边数敏感性诊断（chain，1382 数据浮现的新问题；零新带零新世界）判 **S2_criterion_shape_defect**——"
    "**本轮最重要发现，比找空间重得多：判据问错了问题**。"
    "**读数**：固定 ρ=1/inscribed/half 只改 n_poly，同一批 126 条多点流（257 查询点）——**解析真值覆盖恒为 257 完全不随 n 变**，"
    "**区域面积随 n 单调增 1.620646→1.864981**（符合内接多边形趋近真盘的几何），**判据 IN 却 128→32→7→1→2→1 与几何方向相反**，累计 **1375 处**与解析不一致。"
    "**根因**：`ConvexRegion.max_dist(p)`（invariant_chain_agent.py:112）返回**区域最远顶点到 p 的距离**，故判据 `max_dist<=r`（certified_curiosity_agent.py:140）问的是「**可行域最远顶点是否在 r 内**」，"
    "而认证 IN 应问「**资源所有可能位置是否都在 r 内**」即「可行域 ⊆ disk(p,r)」——**两者在可行域是盘交集时不等价**；n 越大交集越接近真盘、最远顶点越接近 r、浮点越易超 r ⇒ **精度越高认证越少**的反常由此解释。"
    "**最小见证（独立构造，比统计更干净）**：两个**真实分离**中心相距 **0.6**（≫δ=0.0048）、查询点就在其中一个上（**本该认证**）——n=8 max_dist=1.000000000000000 判 True；"
    "**n=32/256 max_dist=1.000000000000001 判 False，而解析覆盖三者全 True** ⇒ **真分离通道被误杀，方向与 1370 相反的新缺陷**（1370 是同位平凡自认证，W6 治那个、治不了这个）。"
    "**与已有结论关系（不推翻是补充）**：1370 A5 不改（同位 0 的直因是 max_dist 超 r，本轮给更深根因）；1382 不改但**其「空间」获更准解释——不是认证需求的空间而是判据缺陷在不同 n 下的表现差异**，故 1382「不建议采纳任何配置」**得到加强**；1370「W6 才是有效件」仍成立但治不了本轮误杀。"
    "**⚠诚实边界**：`max_dist<=r` **可能是有意的保守设计**（宁可少认证），本轮**未查设计文档确认意图**故判词表述为「形状与语义不匹配」**不断言是编程错误**；但即便如此「保守程度随 n 增大而恶化（257→1）」仍是缺陷。另 1375 处不一致**含边界 ULP 贡献**（解析用 tol=0、判据用计算 hypot），但最小见证证明**存在非边界的真分离被否决**。OUT 侧未核故**不称认证框架整体不健全**。"
    "**建议不代签**：修法方向＝IN 改问「可行域 ⊆ disk(p,r)」（顶点最大距离加容差或支撑函数），但**改判据即改基线**须另轮预注册＋默认关 flag＋默认分支逐位＋两带复现；**本轮不改任何代码**；"
    "**D1 内缩仍不单独启用且本轮说明内缩治不了形状缺陷**（内缩只移动顶点不改「问最远顶点」这件事）；**建议 owner 把本缺陷排在 D1 之前**（它使真分离被误杀，直接冲击北极星「可证明地理解自身」）。"
    f"**零漂移 {drift_ok}**；内存实测 7.16GB（5–8GB 区间按纪律降 2，本轮纯离线单进程轻量）；零新带零新世界，results 只追加，未改 src／默认 flag／registered_*／既有编号原文。"
    "**授权说明**：本轮依据 owner 本会话直接放权「去做吧」，纯离线只读诊断＋新增脚本在研究决策范围内；台账 D-2026-11-15-02 非本循环所写不作新授权。**前值 1382**（"
)

p2 = R / "auto-state-agi.md"
lines = p2.read_text(encoding="utf-8").split("\n")
idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1382（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p2.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1382 -> 1384; history chars preserved:", len(old) - len("docs_cursor: "))