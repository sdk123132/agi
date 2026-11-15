"""One-shot bounded state patch for docs/1274 correction round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1274 = 1233/1237正式更正轮（chain，纯文档更正硬规则4不改原文，零新带零src；owner本会话直接确认放权后推进）**。"
    "**更正内容**：1233粮余bin粗根因修正为headroom根因（1267 forage增益headroom主导94%+1271 headroom bin errors降94%远超粮余79%/57% width不增）；"
    "1237细化粮余errors大降79%/57%保留有效但机制归因修正为「间接捕获headroom结构部分有效，headroom bin才直接对症」。"
    "**保留有效**：1233的97%反例丢弃/粮余cut=0占99.45%实测现象保留；1237 errors数值保留；只修正根因归因非撤回数据。"
    "**后续影响**：chain过拟合改进优先headroom bin（1271）非细化粮余；1095方向A修正为方向D（headroom bin），方向B已1267否证。"
    "产物docs/1274（更正文档）**。"
)

EDITS = [
    ("docs_cursor: 1273（", "docs_cursor: 1274（" + SUMMARY + "**前班摘要保留如下**：1273（"),
    ("next_chain: **⇒ 2026-11-14 20:5x（docs/1270/1271）：",
     "next_chain: **⇒ 2026-11-14 21:0x（docs/1274）：1233/1237正式更正完成——粮余根因修正为headroom根因（硬规则4不改原文），1237细化粮余是间接捕获headroom**——"
     "1267 headroom主导94%+1271 headroom bin errors降94%远超粮余⇒真根因是条件词汇缺headroom bin。1233/1237实测数据保留，只修正归因。chain改进优先headroom bin。"
     "**chain下一步可自主候选（按价值）**：①**headroom bin+seal修复联合**（最高价值：errors降94%+seal修复coverage，1255三静态条件否证须新机制或接受no_seal代价，目标两带一致errors降+coverage保持）；"
     "②**headroom bin采纳评估**（若接受stage6 coverage代价errors降94%主收益，须两带errors稳健+owner权衡）；"
     "③**headroom bin+max_width交互**（headroom已width不增，max_width放宽是否进一步降errors）；"
     "④**headroom bin独立带复现**（硬规则3：1271是Stage6/6b两带，须新独立带复现errors降94%）；⑤锚龄独立带复现/Ring2/Ring3。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗真根因（1274修正为headroom）/coverage塌粮余超界（1241）/guarded when蕴含（1245）/guarded effect包含（1249）/per-obs安全fallback（1255）/安全条件修seal（1245+1249+1255）/max_width纯改进（1259+1263）/max_width有Pareto拐点（1263）/方向B增益≈资源剩余（1267否证）/headroom bin无效（1271否证）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1274更正粮余→headroom根因须同引（1233/1237数据保留只修正归因）；1271 headroom bin errors降94%须同引coverage塌带依赖；1267真根因；1263 max_width无拐点；1255三静态条件否证；1229两带不一致；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 20:5x（docs/1270/1271）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 2 anchors replaced (cursor/next_chain)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))