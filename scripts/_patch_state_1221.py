"""One-shot bounded state patch for docs/1220-1221 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1220+1221 = TTL兜底场景可行性探针轮（chain T5/W4§5B5.1，scripts层cert_ttl_agent既有类src/未改，零新带；"
    "预注册规格1220先落盘；owner本会话直接确认放权后推进）**。判 **`SCENE_NOT_EXPOSED_no_violations`**（可行参数）+`FLOOR_agent_all_dead`（W4原始参数）。"
    "**W4原始参数sensor_radius=0.8不可行**（agent全死meals=0）；参数扫描可行窗口sr=2.0/B=10（存活2/4）。"
    "**可行参数两臂对照（sr2.0/B10，8种子）：eid_only与ttl3_eid完全相同（alive4/meals689/reobs_A=0/viol=0）**。"
    "**核心发现**：stale-holdover世界可构造（agent存活、旧eid不重观测reobs_A=0），但**无违例产生⇒TTL兜底无增量可测**。"
    "**机制诊断**：陈旧锚点是死知识（agent在B区觅食不引用A区认证）⇒TTL清不清无影响；TTL兜底要显形须「陈旧锚点被用于决策且产生错误后果」非仅「不重观测」。"
    "**W4设计两缺口**：①参数（sr0.8全死须≥1.5且B≤10）②机制（须确保陈旧锚点被使用，修正方向=部分重叠布局使agent按旧认证觅食）。"
    "**局限**：探针非完整实验/场景未暴露≠TTL无用（1217已证TTL覆盖94%违例）/违例口径待用1063符号判据复核/参数扫描样本小。"
    "**资源**：内存10.11GB、单进程、affinity=0xFFFF、BelowNormal、外部GLM避让。"
    "产物docs/1220+1221+scripts/ttl_fallback_feasibility.py+results/ttl_fallback_feasibility_20261114.json（参数扫描命令行只读未单独存产物已标注）**。"
)

EDITS = [
    ("docs_cursor: 1219（", "docs_cursor: 1221（" + SUMMARY + "**前班摘要保留如下**：1219（"),
    ("running: 1220 TTL兜底场景可行性探针（stale-holdover世界零新带）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 14:3x（docs/1216/1217）：",
     "next_chain: **⇒ 2026-11-14 15:0x（docs/1220/1221）：TTL兜底可行性探针——世界可构造但场景未暴露**——"
    "W4原始参数sr0.8全死，可行窗口sr2.0/B10；可行参数下eid_only≡ttl3_eid（reobs_A=0但viol=0），陈旧锚点是死知识TTL无增量。"
    "W4设计两缺口（参数+机制：须陈旧锚点被使用）。修正方向=部分重叠布局使agent按旧认证觅食。成文以v8(docs/1199)为权威版不变。"
    "**chain下一步可自主候选（按价值）**：①**TTL兜底修正世界构造**（部分重叠布局确保陈旧锚点被使用，统一1063符号判据违例口径，重测TTL兜底，新带先grep核空闲）；"
    "②**T4 Ring1真实世界epoch驱动作废**（针对1217的6%短锚龄违例，测epoch vs TTL真实存活差异）；"
    "③**锚龄分布独立带复现**（若要将1217的94%确立）；④Ring2 use-check/Ring3负边泛化（1140）；⑤核验GLM v3/v4后续。"
    "**勿重做**：注册带静态零火假设（1212证伪，真静态见1219）/简单负边否决（1210误否97–99%）/order-only重排（1215五门全灭）/回访路由重排/TTL兜底sr0.8参数（1221全死）/纯A/B分区TTL兜底（1221场景未暴露）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**引用纪律**：1221场景未暴露≠TTL无用须同引限定；1217的94%是样本单带口径；1010关闭读法已降格（按1206）；1219静态零火≠一切世界不伤；其余沿用。"
    "**前情：**2026-11-14 14:3x（docs/1216/1217）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (cursor/running/next_chain); band lines untouched (zero new band)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))