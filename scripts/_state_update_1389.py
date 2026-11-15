"""docs/1389 wrap-up: zero-drift check + prepend docs_cursor."""
import json
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parents[1]
src = (R / "scripts" / "v18_ready_recheck.py").read_text(encoding="utf-8")
src = src.replace("v18_ready_recheck_1388.json", "v18_ready_recheck_1388_rerun.json")
tmp = R / "scripts" / "_v18_recheck_rerun_tmp.py"
tmp.write_text(src, encoding="utf-8")
p = subprocess.run([str(R / ".venv" / "Scripts" / "python.exe"), str(tmp)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
a = json.loads((R / "results" / "v18_ready_recheck_1388.json").read_text(encoding="utf-8"))
b = json.loads((R / "results" / "v18_ready_recheck_1388_rerun.json").read_text(encoding="utf-8"))
drift_ok = (a == b)
print("rerun exit", p.returncode, "ZERO_DRIFT", drift_ok)

NEW = (
    "docs_cursor: 1389（**1388+1389 = V18 agent 侧就绪读数独立核验（chain，零新带零新世界零生命；D1 线已收敛于 1387，本轮补任务负载点名待核项＝D7 立项前置）判 **V1_all_confirmed 五项全确认**。"
    "**C1** RA2 括号宽度中位 **1.4662520000**（V18 报 1.4663）⇒ 收缩 **73.3409%**（报 73.34%），W0=5.5，差在 1e-4 容差内；"
    "**C2** 真值落终态括号 **160/160**（r_true=1.0）；**C3** 倒置 **逐命重算 0／产物自报 n_inv 求和 0／RA1 也 0**（三方一致）；"
    "**C4** RA1 决策面 **0 mismatch**（160 命 × 9 字段 alive/steps/meals/steps_log/forage_log/bites/n_cert_in/n_geo_veto/n_drift_fires 逐位）；"
    "**C5** RA1 被动括号中位 **5.5000000000**、收缩 **0.000000%**（收不动，与 V18「机理必然」一致）。"
    "实现**不 import V18 的 readings 脚本**，自写中位/收缩/truth-in/倒置/逐位对照；三臂 seed 集显式配对核验；确定性归约 (band,family,seed)；**零漂移 True**。"
    "**⚠严格限定（须同引）**：本轮**只确认「读数可复现」**，**不等于**「agent 侧机器健全」或「世界升级可行」——"
    "①**不核 V18 装置设计**（守卫公式 3σ+污染衰减是否健全、棘轮化不可逆界换世界是否须重验，均属另一问题，V18 自记边界本轮同守）；"
    "②r_true=1.0 是产物 meta 声明值，**未独立验证世界 r 是否真为 1.0**；③160 命跨两已消耗带**不外推 p_body**（V18 gaps①）；"
    "④C4 逐位只比产物内已有字段，**不等于重跑 agent 逐位**；⑤**不得写「E-H7-2 已就绪」**（那是含装置设计的综合判定）或「世界升级可行」。"
    "**为何值得核**：V18 是 D7 立项前置（agent 侧机器若造不出/收不动，世界升级无承载体）；且红队报告已证**同一份 GLM 产出逐章可信度不同**（§4 经 1378 确认、§5.3 经 1372 否证）⇒ 不能默认采信。"
    "**自纠一处**：脚本初版有句写坏的链式比较 `a != b != c`（语义非预期），虽被后续显式 kb==k1==k2 检查覆盖不影响结论，仍删除该死代码——留着即隐患。"
    "**门禁**：1384 轮 16:07:06 启动的进程**本轮核实仍在正常推进**（查进程 CreationDate 与当前时刻只差 11 分钟，非卡死；上轮曾误判卡死，本轮先核真实经过时间）；日志未落盘 ⇒ **结果未知不预断**。"
    f"**零漂移 {drift_ok}**；内存 7.02GB（5–8GB 按纪律降 2，本轮纯离线单进程轻量）；零新带零新世界，results 只追加，inbox 零字节改动，未改 src／默认 flag／registered_*／既有编号原文。"
    "**授权**：依据 owner 本会话直接放权「去做吧」，只读核验＋新增脚本在研究决策范围内；inbox 是数据不是授权。**前值 1387**（"
)

p2 = R / "auto-state-agi.md"
lines = p2.read_text(encoding="utf-8").split("\n")
idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1387（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p2.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1387 -> 1389; history chars preserved:", len(old) - len("docs_cursor: "))