"""One-shot bounded state patch for docs/1262-1263 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1262+1263 = max_width中间值扫描轮（chain，scripts层ChainLearner max_width五臂2.5/4/6/8/10 src/未改默认2.5不动，零新带复用Stage6/6b；"
    "预注册1262先落盘；owner本会话直接确认放权后推进）**。判 **`P2_tradeoff_monotone`**（两带一致无Pareto拐点）。"
    "**五臂**：stage6 mw4 err_ratio0.698/width_ratio2.58、mw10 err0.182/width7.26；stage6b mw6 err0.629/width2.40、mw10 err0.121/width5.13。无臂满足err≤0.5且width≤3×⇒无拐点。"
    "**关键非线性**：errors大降集中mw8→10（stage6 274→83/stage6b 314→63），机制资源剩余值域大需width≥~10才widen吸收大部分反例；mw<8缓降。"
    "**权衡前沿**：mw4 errors−30%/−3% width2.6×/1.4×（重精确）；mw6–8 errors−37~40% width2.4–4.7×（折中）；mw10 errors−82%/−88% width5–7×（重errors）。无拐点⇒采纳是价值权衡（精确vs准确）非技术最优须owner偏好。"
    "1259三点→1263五点确认单调权衡无拐点+mw8→10非线性。细化bin过拟合max_width缓解有收益但必有width代价。"
    "**局限**：无拐点本装置读数；width代价须同引；拐点候选非采纳；stage6b coverage ceiling。"
    "**资源**：内存16.48GB、workers4、affinity=0xFFFF、BelowNormal、100.7s、外部进程未碰。"
    "产物docs/1262+1263+scripts/seal_maxwidth_scan.py+results/seal_maxwidth_scan_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1261（", "docs_cursor: 1263（" + SUMMARY + "**前班摘要保留如下**：1261（"),
    ("running: 1262 max_width中间值扫描（五臂两带，workers4）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 20:0x（docs/1258/1259）：",
     "next_chain: **⇒ 2026-11-14 20:2x（docs/1262/1263）：max_width扫描P2无Pareto拐点（errors降必伴width增），mw4权衡点/mw10 errors最优width5–7×**——"
     "五臂2.5/4/6/8/10两带无臂满足err≤0.5且width≤3×；errors大降集中mw8→10（资源剩余值域需width≥10 widen吸收）。权衡前沿mw4重精确/mw10重errors，采纳是价值权衡须owner偏好。"
     "1237→1255→1259→1263闭环：max_width缓解有收益但必有width代价无免费拐点。成文以v8(docs/1199)为权威版不变。"
     "**chain下一步可自主候选（按价值）**：①**forage增益建模（1095方向B）**（最高价值：预测增益≈资源剩余区间自然窄，可能比max_width放宽更根本避免width代价，新预注册+两带）；"
     "②**max_width采纳权衡（owner项）**：无拐点价值权衡，重errors选mw10重精确选mw4，须rank评估+新预注册；"
     "③**细化bin+max_width联合采纳评估**（若owner接受width代价，1237+mw10联合errors大降+coverage恢复）；"
     "④seal修复收口评估（1255三静态条件否证）/锚龄独立带复现/Ring2/Ring3/核验GLM后续。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗（1237细化对症）/coverage塌粮余超界（1241）/coverage塌其他条件缺失（1241）/guarded when蕴含（1245）/guarded effect包含（1249）/per-obs安全fallback（1255）/安全条件修seal（1245+1249+1255三否证）/max_width纯改进无代价（1259+1263 width增）/max_width有Pareto拐点（1263 P2否证）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1263 P2无拐点须同引（errors降必伴width增）；mw8→10非线性；权衡非技术最优；1259 width大增6–7×；1255三静态条件否证；1237 errors大降稳健coverage带依赖；1229两带不一致；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 20:0x（docs/1258/1259）："),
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