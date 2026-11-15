"""docs/1396 wrap-up: zero-drift check + prepend docs_cursor."""
import json
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parents[1]
src = (R / "scripts" / "d7_floor_probe.py").read_text(encoding="utf-8")
src = src.replace("d7_floor_probe_1395.json", "d7_floor_probe_1395_rerun.json")
tmp = R / "scripts" / "_d7floor_rerun_tmp.py"
tmp.write_text(src, encoding="utf-8")
p = subprocess.run([str(R / ".venv" / "Scripts" / "python.exe"), str(tmp)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
a = json.loads((R / "results" / "d7_floor_probe_1395.json").read_text(encoding="utf-8"))
b = json.loads((R / "results" / "d7_floor_probe_1395_rerun.json").read_text(encoding="utf-8"))
drift_ok = (a == b)
print("rerun exit", p.returncode, "ZERO_DRIFT", drift_ok)

NEW = (
    "docs_cursor: 1396（**1394+1395+1396 = D7 立项件补欠账 ＋ 地板探针（chain，零新带零新世界零新命）。"
    "**①1394 D7 立项预注册（实测从未有过，补真实欠账非铺量）**：三臂设计 A r-pinned 基线／B r-free+括号(RA2)／**C r-free 无括号**——"
    "**C 臂是设计要点**，缺它则 B 的差异同时含「世界变难」与「括号有用」两因素**不可归因**（补丁④）；"
    "世界升级两候选 **W1 per-resource r_i（代理建议先行，最小改动且与相位调度解耦）／W2 时变 r(t)**，**两者都触及 registered_artifacts 须 owner 确认显式重冻**；"
    "**主端点建议改认证健全性（误认证率）而非存活**——因 1387 已证现行 IN 侧误认证为 0，**r 真变后是否仍为 0 才是本实验的问题**；判词树冻结 R1 括号有价值／R2 差异全来自世界变难／**R3 不健全（最重，优先报）**／R4 无空间／R5 装置错。"
    "**本轮明确不做**：不改 environment.py／不耗带／不改 src／不动 registered_*／不跑 RA2 新命。"
    "**②1395+1396 地板探针判 **P2_bracket_more_fragile**（对 D7 不利的读数，如实报）**："
    "对 V18 已归档 RA2 终态括号施加反事实 r'=1.0+Δ（**真值由 Δ 直接给定不由被测量算出**，1387 教训），160 命分母——"
    "**固定先验 [0.5,6.0] 几乎从不失效**（仅 Δ=−1.0／−2.0 即 r'≤0 非物理值时 160/160 失效）；"
    "**而已学括号在 Δ=−0.25 就 3 例、+0.5 就 4 例、−0.5 达 95/160、+1.0 达 76、+2.0 达 118 失效**；"
    "**headroom deltas 为空集**（无任何 Δ 使「先验失效>0 且括号失效更少」），**fragile deltas = [−0.25, +0.5, −0.5, +1.0, +2.0]**。"
    "**⇒ 三臂设计里「括号 vs 固定先验」的对照空间几乎不存在——先验太宽反而更稳；括号收窄（中位宽 1.4663 vs 先验 5.5）必然提高对 r 漂移的敏感度，这是收窄的代价不是 bug**。"
    "**⚠根本局限（须同引不得放大）**：探针**固定 agent 行为**，真实 r-free 世界里 agent 观测与探边都会变、括号会继续学 ⇒ "
    "本探针只回答「**若 agent 仍持旧括号而世界 r 已变会不会失效**」，**不回答「agent 能否及时学到新 r」** ⇒ **不得据此判「括号在 r 变化下有效/无效」**，只判地板是否存在与脆弱性方向。"
    "**对 1394 设计的修正建议（不代签）**：①C 臂对照应从「固定宽先验」改为**「同等宽度的固定窄区间」**否则对照不公平（宽先验天然稳）；"
    "②主端点须同时报**括号失效代价**而非只报认证增益；③**建议先解决「括号如何在 r 漂移后重新张开」**（棘轮化不可逆是 1389 已记的未核项，此处显示它是真实风险）再谈耗带。"
    "**前置证据状态（均带限定）**：理论 1311 V1（r-free 属 **(b⁺) 认证层非点辨识**、前沿宽度 w 唯一通货、**toy 几何非仓库世界**）；agent 侧 1389 V1（**仅读数可复现**，守卫健全性／棘轮不可逆界／世界 r 真值均未核）。"
    f"**零漂移 {drift_ok}**；内存 7.02GB（5–8GB 按纪律降 2，纯离线单进程）；零新带零新世界零新命，results 只追加，inbox 零字节改动，未改 src／世界装置／默认 flag／registered_*／既有编号原文。"
    "**门禁**：1384 轮 16:07:06 启动进程本轮 16:32 核实**仍在推进**（25 分钟）；日志未落盘 ⇒ **结果未知不预断**。"
    "**授权**：owner 直接放权「去做吧」＋负载明确「D7 只做立项预注册与 agent 侧件核验，不擅自升级世界装置」——本轮严守该范围。**前值 1393**（"
)

p2 = R / "auto-state-agi.md"
lines = p2.read_text(encoding="utf-8").split("\n")
idx = next(i for i, l in enumerate(lines) if l.startswith("docs_cursor:"))
old = lines[idx]
assert old.startswith("docs_cursor: 1393（"), old[:40]
lines[idx] = NEW + old[len("docs_cursor: "):]
p2.write_text("\n".join(lines), encoding="utf-8")
print("docs_cursor 1393 -> 1396; history chars preserved:", len(old) - len("docs_cursor: "))