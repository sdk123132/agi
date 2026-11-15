"""One-shot bounded state patch for docs/1216-1217 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1216+1217 = violating_anchor_age字段补丁轮（chain T5装置升级，scripts层src/未改，复用已消耗带2200040零新带；"
    "预注册1216先落盘；owner本会话直接确认放权后推进）**。判 **`V1_ttl3_reaches_majority`**（ge3_frac=0.940≥0.80）。"
    "**W4「锚龄不可判」变「可判」**：184违例样本全有锚龄（A2_frac=1.000），**94%锚龄≥3（ttl3够得着）/6%短锚龄<3（11条:age0=5/age1=4/age2=2，ttl3够不着）**。"
    "**A1行为不变PASS（0漂移）**⇒补丁只加审计字段未污染决策。"
    "**W4担忧收窄**：ttl3非结构性无效，对94%违例有效、对6%短锚龄违例无效；那6%须epoch驱动作废（T4 Ring1 docs/1214）补位（短锚龄违例在epoch切换瞬间产生，TTL时间驱动够不着）。"
    "**自我更正**：v1从c.get('anchors')取锚点误判V4（父类claims只记n_anchors计数，anchors列表在ag.regions_in/regions）⇒读码修正v2从区域取，v1产物保留不删（results只追加）。1153/1168同类教训：字段可得性须先核实实际位置。"
    "**局限**：violations[:10]截断样本口径/单带2200040非独立带/锚龄min口径/装置升级非增益/6%epoch补位是推论。"
    "**资源**：内存9.94GB、workers4、affinity=0xFFFF、BelowNormal、12.5s、外部进程未碰。"
    "产物docs/1216+1217+scripts/stage2_anchor_age_patch.py+results/stage2_anchor_age_2200040_20261114_v2.json（v1保留）**。"
)

EDITS = [
    ("docs_cursor: 1215（", "docs_cursor: 1217（" + SUMMARY + "**前班摘要保留如下**：1215（"),
    ("running: 1216 violating_anchor_age补丁（复用带2200040零新带，workers4）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 14:0x（docs/1213/1214）：",
     "next_chain: **⇒ 2026-11-14 14:3x（docs/1216/1217）：violating_anchor_age补丁锚龄可判V1**——"
    "ttl3覆盖94%违例（ge3_frac=0.940），W4担忧收窄为6%短锚龄（11条），那6%须T4 Ring1 epoch驱动作废补位。A1行为不变0漂移。"
    "v1锚点字段位置假设错误已读码修正（v1产物保留）。成文以v8(docs/1199)为权威版不变。"
    "**chain下一步可自主候选（按价值）**：①**T4 Ring1真实世界epoch驱动作废**（针对6%短锚龄违例，测epoch vs TTL真实存活差异，新预注册+新带先grep核空闲）；"
    "②**锚龄分布独立带复现**（若要将94%确立须独立带重跑）；③**全量违例锚龄**（去violations[:10]截断）；"
    "④Ring2真实世界use-check（更细判据避1210覆辙）/Ring3负边泛化（1140）；⑤TTL兜底场景细化（W4§13）/核验GLM后续。"
    "**勿重做**：注册带静态零火假设（1212证伪）/简单负边否决（1210误否97–99%）/order-only重排（1215五门全灭）/回访路由重排（1015 W1）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**引用纪律**：1217的94%是样本单带口径须同引限定；1010关闭读法已降格（按1206）；1210开IN无增益须同引装置限定；1214三环是合成演示须同引非真实增益；其余沿用。"
    "**前情：**2026-11-14 14:0x（docs/1213/1214）："),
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