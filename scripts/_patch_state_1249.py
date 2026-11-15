"""One-shot bounded state patch for docs/1248-1249 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1248+1249 = 精确guarded seal实验轮（chain，scripts层EffectGuardedSealChain subclass拦截seal/copy src/未改，零新带复用Stage6/6b日志；"
    "预注册1248先落盘；owner本会话直接确认放权后推进）**。判 **stage6 V2_coverage_recovers_errors_rise / stage6b V1_effect_guarded_repairs**（两带不一致mixed_or_other）+**effect contains guard假设否证**。"
    "**三臂**：stage6 effect_guarded f_err1094（err_ratio2.394，比no_seal617还高77%）/f_cov3616/carves22/width6925；stage6b effect_guarded f_err384/f_cov3091/carves5（≡no_seal）V1。"
    "**核心否证**：预注册先验「子边区间contains父边⇒fallback安全」被反证——stage6 effect_guarded比完全不carve更糟。机制（读码）：标准seal carve条件父不contains子，effect guard加子contains父⇒交集=区间不可比claim对（22次），这些carve移除父边兜底但子边不覆盖⇒落到错误区间⇒errors升。"
    "**结论**：effect contains不是正确修复guard；1245 when蕴含guard失效+1249 effect contains guard更糟⇒两静态guard均失败⇒seal carve安全性是per-obs动态性质不能用静态claim对条件刻画。seal内在张力（carve保accuracy伤coverage）带依赖。"
    "**局限**：带依赖不池化；effect guard否证是本装置读数；机制解释读码推断（per-obs归因未做）；诊断非采纳。"
    "**资源**：内存6.92GB、workers2、affinity=0xFFFF、BelowNormal、111.4s、外部进程未碰。"
    "产物docs/1248+1249+scripts/seal_guard_effect_experiment.py+results/seal_guard_effect_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1247（", "docs_cursor: 1249（" + SUMMARY + "**前班摘要保留如下**：1247（"),
    ("running: 1248 精确guarded seal实验（三臂两带，workers2）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 18:1x（docs/1244/1245）：",
     "next_chain: **⇒ 2026-11-14 18:4x（docs/1248/1249）：effect contains guard否证（stage6反更糟V2/stage6bV1），seal修复需per-obs动态判断**——"
     "effect_guarded stage6 errors1094比no_seal617还高（err_ratio2.394），机制：标准seal carve父不contains子+effect guard子contains父⇒交集区间不可比claim对carve引入额外errors。两静态guard（1245when蕴含/1249effect包含）均失败⇒seal安全性per-obs动态。"
     "1233→1237→1241→1245→1249闭环深化。成文以v8(docs/1199)为权威版不变。"
     "**chain下一步可自主候选（按价值）**：①**per-obs动态seal**（最高价值：carve决策per-obs判断父边兜底在该obs是否安全（父边预测holds真值⇒保留否则carve），或predict时动态fallback检查effect安全，新预注册+两带）；"
     "②**细化bin+max_width交互**（放宽max_width让子边区间更宽可能contains父边改变seal张力）；"
     "③**接受seal张力为已知代价**（若per-obs复杂，细化bin采纳接受stage6 coverage代价errors大降79%主收益，须owner权衡）；"
     "④forage增益建模为资源剩余函数（1095方向B比bin/seal更根本，备选）；⑤锚龄独立带复现/Ring2/Ring3/核验GLM后续。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗（1237细化对症）/coverage塌粮余超界假设（1241 C1=0）/coverage塌其他条件缺失假设（1241 C3=0）/guarded when蕴含条件（1245失效）/guarded effect包含条件（1249更糟否证）/seal修复无条件有效（1245带依赖）/静态claim对guard修seal（1245+1249均失败）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1249 effect guard否证须同引（stage6更糟）；seal修复需per-obs；1245 seal修复带依赖；1241诊断≠修复有效；1237 errors大降稳健coverage带依赖；1233诊断≠改进有效；1229两带不一致；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 18:1x（docs/1244/1245）："),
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