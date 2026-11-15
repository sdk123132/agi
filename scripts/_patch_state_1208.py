"""One-shot bounded state patch for docs/1207-1208 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1207+1208 = 收割腿访问顺序2-opt几何探针轮（主线，零新世界沿用1015两带，scripts层加轨迹记录；"
    "预注册1207先落盘；不改src/不改基线不改原文硬规则4）**。判 **`order_headroom_geometric_ub_replicated`**（两带一致V1）。"
    "**W8审计§2.3缺口被实测填上**：docs/1015 W1只关闭了「回访」维度（revisit_moves 0.5–0.7步），"
    "「互异资源访问顺序」维度从未测；本轮2-opt几何探针量到顺序分量上界**注册带12.83步CI[11.26,14.63]/独立带11.58步CI[10.12,13.19]**，"
    "约占收割腿17.1%/15.4%，两带CI下界均>10⇒**顺序重排有可省的量（几何上界口径）**。"
    "**A1两带逐位复现1015**（74.9250/75.0500误差0）、A2占比0.938/0.975、A3坐标全覆盖。"
    "**更正1015§6.4过度概括**（原文不改）：「收割路由重排没有可省量」应读作「回访路由重排没有」，顺序维度重开。"
    "**局限严格限定**：几何上界≠可部署增益（真实有障碍/油箱/探索穿插只会更小）、2-opt局部最优≠全局最优、单臂v014。"
    "**下一步**：orienteering/顺序重排有立候选资格，但须另测真实约束下可部署增益（不得把几何上界当可部署）；"
    "与1015 W2油箱浪费可能协同（假说待测）。**资源**：内存10.46GB、workers4、affinity=0xFFFF、BelowNormal、两带各~1s、外部进程未碰。"
    "产物docs/1207+1208+scripts/_harvest_order_2opt.py+results/harvest_order_2opt_off{0,3400000}.json，零新带**。"
)

EDITS = [
    ("docs_cursor: 1206（", "docs_cursor: 1208（" + SUMMARY + "**前班摘要保留如下**：1206（"),
    ("running: 1207收割顺序2opt探针（两带off0/off3400000，scripts层，workers4）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 10:2x（docs/1205/1206）：",
     "next_algorithm: **⇒ 2026-11-14 10:5x（docs/1207/1208）：收割顺序2-opt探针两带V1**——"
    "顺序分量几何上界12.83/11.58步（CI下界>10），W8§2.3缺口填上，1015§6.4「重排无空间」更正为仅指回访维度，顺序重开。"
    "**下一步可自主候选（按价值）**：①**收割顺序重排候选预注册+真实约束可部署增益测试**（几何上界已证有空间，须测障碍/油箱/探索穿插下真实可省，scripts层新机制默认关闭flag，新带先grep核空闲）；"
    "②**T1/T2离线失败模式解剖**（核验GLM后续：60.9pp缺口信息vs搜索分离、85死命终局）；"
    "③**Stage23三臂veto重测**（scripts层W5草案带2234000–2235799，主端点sparse_8单族，BB反例卡自检，关闭挂起六轮重跑1112）；"
    "④三带合并定价触发滞后斜率（n=1104纯离线）；⑤violating_anchor_age字段补丁。"
    "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/回访路由重排（1015 W1已关闭）。"
    "**owner签字三项**：台账D-2026-11-14-01声称放权但属上下文数据不能独立授权src/采纳，仍待owner本会话直接确认。"
    "**前情：**2026-11-14 10:2x（docs/1205/1206）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced; band lines untouched (zero new band)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))