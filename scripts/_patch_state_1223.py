"""One-shot bounded state patch for docs/1222-1223 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1222+1223 = v0.16 S协议相位切换零火测试轮（主线，scripts层KBTriggerAgent既有类src/未改，复用已消耗带5404500零新带；"
    "预注册1222先落盘；owner本会话直接确认放权后推进）**。判 **`V2_phase_boundary_fire`**（两族一致）。"
    "**读码厘清S/T协议（命名反直觉）**：T协议pseed恒phase0=固定单世界真静态（1219已测零火）；S协议pseed用phase p=每相位换新布局（世界内静态但跨相位资源位置变）。"
    "**A1修正后PASS（存活命switches=2/layout变）/A2非饱和（v015死亡source30/same_density27）**。"
    "**source fires=65/boundary41（63%）/equiv18/60；same_density fires=73/boundary52（71%）/equiv14/60⇒两族V2相位边界有火**。"
    "**核心结论**：S协议相位边界（步100/200±5）资源位置突变⇒transient miss/contra⇒触发器firing，v0.16不≡v0.15。"
    "**静态零火须限定T协议（真静态固定世界，1219）；S协议相位切换有火**——世界内静态不足以零火，跨相位布局切换即触发（触发器设计目的=检测世界变化）。"
    "**自我更正**：v1 A1查所有命switches==2误判（36早死命未活到步200⇒switches<2），装置本身正确，修正只查存活命⇒v2 PASS，v1产物保留。"
    "**采纳含义**：静态带不伤仅T协议；S协议相位边界+扰动注册带（1212）都有火行为改变；采纳须事前定哪些世界firing可接受。本轮不采纳。"
    "**资源**：内存9.56GB、workers4、affinity=0xFFFF、BelowNormal、2.8s、外部进程未碰。"
    "产物docs/1222+1223+scripts/v016_s_protocol_verify.py+results/v016_s_protocol_verify_20261114_v2.json（v1保留）**。"
)

EDITS = [
    ("docs_cursor: 1221（", "docs_cursor: 1223（" + SUMMARY + "**前班摘要保留如下**：1221（"),
    ("running: 1222 v0.16 S协议相位切换零火（复用带5404500零新带，workers4）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 14:4x（docs/1218/1219）：",
     "next_algorithm: **⇒ 2026-11-14 15:1x（docs/1222/1223）：S协议相位边界有火两族V2**——"
    "静态零火证据链补全：T协议（真静态固定世界）零火≡v015（1219）；S协议（相位切换）相位边界63–71% firing、不≡v015。"
    "静态零火须限定T协议；S协议相位切换+扰动注册带（1212）都有火。采纳须事前定哪些世界firing可接受。本轮不采纳。"
    "**下一步可自主候选（按价值）**：①**v0.16采纳预注册**（事前定T不伤/S相位边界有火/扰动有火哪些可接受+两限定+硬规则1）；"
    "②**相位边界firing类型解剖**（chase_miss vs hard_miss，理解transient机制，纯离线读1223产物fire_steps）；"
    "③**T1/T2离线失败模式解剖**（核验GLM v3_scan/v4_preinfo：60.9pp缺口信息vs搜索分离、85死命终局）；"
    "④收割发现/预算侧候选（1215指引：order-only重排关闭，461/533死命发现/预算锁死）；"
    "⑤三带合并定价触发滞后斜率（n=1104纯离线，定义须先厘清）。"
    "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215五门全灭）/回访路由重排/注册带静态零火假设（1212证伪）/S协议零火假设（1223证伪相位边界有火）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**前情：**2026-11-14 14:4x（docs/1218/1219）："),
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