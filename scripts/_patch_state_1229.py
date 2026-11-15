"""One-shot bounded state patch for docs/1228-1229 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1228+1229 = T4Ring1 epoch域章对照轮（chain，scripts层epoch谓词运行时注入src/未改ChainLearner只读，新独立带2264000/2264100；"
    "预注册1228先落盘；owner本会话直接确认放权后推进）**。判 **主带2264000`V1_epoch_effective_no_collapse`/复现带2264100`V5_device_epoch_not_induced`**（两带不一致⇒带依赖方向性不升级）。"
    "**三臂global/phase_local/epoch_domain**：主带global errors990/phase_local2315（复现1093失败）/epoch_domain518（降47.7%width_ratio0.875不塌cov0.999epoch_claims2）⇒V1。"
    "**复现带global213/phase_local5449/epoch_domain213（≡global，epoch_claims0域章未归纳）⇒V5**。"
    "**核心发现**：epoch域章归纳种子依赖——_separators须反例有跨epoch support（cut>0）才提议epoch谓词，是否跨epoch support取决于种子⇒主带2个域章claim/复现带0。与1091→1093相位局部化同型脆弱。"
    "**区别相位局部化**：epoch域章避免width塌缩（主带0.875）但继承种子依赖；两者都非稳健过拟合解药。"
    "**与1095根因**：主带forage_err509占98.3%⇒域章降跨epoch陈旧errors但条件词汇不足（资源剩余）真根因仍在；复现带真根因完全未触及。"
    "**建议**：不单独采纳epoch域章作过拟合解药；可作跨epoch陈旧处理组件但须解决归纳稳定性（强制域章变体）；转1095真根因（诊断为何分裂没选资源剩余谓词）。"
    "**局限**：两带不一致不写单一结论；归纳种子依赖；epoch_claims少（主带2）；本装置内。"
    "**资源**：内存10.28GB、workers4、affinity=0xFFFF、BelowNormal、76.7s/121.7s、外部进程未碰。"
    "产物docs/1228+1229+scripts/t4_epoch_domain_chain.py+results/t4_epoch_domain_{2264000,2264100}_20261114.json**。"
)

BAND_APPEND = (
    " || **新增 2264000–2264099 + 2264100–2264199 = docs/1228+1229 T4Ring1 epoch域章对照"
    "（2026-11-14 16:0x，chain轴；开轮前grep内容级核实non-hash hits=0；**主带V1降47.7%不塌/复现带V5域章未归纳⇒归纳种子依赖带依赖方向性**；"
    "每带FIT60+VAL40×3臂global/phase_local/epoch_domain，sparse_8/sparse_short6 S协议漂移链）**"
)

EDITS = [
    ("docs_cursor: 1227（", "docs_cursor: 1229（" + SUMMARY + "**前班摘要保留如下**：1227（"),
    ("running: 1228 T4Ring1 epoch域章对照（带2264000/2264100，workers4）", "running: 无"),
    ("每带60种子×2臂eid_only/ttl3_eid，sparse_8部分重叠sensor_radius2.0）**",
     "每带60种子×2臂eid_only/ttl3_eid，sparse_8部分重叠sensor_radius2.0）**" + BAND_APPEND),
    ("next_chain: **⇒ 2026-11-14 15:3x（docs/1224/1225）：",
     "next_chain: **⇒ 2026-11-14 16:0x（docs/1228/1229）：T4Ring1 epoch域章主带V1/复现带V5归纳种子依赖**——"
    "主带降errors47.7%不塌（区别相位局部化），复现带域章未归纳（epoch_claims0）⇒带依赖方向性不升级。与1091→1093同型脆弱。"
    "域章降跨epoch陈旧但1095真根因（条件词汇不足资源剩余）仍在。建议不单独采纳epoch域章作过拟合解药。成文以v8(docs/1199)为权威版不变。"
    "**chain下一步可自主候选（按价值）**：①**1095真根因诊断**（为何分裂没选资源剩余谓词「粮余不低于/低于」，forage条件词汇不足，纯离线读stage6/1229链结构）；"
    "②**强制epoch域章变体**（不依赖分裂归纳直接盖域章，测是否避免种子依赖，新预注册+新带）；"
    "③**锚龄分布独立带复现**（若要将1217的94%确立）；④Ring2 use-check/Ring3负边泛化（1140）；⑤核验GLM v3/v4/v5/v6后续。"
    "**勿重做**：注册带静态零火假设（1212证伪）/S协议零火假设（1223相位边界有火）/简单负边否决（1210误否97–99%）/order-only重排（1215五门全灭）/回访路由重排/TTL兜底（1221死知识+1225锚点刷新V2收口）/相位局部化（1093复现失败）/epoch域章单独采纳（1229种子依赖）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**引用纪律**：1229两带不一致须同引带依赖方向性；1225的V2≠TTL普遍无用须同引1075；1217的94%样本单带；1219静态零火限T协议；1227 firing族间异质；其余沿用。"
    "**前情：**2026-11-14 15:3x（docs/1224/1225）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced (cursor/running/band_chain/next_chain)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))
print("band has 2264000:", "2264000–2264099" in t2)