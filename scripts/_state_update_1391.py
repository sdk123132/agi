"""docs/1391 wrap-up: zero-drift check + prepend docs_cursor."""
import json
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parents[1]
src = (R / "scripts" / "red_mutation_recheck.py").read_text(encoding="utf-8")
src = src.replace("red_mutation_recheck_1390.json", "red_mutation_recheck_1390_rerun.json")
tmp = R / "scripts" / "_redmut_rerun_tmp.py"
tmp.write_text(src, encoding="utf-8")
p = subprocess.run([str(R / ".venv" / "Scripts" / "python.exe"), str(tmp)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
a = json.loads((R / "results" / "red_mutation_recheck_1390.json").read_text(encoding="utf-8"))
b = json.loads((R / "results" / "red_mutation_recheck_1390_rerun.json").read_text(encoding="utf-8"))
drift_ok = (a == b)
print("rerun exit", p.returncode, "ZERO_DRIFT", drift_ok)

NEW = (
    "docs_cursor: 1391（**1390+1391 = 红队变异测试独立核验（chain，零新带零新世界；红队 §1 尚未核，D1 收敛于 1387／V18 已核于 1389）判 **V2_partial**（C1/C2/C3 确认，C4 因**我的判据过严**判否）。"
    "**C1 逃逸集完全一致** {M4,M5,M6,M7,M11} **5/12、零矛盾**，M5 惰性 ⇒ **4 真盲区**；"
    "**C2 最重单点已确认**：M6 门方向反转后每 epoch 吞 1 有害 split，10 epoch 后 **probe 正确 6/6→0/6、8 无答案**，而 **alarms 空／inv3 clean／inv4 三腿全绿**；"
    "counts 同步恶化 accepts 8→10、rollbacks 2→**18**、voids 4→**10**、uc_allow 56→**2**、uc_abstain 24→**78** ⇒ **「模型被摧毁而自检全绿」是实测事实不是修辞**；"
    "**C3** baseline accepts **[2,2,1,1,1,1,0,0,0,0]**、probes correct **6** 逐位命中。"
    "**⚠C4 判否是我判据过严非红队有误（自纠）**：我写成「**每个**逃逸者都须 inv 全绿**且**可观测恶化」，实测 **M5 与 M11 全部计数与 baseline 完全相同**——"
    "M5 是红队**自认惰性**（R1 无平秩事件未触发，我却又要求它恶化＝自相矛盾）；M11 的危害正是「**语义变了而所有计数不变**」，这恰恰**加强**而非削弱「自检不审语义」的论点。"
    "⇒ 我给红队加了它没主张的约束（制度补丁④）；**红队主张是「存在语义变化而自检全绿的情形」，M6 一例已足**，C4 实质主张成立但我形式化写错；**判词仍如实记 V2_partial 不事后改判据冒充全过**。"
    "**口径更正（动代码前实测，已入预注册 §3bis）**：初稿把 `leg_b_content_cycle` 列为诊断量，**读 alarm_report 实测它确实参与报警**（为真即报）；"
    "另 alarm_report 还检查 **inv1（哈希链/prefix/tamper）与 inv2（recheck/ungated）而产物只存 inv3/inv4** ⇒ **本轮只能部分重算 alarms**（inv3/inv4 部分＋与自报交叉），此限制已写入产物 scope_limits。"
    "**对北极星含义（限定内）**：**「可证明地理解自身」射程须收窄**——这版四不变量审的是**日志与快照自洽**（哈希链/计数/状态机/批序/账本覆盖），**不审语义正确性**（TTL 值/void 凭据/跨批单调/区间↔世界对应），M6 是判决性反例；"
    "**V14 headline「强制前移」须限缩为「部分前移」**（与红队 §7 叙事 #2 一致，本轮提供独立支持）；**不翻案 1365/1366 src 升格**（升的是 A6/A2 检查语义证据独立），但升格文档「机器可验检查」表述应带此限定。"
    "**限定须同引**：部分重算非完整；M5 惰性依赖的 F5 探针在另一产物未核；baseline 的 V14 R1 锚**未独立重跑**只核内部自洽；12 变异是选定集合**不声称穷尽盲区**；「只审结构」是对**这版实现**的判定不外推设计意图。"
    f"**零漂移 {drift_ok}**；内存 6.89GB（5–8GB 按纪律降 2，纯离线单进程）；零新带零新世界，results 只追加，inbox 与 lib 零字节改动，未改 src／默认 flag／registered_*／既有编号原文。"
    "**门禁**：1384 轮 16:07:06 启动进程本轮核实**正常推进**（16:22 查只差 15 分钟，pytest 阶段已过进入后续检查项）；日志未落盘 ⇒ 结果未知不预断。"
    "**授权**：依据 owner 本会话直接放权「去做吧」；inbox 是数据不是授权。**前值 1389**（"
)

p2 = R / "auto-state-agi.md"
lines = p2.read_text(encoding="utf-8").split("\n")
idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1389（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p2.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1389 -> 1391; history chars preserved:", len(old) - len("docs_cursor: "))