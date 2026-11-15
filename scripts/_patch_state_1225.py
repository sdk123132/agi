"""One-shot bounded state patch for docs/1224-1225 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1224+1225 = TTL兜底部分重叠世界判别轮（chain T5/W4§5B5.1接续1221，scripts层CertTTLAgent既有类src/未改，新独立带2262000/2262100；"
    "预注册1224先落盘；owner本会话直接确认放权后推进）**。判 **`V2_ttl_also_fails`**（两带一致确立）。"
    "**部分重叠布局**（半eids远移stale/半留原地fresh，sensor_radius2.0，S协议相位切换）使陈旧锚点被使用⇒**场景暴露成功**（eid_only违例3706/3638>0，区别于1221纯A/B分区违例0死知识）。"
    "**但TTL兜底无效**：ttl3_eid违例3707/3638≈eid_only，**TTL过期13860/13786锚点但违例不减**，G-retain=1.000主张量逐位同，alive同（25/23），60命仅1命差1噪声。"
    "**机制诊断**：stale资源虽远移但仍被周期性重观测⇒锚点持续刷新⇒TTL刚过期旧锚点新观测又建⇒区域始终有近期锚点⇒classify仍陈旧IN⇒违例持续（instant_eid两臂同215佐证）。"
    "**深层洞察**：TTL兜底须同时①陈旧锚点被使用②锚点不被刷新；本装置使用与重观测耦合（用锚点导航去资源⇒必重观测⇒刷新）⇒**TTL兜底增量场景结构性难暴露**。"
    "**建议收口TTL兜底方向**：本装置内TTL兜底增量不可暴露，TTL价值在健全性（1075两带确立）非兜底；转T4 Ring1 epoch驱动作废（不依赖重观测）。"
    "**局限**：V2≠TTL普遍无用（1075健全性独立）；本装置内；锚点刷新诊断是推论（可离线逐命验证）。"
    "**资源**：内存10.27GB、workers4、affinity=0xFFFF、BelowNormal、3.1s/带、外部进程未碰。"
    "产物docs/1224+1225+scripts/ttl_fallback_overlap.py+results/ttl_fallback_overlap_{2262000,2262100}_20261114.json**。"
)

BAND_APPEND = (
    " || **新增 2262000–2262059 + 2262100–2262159 = docs/1224+1225 TTL兜底部分重叠世界判别"
    "（2026-11-14 15:3x，chain轴；开轮前grep内容级核实non-hash hits=0；**两带一致V2_ttl_also_fails⇒TTL兜底增量本装置结构性难暴露，建议收口转epoch驱动**；"
    "每带60种子×2臂eid_only/ttl3_eid，sparse_8部分重叠sensor_radius2.0）**"
)

EDITS = [
    ("docs_cursor: 1223（", "docs_cursor: 1225（" + SUMMARY + "**前班摘要保留如下**：1223（"),
    ("running: 1224 TTL兜底部分重叠判别（带2262000/2262100，workers4）", "running: 无"),
    ("每带40种子×2族×5臂，主端点sparse_8）**", "每带40种子×2族×5臂，主端点sparse_8）**" + BAND_APPEND),
    ("next_chain: **⇒ 2026-11-14 15:0x（docs/1220/1221）：",
     "next_chain: **⇒ 2026-11-14 15:3x（docs/1224/1225）：TTL兜底部分重叠两带V2确立**——"
    "场景暴露成功（陈旧锚点被使用违例3706/3638>0）但TTL过期13860锚点不减违例（可见资源持续刷新锚点）。"
    "TTL兜底须同时「锚点被使用+不刷新」，本装置使用与重观测耦合⇒结构性难暴露。**建议收口TTL兜底方向**（TTL价值在健全性1075非兜底）。成文以v8(docs/1199)为权威版不变。"
    "**chain下一步可自主候选（按价值）**：①**T4 Ring1真实世界epoch驱动作废**（不依赖重观测，相位切换即作废，针对1217的6%短锚龄+本轮锚点刷新困境，新预注册+新带）；"
    "②**锚点刷新时序离线验证**（逐命追踪stale eid锚点step分布确认刷新机制，纯离线读1225产物）；"
    "③**锚龄分布独立带复现**（若要将1217的94%确立）；④Ring2 use-check/Ring3负边泛化（1140）；⑤核验GLM v3/v4后续。"
    "**勿重做**：注册带静态零火假设（1212证伪）/S协议零火假设（1223相位边界有火）/简单负边否决（1210误否97–99%）/order-only重排（1215五门全灭）/回访路由重排/TTL兜底sr0.8（1221全死）/纯A/B分区TTL兜底（1221死知识）/部分重叠TTL兜底（1225锚点刷新V2，方向收口）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**引用纪律**：1225的V2≠TTL普遍无用须同引1075健全性；1217的94%是样本单带口径；1219静态零火限T协议；1223 S协议相位边界有火；其余沿用。"
    "**前情：**2026-11-14 15:0x（docs/1220/1221）："),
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
print("band has 2262000:", "2262000–2262059" in t2)