"""One-off: prepend the 1377/1378 round to docs_cursor, preserving all history."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = ROOT / "auto-state-agi.md"
lines = p.read_text(encoding="utf-8").split("\n")

NEW = (
    "docs_cursor: 1378（**1377+1378 = H4 红队重算独立核验（chain，零新带零新世界，owner 直接「继续」）判 **V1_all_confirmed**。"
    "**四项全命中**：C1 move 臂A ttl3 杀真 **1283/1309=98.01%** 逐位；C2 事实层杀真 **18/122=14.75%** 逐位；C3 forage 三臂杀真 **[40,55,6]** 逐位；"
    "C4 全量 **128k 行**（move 48383+forage 79518）字段自洽 **0 失配**（fact_move/fact_forage/ttl3/in_interval/不可计算全 0）。"
    "实现**不 import 红队脚本**，自写聚合＋二维区间判定（TOL=1e-9，能量∧完整性）；确定性归约 (arm,band,seed,step,edge_id)；**零漂移 True**。"
    "**C3 增量判定：H4 散文「40/56/8」是孤立离群值**——H4 自身 crosstab、行级语义、红队重算、本轮独立重算**四方一致 40/55/6**（forage B 差 1、C 差 2）⇒ 引用取 40/55/6；建议 H4 补更正节（不改原文硬规则4），本轮不代写。"
    "**与已有核验关系**：1297 已核 H4 一轮，本轮是对红队重算的再核验（二手核验），增量在 C3 四方交叉与 C4 全量行级自洽，不重复计功。"
    "**红队 §4 置信升级可作可信二手证据（须带双标注）；但 §5.3 已被 1372 否证 ⇒ 同一报告逐章可信度不同，逐章核验纪律再次被证明必要**。"
    "**下游含义（限定内）**：H4 承重读数站得住，V14/V16 引用部分不动摇；1365/1366 升格证据基础未受损（升格限定不变：默认关未接线非定理已证）；「9.08%→0.065%」两端分母不同基口径注继续有效（本轮未重核该条）。"
    "**限定**：只核红队 §4 四项，不核 H4 装置设计，不声称 H4 全部结论已核验、不声称红队报告整体可信、不据本轮加固 src 升格。"
    "**门禁复跑（确认 1376 修复后 tests 转绿）仍在后台，日志未落盘 ⇒ 结果未知不预断**，落盘后补记。"
    "零新带零新世界，results 只追加，inbox 零字节改动，未改 src/registered_*/既有编号原文。**前值 1376**（"
)

idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1376（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1376 -> 1378; history chars preserved:", len(old) - len("docs_cursor: "))