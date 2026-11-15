"""One-shot bounded state patch for docs/1218-1219 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1218+1219 = v0.16真静态装置零火重测轮（主线，scripts层KBTriggerAgent既有类src/未改，固定单世界无相位切换零新带复用5400000种子；"
    "预注册1218先落盘；owner本会话直接确认放权后推进）**。判 **`V1_true_static_zero_fire_no_harm`**（两族一致）。"
    "**A1静态PASS（资源位置不变）/A2非饱和（v015死亡source32/same_density20）**。"
    "**source与same_density两族：v016 firing=0、逐位≡v015 60/60（含逐步轨迹），120命全等价**。"
    "**解决1212遗留**：1212的A3（注册带86火/带和3.7875/452漂移）收窄为「扰动注册带伤带」（p_dynamics资源移动⇒chase_miss等），"
    "**真静态世界v0.16零火≡v0.15⇒静态带不伤成立**，1077§6「静态世界触发器零火」声明在真静态装置成立。"
    "**本轮不执行采纳**（守预注册§3.3）：采纳仍须①扰动带伤带口径事前决定（1212 −0.0625是否接受）②两限定（留一带脆弱+strong禁外推）③漂移收益三带证据（1040/1044/1046）+硬规则1。"
    "**局限**：静态带不伤≠一切世界不伤；固定单世界比S协议更纯静态（S协议相位边界transient未测）；零新带机制验证非统计确立但120命逐位强。"
    "**资源**：内存5.77GB、workers2、affinity=0xFFFF、BelowNormal、5.6s、外部进程未碰。"
    "产物docs/1218+1219+scripts/v016_true_static_verify.py+results/v016_true_static_verify_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1217（", "docs_cursor: 1219（" + SUMMARY + "**前班摘要保留如下**：1217（"),
    ("running: 1218 v0.16真静态零火重测（固定单世界零新带，workers2）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 13:4x（docs/1211/1212）：",
     "next_algorithm: **⇒ 2026-11-14 14:4x（docs/1218/1219）：v0.16真静态零火两族V1（120命逐位≡v015）**——"
    "静态带不伤成立，1212的A3收窄为扰动注册带伤带（p_dynamics资源移动⇒火）。1077§6静态零火声明在真静态装置成立。"
    "**本轮不采纳**：采纳须扰动带伤带口径事前定+两限定+漂移三带证据+硬规则1。"
    "**下一步可自主候选（按价值）**：①**v0.16采纳预注册**（若推进：事前定扰动带−0.0625是否接受+两限定+C0锚点+默认分支逐位+pytest）；"
    "②**S协议静态零火**（每相位换静态布局，测相位边界transient miss）；"
    "③**T1/T2离线失败模式解剖**（核验GLM v3_scan/v4_preinfo后续：60.9pp缺口信息vs搜索分离、85死命终局）；"
    "④收割发现/预算侧候选（1215指引：order-only重排已关闭，461/533死命发现/预算锁死，转发现/预算侧）；"
    "⑤三带合并定价触发滞后斜率（n=1104纯离线，定义须先厘清）。"
    "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215五门全灭）/回访路由重排/注册带静态零火假设（1212证伪，真静态见1219）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**前情：**2026-11-14 13:4x（docs/1211/1212）："),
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