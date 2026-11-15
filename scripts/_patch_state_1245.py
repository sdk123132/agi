"""One-shot bounded state patch for docs/1244-1245 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1244+1245 = seal策略改进实验轮（chain，scripts层subclass拦截seal/copy src/未改，零新带复用Stage6/6b日志；"
    "预注册1244先落盘；owner本会话直接确认放权后推进）**。判 **stage6 V2_coverage_recovers_errors_rise / stage6b V1_guarded_repairs**（两带不一致overall mixed_or_other带依赖）。"
    "**三臂fine_baseline/no_seal/guarded_seal**：stage6 guarded cov2368→3616（cov_ratio1.527恢复超coarse）但err457→617（err_ratio1.35代价）；stage6b guarded cov3073→3091（不塌）err523→384（err_ratio0.734修复）。"
    "**核心**：①seal修复带依赖——移除carve恢复coverage（验1241机制）但代价带依赖（stage6父边兜底不安全errors升/stage6b安全errors降），width大增5189→8662/6287→7741，不可池化②guarded_seal退化no_seal（forage端点两带全同）——guard条件region_contains(a.when,b.when)子边when更specific不蕴含父边几乎不满足，guarded carve26/11但forage端点≡no_seal。"
    "**自我更正v1装置缺陷**：三臂全同no_seal carves55（应0），读码+smoke证CausalChain.copy()硬编码CausalChain()致_propose/_rebase的copy丢失subclass⇒覆写copy保持subclass修正v2（no_seal carves0），v1保留。教训：subclass拦截须查copy/clone路径。"
    "**局限**：带依赖不写seal修复有效；guarded退化实质no_seal诊断；width代价须纳入采纳；诊断非采纳。"
    "**资源**：内存6.97GB、workers2、affinity=0xFFFF、BelowNormal、v2 106.3s、外部进程未碰。"
    "产物docs/1244+1245+scripts/seal_repair_experiment.py+results/seal_repair_20261114_v2.json（v1保留）**。"
)

EDITS = [
    ("docs_cursor: 1243（", "docs_cursor: 1245（" + SUMMARY + "**前班摘要保留如下**：1243（"),
    ("running: 1244 seal策略改进实验（三臂两带，workers2）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 17:4x（docs/1240/1241）：",
     "next_chain: **⇒ 2026-11-14 18:1x（docs/1244/1245）：seal修复带依赖（stage6代价V2/stage6b修复V1），guarded退化no_seal，copy装置缺陷更正**——"
     "移除carve恢复coverage（验1241）但代价带依赖（stage6父边兜底不安全errors+35%/stage6b安全errors−27%），width大增。guarded条件region_contains(a.when,b.when)失效（子边when不蕴含父边）⇒guarded≡no_seal。"
     "1233诊断→1237改进→1241塌缩真因→1245修复带依赖闭环。成文以v8(docs/1199)为权威版不变。"
     "**chain下一步可自主候选（按价值）**：①**精确guarded seal**（最高价值：guard条件改子边区间contains父边区间a.then.contains(b.then)即兜底安全真条件，或按obs动态判断父边兜底安全，新预注册+两带，目标解决stage6代价使两带一致V1）；"
     "②**细化bin+max_width交互**（放宽max_width让子边区间更宽contains父边，自然满足安全carve，与精确guarded互补）；"
     "③**细化bin采纳评估暂缓**（seal修复带依赖，须先解决stage6代价使两带一致V1再议采纳）；"
     "④forage增益建模为资源剩余函数（1095方向B比bin/seal更根本，备选）；⑤锚龄独立带复现/Ring2/Ring3/核验GLM后续。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗（1237细化对症）/coverage塌粮余超界假设（1241 C1=0）/coverage塌其他条件缺失假设（1241 C3=0）/guarded when蕴含条件（1245失效退化no_seal）/seal修复无条件有效（1245带依赖）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1245 seal修复带依赖须同引（stage6代价/stage6b修复）；guarded退化no_seal；width代价；1241诊断≠修复有效（1245证带依赖）；1237 errors大降稳健coverage带依赖；1233诊断≠改进有效；1229两带不一致；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 17:4x（docs/1240/1241）："),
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