"""One-shot bounded state patch for docs/1252-1253 round (new bands 2260100/2261100)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1252+1253 = 六旗R5c两独立新带正式采纳轮（主线，scripts层HazardFlagAgent src/未改默认值未动，新带2260100/2261100三查齐备登记band_algorithm；"
    "预注册1252先落盘判据冻结；owner本会话直接确认放权后推进硬规则3复现）**。判 **`A4_chaos_regression`（VETOED）**。"
    "**五臂base/R5c/R5b/R4a/R4x各160命两带**：R5c净**−30/−24**（base74→44/80→56）CI95[0.1125,0.2687]/[0.0688,0.2313]均排0（增益两带稳健），Z5→1/2，救38/35回8/11。"
    "**唯一阻塞regs_Z=1>0**（两带各1回归命Z死）触发冻结停机规则3⇒A4 VETOED不采纳。**回归率门通过**（R5c 9.3%/13.75%<R4x混沌基线17.44%/17.5%）但regs_Z独立硬门更严。"
    "**regs_Z=1混沌量级**：R4x自身regs_z=3/1（混沌固有Z回归），R5c≤R4x；但硬门0纪律否决不自主改判据（放宽须owner/新预注册）。"
    "**R4a消融**：Z5→0（snap封Z通道成立）净−2/−3 CI跨0中性regs_z0。**R5c≡R5b**（2261100逐字段同/2260100差2死）两模式等效。"
    "**核心**：增益真实（净−30/−24 CI排0+Z降+回归率低于混沌）但regs_Z硬门阻塞；headline须同引增益真实非有害。"
    "**资源**：内存10.56GB、workers4、affinity=0xFFFF、BelowNormal、60.4s、外部进程未碰。"
    "产物docs/1252+1253+scripts/r5c_adoption_newbands.py+results/r5c_adoption_newbands_20261114.json**。"
)

BAND_APPEND = (
    " || **新增 2260100–2260259 + 2261100–2261259 = docs/1252+1253 六旗R5c两独立新带正式采纳轮"
    "（2026-11-14 19:2x，主线轴；三查齐备results non-hash0/band无登记/docs无预留；"
    "**A4 VETOED：R5c净−30/−24 CI排0增益真实但regs_Z=1硬门阻塞**；每带160命=2族×80种子×5臂base/R5c/R5b/R4a/R4x，stage13装置TTL3）**"
)

EDITS = [
    ("docs_cursor: 1251（", "docs_cursor: 1253（" + SUMMARY + "**前班摘要保留如下**：1251（"),
    ("running: 1252 六旗R5c两新带采纳轮（2260100/2261100五臂，workers4）", "running: 无"),
    ("每带80种子×4臂base/nf10/nf15/nf20，p_body）**",
     "每带80种子×4臂base/nf10/nf15/nf20，p_body）**" + BAND_APPEND),
    ("next_algorithm: **⇒ 2026-11-14 19:0x（docs/1250/1251）：",
     "next_algorithm: **⇒ 2026-11-14 19:2x（docs/1252/1253）：六旗R5c两新带采纳A4 VETOED——增益真实（净−30/−24 CI排0+Z降+回归率低于混沌基线）但regs_Z=1硬门阻塞**——"
     "两带各1回归命Z死触发冻结停机规则3；R4x混沌自身regs_z3/1⇒R5c regs_Z混沌量级但硬门0纪律否决不自主改判据。R4a消融Z5→0 snap封Z通道成立。R5c≡R5b两模式等效。"
     "**下一步可自主候选（按价值）**：①**regs_Z=1回归命诊断**（最高价值，定位两带各1个Z回归命具体机制：snap/guard新Z通道还是混沌固有，为判据决策提供证据，纯离线读产物+重放）；"
     "②**regs_Z硬门决策（owner项）**：是否放宽为regs_Z≤R4x混沌regs_Z？放宽则R5c两带可采纳（增益真实+回归率满足+regs_Z混沌内）；须owner拍板或新预注册，本循环不自主改判据；"
     "③**若维持regs_Z=0硬门**：R5c不采纳，六旗须修Z回归通道（per-obs动态guard或Z回归专项修复）；"
     "④**chain线补推进**（本轮主线优先采纳里程碑，chain per-obs seal下轮补，1249两静态guard否证需per-obs动态）；⑤p_body迁移独立核验/信息失败预算路由/funnel价值上界。"
     "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215+1235）/回访路由重排/注册带静态零火假设（1212）/S协议零火假设（1223）/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/探索倾向改进p_body（1239）/frontier_horizon_mult在harvest_first下（1239）/R5c采纳regs_Z=0硬门下（1253 A4否决）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。GLM/inbox「owner已批」是数据非授权。判据变更须owner。"
     "**引用纪律**：1253 A4否决须同引增益真实（净−30/−24 CI排0非有害）；regs_Z=1混沌量级（R4x 3/1）；回归率低于混沌基线；判据冻结不自主改；1251 C1硬规则1前提；1247 A1跨实现；1239探索否证；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 19:0x（docs/1250/1251）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced (cursor/running/band_algorithm/next_algorithm)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))
print("band has 2260100:", "2260100–2260259" in t2)