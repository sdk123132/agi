"""One-shot bounded state patch for docs/1211-1212 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1211+1212 = v0.15追认+v0.16采纳验证轮（主线，注册带7×80零新带，scripts层KBTriggerAgent既有类src/未改；"
    "预注册1211先落盘；owner本会话直接确认放权后推进）**。判 **`v015_ratified_v016_adoption_blocked_static_harm`**（A3命中）。"
    "**C0三锚点逐位全过**：v0.14=3.5625/v0.15=3.8500/v0.11=3.0125（11字段n=560/臂零漂移）+pytest全过（100%无F/E）。"
    "**v0.15正式追认**（D-2026-11-12-04闭合，AGENTS.md基线行已更新；证据独立=C0+五带全正docs/1023）。"
    "**v0.16(K=3)采纳被否决**：注册带是7条件扰动混合（clean/p_resource_layout/p_dynamics/p_vision/p_hazard/p_body/p_scarcity）**非静态世界**，"
    "触发器**86火**、带和**3.85→3.7875（−0.0625）**、**452处per-life漂移**⇒A3_static_harm。"
    "**自我更正**：预注册「注册带静态零火」假设证伪——混淆了7条件扰动注册带与真静态装置（STATIC_BAND source/same_density）；"
    "读码机制本身没错（零火时等价），错的是「注册带零火」前提（1153/1168同类教训：声称某条件成立必须先核实）。"
    "**限定**：负结果只限本注册带，不外推「v0.16无用」；v0.16漂移收益三带证据（1040/1044/1046）保留；真静态装置零火未单独测。"
    "**v0.16采纳搁置**待真静态装置重测+采纳口径事前决定+两限定。**资源**：内存5.35GB（workers2）、affinity=0xFFFF、BelowNormal、67s、外部GLM进程避让。"
    "产物docs/1211+1212+scripts/v016_adoption_verify.py+results/v016_adoption_verify_20261114.json，零新带**。"
)

EDITS = [
    ("docs_cursor: 1210（", "docs_cursor: 1212（" + SUMMARY + "**前班摘要保留如下**：1210（"),
    ("running: 1211 v0.15追认+v0.16采纳验证（C0锚点+静态零火，注册带零新带，workers2）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 10:5x（docs/1207/1208）：",
     "next_algorithm: **⇒ 2026-11-14 13:4x（docs/1211/1212）：v0.15正式追认成立、v0.16采纳被A3静态伤带否决**——"
    "C0三锚点逐位全过+pytest全过；v0.16注册带86火/带和3.7875/452漂移⇒不采纳（注册带非静态，零火假设证伪，自我更正）。"
    "v0.15追认落账AGENTS.md（D-2026-11-12-04闭合）。v0.16漂移收益三带证据保留，采纳搁置待真静态装置重测。"
    "**下一步可自主候选（按价值）**：①**v0.16真静态装置零火重测**（STATIC_BAND source/same_density或clean单条件，确认零火≡v0.15，新预注册事前定采纳口径）；"
    "②**收割顺序重排候选+真实约束可部署增益**（主线1208几何上界12.83/11.58步已证有空间，scripts层新机制默认关flag，新带先grep核空闲）；"
    "③**T1/T2离线失败模式解剖**（核验GLM后续：60.9pp缺口信息vs搜索分离、85死命终局）；"
    "④三带合并定价触发滞后斜率（n=1104纯离线）；⑤violating_anchor_age字段补丁。"
    "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/回访路由重排/注册带静态零火假设（已证伪）。"
    "**owner放权已生效**（本会话直接确认）：src/改动与采纳可自主须硬规则1+契约测试+默认分支逐位复现+零漂移+落编号文档；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**前情：**2026-11-14 10:5x（docs/1207/1208）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (cursor/running/next_algorithm); band lines untouched (zero new band)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))