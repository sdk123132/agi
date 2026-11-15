"""One-shot bounded state patch for docs/1226-1227 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1226+1227 = 相位边界firing类型解剖轮（主线，scripts层RecordingAgent thin subclass触发器逻辑未改src/未改，复用已消耗带5404500零新带；"
    "预注册1226先落盘；owner本会话直接确认放权后推进）**。判 **source`V3_mixed`/same_density`V1_contra_dominant_transient`**（族间异质）。"
    "**source：65火A-only34/B-only27/both4，B_frac0.477边界0.439，ev hard8/chase119/contra142⇒混合（miss+contra）**。"
    "**same_density：73火A-only21/B-only50/both2，B_frac0.712边界0.75，ev hard12/chase86/contra189⇒contra主导（transient确认）**。"
    "**机制**：same_density相位边界firing主由contra（重观测旧eid残差>CONTRA_CLIP资源位置突变）驱动；source混合（chase_miss119显著，追旧资源）。"
    "族间差异根源=source3patch/same_density5patch布局结构不同⇒相位切换资源位置变化模式不同。**firing机制族间异质不可池化**。"
    "**深化1223**：T协议零火（无位置变化）vs S协议相位边界有火（contra+chase）；same_density contra主导确认transient。"
    "**局限**：族间异质不写一律contra主导；本装置内；事件记录是thin subclass复算非触发器内部导出（_trig_events firing时清空）；零新带机制诊断。"
    "**资源**：内存10.15GB、workers4、affinity=0xFFFF、BelowNormal、1.5s、外部进程未碰。"
    "产物docs/1226+1227+scripts/v016_fire_dissect.py+results/v016_fire_dissect_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1225（", "docs_cursor: 1227（" + SUMMARY + "**前班摘要保留如下**：1225（"),
    ("running: 1226 相位边界firing类型解剖（复用带5404500零新带，workers4）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 15:1x（docs/1222/1223）：",
     "next_algorithm: **⇒ 2026-11-14 15:4x（docs/1226/1227）：相位边界firing类型解剖族间异质**——"
    "same_density contra主导V1（B_frac0.712/边界0.75，transient确认）；source混合V3（B_frac0.477，chase_miss119显著）。"
    "firing机制族间异质不可池化。T零火/S相位边界有火机制差异厘清（contra+chase）。"
    "**下一步可自主候选（按价值）**：①**v0.16采纳预注册**（firing机制已厘清T零火/S相位contra+chase/扰动带，事前定哪些firing可接受+两限定+硬规则1）；"
    "②**T1/T2离线失败模式解剖**（核验GLM v3_scan/v4_preinfo/v5_cluster：60.9pp缺口信息vs搜索分离、85死命终局）；"
    "③**收割发现/预算侧候选**（1215指引：order-only重排关闭，461/533死命发现/预算锁死）；"
    "④**source chase_miss机制解剖**（source追旧资源行为，纯离线）；⑤三带合并定价触发滞后斜率（n=1104定义须先厘清）。"
    "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215五门全灭）/回访路由重排/注册带静态零火假设（1212证伪）/S协议零火假设（1223相位边界有火）/TTL兜底（1221死知识+1225锚点刷新V2收口）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**前情：**2026-11-14 15:1x（docs/1222/1223）："),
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