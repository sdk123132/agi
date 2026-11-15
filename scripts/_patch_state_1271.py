"""One-shot bounded state patch for docs/1270-1271 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1270+1271 = headroom bin实验轮（chain，scripts层REGISTRY注入油不低于90/95/99 src/未改，零新带复用Stage6/6b；"
    "预注册1270先落盘；owner本会话直接确认放权后推进）**。判 **stage6 H2_headroom_partial（coverage塌）/stage6b H1_headroom_effective** overall H4_mixed（coverage带依赖），**errors大降两带稳健headroom真根因验证**。"
    "**重大正结果**：headroom_bin forage_err stage6 2164→117（−94.6% ratio0.054）/stage6b 1203→74（−93.9% ratio0.062），**远超fine_liang 457（−79%）/523（−57%）**；head_claims6/5链真用headroom谓词。"
    "**width不增**（stage6 8807→7786降/stage6b 7737→7844持平）⇒避免1259 max_width的width6–7×代价，精确谓词比宽区间更根本。"
    "**coverage塌带依赖**：stage6 cov_ratio0.699（塌30%同fine_liang0.704）/stage6b0.984保持⇒seal张力（1237/1255同机制）非headroom特有。"
    "**1267真根因验证+1233修正**：headroom是比粮余更根本的forage增益决定因素；1233粮余bin粗是表象（细化粮余间接捕获headroom结构），真根因是条件词汇缺headroom bin。"
    "**局限**：coverage塌带依赖须同引；errors降94%稳健；width不增本装置；采纳须两带一致+owner权衡coverage；本装置两带。"
    "**资源**：内存16.12GB、workers4、affinity=0xFFFF、BelowNormal、59.6s、外部进程未碰。"
    "产物docs/1270+1271+scripts/headroom_bin_experiment.py+results/headroom_bin_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1269（", "docs_cursor: 1271（" + SUMMARY + "**前班摘要保留如下**：1269（"),
    ("running: 1270 headroom bin实验（三臂两带，workers4）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 20:3x（docs/1266/1267）：",
     "next_chain: **⇒ 2026-11-14 20:5x（docs/1270/1271）：headroom bin重大正结果——errors降94%远超粮余79%/57%，width不增，1267真根因验证，1233粮余根因修正为headroom**——"
     "headroom_bin errors stage6 2164→117/stage6b 1203→74（两带−94%），fine_liang仅−79%/−57%；width不增（避免max_width代价）；head_claims6/5链真用。coverage塌带依赖（stage6−30%/stage6b保持，seal张力）。"
     "**chain下一步可自主候选（按价值）**：①**headroom bin+seal修复联合**（最高价值：errors降94%+seal修复coverage，1255三静态条件否证须新机制或接受no_seal代价，目标两带一致errors降+coverage保持）；"
     "②**headroom bin采纳评估**（若接受stage6 coverage代价errors降94%主收益，须两带errors稳健+owner权衡）；"
     "③**1233/1237正式修正**（粮余根因修正为headroom根因，硬规则4另写更正文档）；"
     "④**headroom bin+max_width交互**（headroom已width不增，max_width放宽是否进一步降errors）；⑤锚龄独立带复现/Ring2/Ring3。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗真根因（1271修正为headroom）/coverage塌粮余超界（1241）/guarded when蕴含（1245）/guarded effect包含（1249）/per-obs安全fallback（1255）/安全条件修seal（1245+1249+1255）/max_width纯改进（1259+1263）/max_width有Pareto拐点（1263）/方向B增益≈资源剩余（1267否证）/forage增益fixed_meal主导（1267否证）/headroom bin无效（1271否证errors降94%）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1271 headroom bin errors降94%须同引coverage塌带依赖；width不增；1267真根因验证；1233粮余根因修正为headroom；1263 max_width无拐点width代价；1255三静态条件否证；1229两带不一致；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 20:3x（docs/1266/1267）："),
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