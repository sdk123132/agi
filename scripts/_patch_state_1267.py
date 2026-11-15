"""One-shot bounded state patch for docs/1266-1267 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1266+1267 = forage增益结构探针轮（chain，scripts层离线读Stage6/6b日志src/未改，零新带；"
    "预注册1266先落盘；owner本会话直接确认放权后推进）**。判词树机械G3_mixed（标签局限）**实质headroom主导94%**。"
    "**重大发现出乎先验**：stage6/stage6b forage转移（7443/7752）fixed_meal=0/remaining_limited=0/**headroom_limited94.14%/94.89%**；gain p50=1.0/headroom p50=1.0/remaining p50=41/42。"
    "**机制**：agent几乎总能量近满（99/100）时forage吃1单位补满⇒gained=headroom（100−energy）非资源剩余（remaining充足≥25）。"
    "**方向B（1095增益≈资源剩余）否证**（remaining_limited=0）；**方向D（增益≈headroom）提出**（94%转移，区间自然窄headroom p90仅2–4.5）。"
    "**1233粮余根因须重审**：forage增益由headroom决定非粮余⇒粮余bin粗可能非真根因，真根因或为条件词汇缺headroom bin；1237细化粮余errors大降79%/57%须重审（或间接捕获headroom）。"
    "**判词树设计缺陷**：未设headroom分支（先验未料），G3标签误导，数据读数优先标签事后披露不改原文。"
    "**局限**：本装置两带（agent近满行为或装置依赖）；结构探针非改进；1233重审是含义非定论须headroom bin实验验证；other5–6%未深究。"
    "**资源**：内存16.09GB、workers4、affinity=0xFFFF、BelowNormal、1.1s、外部进程未碰。"
    "产物docs/1266+1267+scripts/forage_gain_model_probe.py+results/forage_gain_model_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1265（", "docs_cursor: 1267（" + SUMMARY + "**前班摘要保留如下**：1265（"),
    ("running: 1266 forage增益结构探针（两带，workers4）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 20:2x（docs/1262/1263）：",
     "next_chain: **⇒ 2026-11-14 20:3x（docs/1266/1267）：forage增益headroom主导94%（重大发现），方向B资源剩余否证，方向D headroom提出，1233粮余根因须重审**——"
     "fixed_meal=0/remaining_limited=0/headroom_limited94%；agent能量近满时forage吃1单位⇒gained=headroom非资源剩余。方向D（增益≈headroom区间自然窄）比max_width更根本。1233粮余bin粗或非线性真根因，真根因或缺headroom bin。"
     "**chain下一步可自主候选（按价值）**：①**headroom bin实验**（最高价值：加headroom谓词油不低于95/99到chain词汇测forage errors是否大降验证headroom真根因，新预注册+两带）；"
     "②**1233/1237重审**（细化粮余errors大降机制重审，粮余vs headroom贡献分离）；"
     "③**方向D增益建模**（chain预测gained≈headroom区间自然窄避免width代价）；"
     "④max_width采纳权衡（owner项1263无拐点）/细化bin采纳评估；⑤锚龄独立带复现/Ring2/Ring3。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗（1237细化对症）/coverage塌粮余超界（1241）/guarded when蕴含（1245）/guarded effect包含（1249）/per-obs安全fallback（1255）/安全条件修seal（1245+1249+1255）/max_width纯改进（1259+1263）/max_width有Pareto拐点（1263）/方向B增益≈资源剩余（1267否证remaining_limited=0）/forage增益fixed_meal主导（1267否证=0）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1267 headroom主导94%须同引（方向B否证+1233根因须重审非定论）；判词G3标签局限实质headroom；结构探针非改进；1263 max_width无拐点；1255三静态条件否证；1237 errors大降须重审机制；1229两带不一致；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 20:2x（docs/1262/1263）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (cursor/running/next_chain)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))