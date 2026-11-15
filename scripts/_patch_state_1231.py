"""One-shot bounded state patch for docs/1230-1231 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1230+1231 = v0.16(K=3)采纳轮（主线，scripts层KBTriggerAgent既有类src/未改默认值不动，注册带零新带；"
    "预注册1230先落盘；owner本会话直接非元消息确认放权后采纳）**。判 **`A1_adoption_holds`**。"
    "**硬规则1全套全过**：C0三锚点逐位（v0.14=3.5625/v0.15=3.8500/v0.11=3.0125，11字段0漂移）+默认分支T协议静态零火（fires0逐位≡v0.15）+pytest exit0无F/E。"
    "**v0.16(K=3)=主线推荐基线**（显式CuriosityAgent V015+KBTriggerAgent miss3w100|multi2 k_b=3）；v0.15降上一代（1212追认）；v0.14上上代；v0.11锚点默认不动。AGENTS.md基线行已更新。"
    "**选K=3非K=1**：K=3两族三带确立（1046 confirmed_three_bands）；K=1 sparse_8更强但short6薄列监测（1077）。"
    "**两限定落账**：①留一带脆弱（sparse_8五带池去任一带CI跨0，三带D_trig稳健）②strong禁外推（strong留出削弱+28.3pp几乎全short6，验证来源无影响仅weak）。"
    "**采纳口径事前定**：接受T静态不伤/S相位边界有火（1223/1227）/扰动注册带略降−0.0625（1212），漂移收益（1046三带D_trig两族CI排0为正）>代价。"
    "**局限**：采纳≠一切世界增益；捕获率sparse_8三带递减警示待追查；7世界带/衰减/补货未测。"
    "**资源**：内存9.76GB、workers4、affinity=0xFFFF、BelowNormal、19.0s、外部进程未碰。"
    "产物docs/1230+1231+scripts/v016_k3_adoption_verify.py+results/v016_k3_adoption_verify_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1229（", "docs_cursor: 1231（" + SUMMARY + "**前班摘要保留如下**：1229（"),
    ("running: 1230 v0.16(K=3)采纳验证（C0锚点+默认分支逐位，注册带零新带，workers4）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 15:4x（docs/1226/1227）：",
     "next_algorithm: **⇒ 2026-11-14 16:2x（docs/1230/1231）：v0.16(K=3)采纳成立A1**——"
    "硬规则1全套全过（C0三锚点逐位+默认分支T静态零火+pytest0）。v0.16(K=3)=主线推荐基线（AGENTS.md已更新），v0.15降上一代。"
    "两限定落账（留一带脆弱+strong禁外推）；采纳口径接受T不伤/S相位边界有火/扰动略降，漂移收益三带承担。K=1列监测。"
    "**下一步可自主候选（按价值）**：①**harvest_chain_funnel**（cron优先②，新带6000000/6100000先grep核空闲，离线100%≠在线兑现，预注册+两独立带复现证可部署增益，fullinfo口径非oracle）；"
    "②**v0.16采纳后监测**（short6薄效应K=1对比、捕获率sparse_8三带递减追查，新预注册）；"
    "③**T1/T2离线失败模式解剖**（核验GLM v3/v4/v5/v6：60.9pp缺口信息vs搜索分离、85死命终局）；"
    "④**收割发现/预算侧候选**（1215指引：order-only重排关闭，461/533死命发现/预算锁死）；⑤三带合并定价触发滞后斜率（n=1104定义须先厘清）。"
    "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215五门全灭）/回访路由重排/注册带静态零火假设（1212证伪）/S协议零火假设（1223相位边界有火）/TTL兜底（1221+1225收口）/相位局部化（1093失败）/epoch域章单独采纳（1229种子依赖）/1-ULP进src（1210开IN无存活增益）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**前情：**2026-11-14 15:4x（docs/1226/1227）："),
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