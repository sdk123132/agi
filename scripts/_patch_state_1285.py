"""One-shot bounded state patch for docs/1284-1285 round (new bands 2266000/2266100)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1284+1285 = headroom_noseal独立带复现轮（chain，scripts层新带生成Stage6日志+四臂src/未改，新带2266000/2266100 grep空闲登记band_chain；"
    "预注册1284先落盘；owner本会话直接确认放权后推进硬规则3）**。判词树R2_partial（band2266000 R3/band2266100 R1）**实质两带均复现headroom_noseal修复**。"
    "**两新带四臂**：band2266000容易带full_seal err158极低/headroom_noseal err73（比full_seal低54%比full_noseal155低53%）cov3156≥3102恢复；band2266100正常带full_seal1082/headroom_noseal88（低92%）cov2755≥2746恢复R1。"
    "**核心**：两带headroom_noseal均coverage恢复+errors比full_noseal低53%/92%+比full_seal低54%/92%⇒1282修复独立带复现成立（硬规则3）。headroom谓词使no_seal可行复现。"
    "**R2判词是阈值假象**：band2266000容易带full baseline极低158，0.2×158=31.6阈值过严⇒73判R3；但73绝对值仍低coverage恢复实质修复成立。验证1283 v3.4教训（地板效应使相对阈值失效，确认分支可达性）。"
    "**局限**：判词R2是阈值假象实质复现；容易带效应小；errors略升换coverage；本装置；复现≠采纳。"
    "**资源**：内存15.13GB、workers4、affinity=0xFFFF避让GLM H2进程、BelowNormal、198.8s、外部进程不碰。"
    "产物docs/1284+1285+scripts/headroom_noseal_replicate.py+results/headroom_noseal_replicate_20261114.json+logs/headroom_repl_{2266000,2266100}/global**。"
)

BAND_APPEND = (
    " || **新增 2266000–2266099 + 2266100–2266199 = docs/1284+1285 headroom_noseal独立带复现"
    "（2026-11-14 23:0x，chain轴；grep内容级核实non-hash hits=0；**实质两带复现coverage恢复+errors比full低54%/92%，R2判词是容易带0.2×阈值过严假象**；"
    "每带FIT60+VAL40×4臂full_seal/headroom_seal/headroom_noseal/full_noseal，Stage6装置S协议TTL3）**"
)

EDITS = [
    ("docs_cursor: 1283（", "docs_cursor: 1285（" + SUMMARY + "**前班摘要保留如下**：1283（"),
    ("running: 1284 headroom_noseal独立带复现（新带2266000/2266100，workers4）", "running: 无"),
    ("每带FIT60+VAL40×3臂global/phase_local/epoch_domain，sparse_8/sparse_short6 S协议漂移链）**",
     "每带FIT60+VAL40×3臂global/phase_local/epoch_domain，sparse_8/sparse_short6 S协议漂移链）**" + BAND_APPEND),
    ("next_chain: **⇒ 2026-11-14 22:5x（docs/1281/1282）：",
     "next_chain: **⇒ 2026-11-14 23:0x（docs/1284/1285）：headroom_noseal独立带实质复现（两带coverage恢复+errors比full低54%/92%，硬规则3成立），R2判词是容易带阈值假象**——"
     "新带2266000/2266100复现1282修复。headroom谓词使no_seal可行两带一致。R2因band2266000容易带full baseline158极低0.2×阈值过严（验证1283 v3.4地板教训）。"
     "**chain下一步可自主候选（按价值）**：①**headroom_noseal采纳评估**（独立带复现已成立，chain过拟合修复配置headroom bin+no_seal，rank评估+owner权衡errors略升换coverage恢复）；"
     "②**判词树阈值修正**（1283 v3.4应用：err_ok改绝对阈值或比full_noseal低，避免容易带相对阈值失效）；"
     "③**no_seal推广其他词汇**（细化粮余+headroom联合是否也使no_seal可行）；"
     "④锚龄独立带复现/Ring2/Ring3/核验GLM后续。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗真根因（1274修正headroom）/guarded when蕴含（1245）/guarded effect包含（1249）/per-obs安全fallback（1255）/静态guard修seal（1245+1249+1255）/max_width纯改进（1259+1263）/方向B增益≈资源剩余（1267否证）/headroom bin无效（1271否证）/headroom coverage特有缺陷（1278否证）/no_seal必然errors高（1282+1285否证headroom使no_seal可行）。"
     "**owner放权已生效**（本会话直接确认）：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1285独立带实质复现须同引（R2判词是容易带阈值假象）；headroom_noseal修复成立；1283 v3.4判词树必检五项；1282 headroom_noseal可行修复；1278 coverage洞seal通病；1271 headroom errors降94%；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 22:5x（docs/1281/1282）："),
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
print("band has 2266000:", "2266000–2266099" in t2)