"""docs/1400 wrap-up: zero-drift check + prepend docs_cursor."""
import json
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parents[1]
src = (R / "scripts" / "bracket_ratchet_verify.py").read_text(encoding="utf-8")
src = src.replace("bracket_ratchet_verify_1399.json", "bracket_ratchet_verify_1399_rerun.json")
tmp = R / "scripts" / "_ratchet_rerun_tmp.py"
tmp.write_text(src, encoding="utf-8")
p = subprocess.run([str(R / ".venv" / "Scripts" / "python.exe"), str(tmp)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
a = json.loads((R / "results" / "bracket_ratchet_verify_1399.json").read_text(encoding="utf-8"))
b = json.loads((R / "results" / "bracket_ratchet_verify_1399_rerun.json").read_text(encoding="utf-8"))
drift_ok = (a == b)
print("rerun exit", p.returncode, "ZERO_DRIFT", drift_ok)

NEW = (
    "docs_cursor: 1400（**1399+1400 = 括号棘轮不可逆性验证（chain，零新带零新世界零新命；补 1389/1396 标记的未核项）判 **K1_ratchet_confirmed**。"
    "**三条命题全零违反**：**C1 单调收缩**——700 条 upd_log 中 **lo 从未下降（0）、hi 从未上升（0）**；"
    "**C2 漂移不重置**——**380 次 TRIG_NOTE（note=drift_trigger_no_reset_v4）前后端点完全不变（0 变化）**；"
    "**C3 终态一致**——160 命 upd_log 末条 lo/hi == lo_final/hi_final **零不一致**。"
    "⇒ **区间只收不张，棘轮不可逆确证**；且漂移触发本是「重新张开」的自然时机却也不重置 ⇒ **不可逆是 v4 刻意设计而非疏漏**。"
    "**更新类型分布**：M 193／H 123／TRIG_NOTE 384；**31 命无任何更新**（括号停在先验）。"
    "**⚠分母口径查清（制度补丁②）**：TRIG_NOTE 共 384 但只比对 380——查明 **4 条是各自命的首条记录无前驱可比**（seed 12/31/17/21，t=102~104），"
    "且这 4 条端点**都是原始先验 [0.5,6.0]** ⇒ 这些命首次漂移前从未更新括号，与不可逆一致，**无遗漏**。"
    "**比对方法**：**精确相等/不等，不引入容差**（避免 1387「放宽同界当真值」错误）。"
    "**对已有结论的影响**：**1389 自记「棘轮化后无效界不可逆」从声明变为实测**；**1396「先解决括号如何在 r 漂移后重新张开」的建议获机制层支持**（不是撤回——预留的 K2 翻案分支未命中）。"
    "**限定须同引**：①本装置**世界 r 恒为 1.0**，漂移触发来自其他信号 ⇒ 本轮验的是**棘轮实现**，**不是 r 真变时的行为**；②不可逆**可能是刻意设计非 bug**；③不重复 1396 的脆弱性读数只验机制；④零新带零新世界零新命，只读归档日志。"
    "**D7 含义**：1394 立项件的三臂设计若要在 r-free 世界跑，**必须先给括号加「重新张开」机制**，否则 r 一变就永久失效（1396 静态曲线 + 本轮机制证据双重支持）。"
    f"**零漂移 {drift_ok}**；内存 6.87GB（5–8GB 按纪律降 2，纯离线单进程）；results 只追加，inbox 零字节改动，未改 src／世界装置／默认 flag／registered_*／既有编号原文。"
    "**本轮遵守 1398 流程规则**：未在门禁运行期间写文档（本轮无门禁进程在跑，开工前实测 python procs=0）。"
    "**授权**：owner 本会话直接放权「去做吧」。**前值 1398**（"
)

p2 = R / "auto-state-agi.md"
lines = p2.read_text(encoding="utf-8").split("\n")
idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1398（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p2.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1398 -> 1400; history chars preserved:", len(old) - len("docs_cursor: "))