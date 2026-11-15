"""One-shot bounded state patch for docs/1258-1259 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1258+1259 = 细化bin+max_width交互轮（chain，scripts层ChainLearner max_width参数src/未改MAX_CLAIM_WIDTH2.5默认不动，零新带复用Stage6/6b；"
    "预注册1258先落盘；owner本会话直接确认放权后推进）**。判 **stage6 V1_width_relaxes_coverage / stage6b V3_no_effect（coverage ceiling）** overall mixed_or_other。"
    "**三臂mw2.5/5.0/10.0 fine词汇标准seal**：stage6 mw10.0 forage_err457→83（−82%）/cov2368→3615（+53% cov_ratio1.527）/width5189→37697（7.3×）/carves55→9/claims23→9；"
    "stage6b mw10.0 err523→63（−88%）/cov3073→3090（ceiling）/width6287→32271（5.1×）/carves44→5。"
    "**核心**：放宽max_width⇒widen吸收反例（不分裂）⇒claims减carves减⇒errors大降两带稳健（−82%/−88%）+coverage恢复stage6（stage6b ceiling）；**代价width大增6–7×（预测变粗）**。"
    "精度/粗度权衡旋钮：因果框架主张精确可读区间，宽区间换低errors削弱可读性；rank含−width⇒width增rank降。不是免费午餐headline须同引width代价。"
    "1237细化bin coverage塌→1255安全条件三否证→1259放宽max_width另一路径（widen吸收）缓解seal张力但width代价。"
    "**局限**：width大增须同引；coverage恢复带依赖；粗区间owner权衡；本装置两带；诊断非采纳。"
    "**资源**：内存16.59GB、workers4、affinity=0xFFFF、BelowNormal、64.8s、外部进程未碰。"
    "产物docs/1258+1259+scripts/seal_maxwidth_experiment.py+results/seal_maxwidth_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1257（", "docs_cursor: 1259（" + SUMMARY + "**前班摘要保留如下**：1257（"),
    ("running: 1258 细化bin+max_width交互（三臂两带，workers4）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 19:4x（docs/1254/1255）：",
     "next_chain: **⇒ 2026-11-14 20:0x（docs/1258/1259）：max_width放宽errors大降82%/88%+coverage恢复stage6，但width大增6–7×代价（精度/粗度权衡）**——"
     "mw10.0 widen吸收反例⇒claims减carves减⇒errors大降两带稳健+coverage恢复stage6（stage6b ceiling）；width5189→37697/6287→32271。因果框架精确可读区间主张vs宽区间换低errors，rank含−width。"
     "1237→1255→1259闭环：放宽max_width是缓解seal张力另一路径但width代价。成文以v8(docs/1199)为权威版不变。"
     "**chain下一步可自主候选（按价值）**：①**max_width中间值扫描**（最高价值，4.0/6.0/8.0找errors/width Pareto前沿拐点，errors降而width可控，纯离线零新带）；"
     "②**max_width采纳权衡（owner项）**：errors大降vs width大增，若owner接受粗区间max_width5/10可缓解chain过拟合，须rank评估+两带一致+新预注册；"
     "③**细化bin+max_width联合采纳评估**（1237+1259联合errors大降+coverage恢复width代价权衡）；"
     "④**forage增益建模（1095方向B）**（预测增益≈资源剩余区间自然窄，比bin/max_width更根本）；⑤seal修复收口评估（1255三静态条件否证）/锚龄独立带复现/Ring2/Ring3。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗（1237细化对症）/coverage塌粮余超界（1241）/coverage塌其他条件缺失（1241）/guarded when蕴含（1245）/guarded effect包含（1249）/per-obs安全fallback（1255）/安全条件修seal（1245+1249+1255三否证）/max_width放宽纯改进无代价（1259 width大增）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1259 errors大降须同引width大增6–7×（精度/粗度权衡非免费午餐）；coverage恢复带依赖（stage6恢复/stage6b ceiling）；1255三静态条件否证；1249 effect guard否证；1245 seal修复带依赖；1237 errors大降稳健coverage带依赖；1229两带不一致；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 19:4x（docs/1254/1255）："),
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