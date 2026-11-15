"""One-shot bounded state patch for docs/1232-1233 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1232+1233 = 1095真根因深化诊断轮（chain，scripts层DiagLearner subclass只读重放src/未改，复用Stage6日志零新带；"
    "预注册1232先落盘；owner本会话直接确认放权后推进）**。判 **`V4_mixed`**（三原假设均不主导）+**第四机制真根因确认**。"
    "**高错误claim C05/C109/C112反例2343次**：split65（2.8%）/widen_only5（0.2%）/**无候选被丢弃2273（97.0%）全max_cut=0**；"
    "粮余进separators仅13（0.6%）/粮余cut竞争失败0/**粮余cut=0占2330（99.45%）**/最近≠吃的仅3（0.1%）。"
    "**三原假设否证**：H1cut竞争（失败0）/H2widen吸收（0.2%）/H3最近≠吃的（0.1%）均不成立。"
    "**真根因第四机制**：C05/C109 width已达max_width2.5上限⇒反例无法widen；粮余bin粗（仅10/20两档）⇒support与反例资源剩余落同bin（如都≥20）⇒粮余谓词cut=0无分离力⇒无separator⇒不split⇒_propose空候选⇒97%反例丢弃⇒链固化错误区间。"
    "no_cand_sample实证C05资源剩余连续递减75→68→64→...→50但粮余bin粗无法区分（nearest=consumed逐位等，H3否）。"
    "**深化1095**：链非没尝试用粮余（C111/C136用了且正确），是高错误claim反例97%被丢弃；1095方向A细化粮余bin对症（更细bin让同bin内剩余变化可区分⇒cut>0⇒可学习）。"
    "**架构含义**：因果框架可读性优势实证——过拟合根因精确追溯到具体claim具体条件缺失+具体更新失败机制（神经黑箱做不到），论文核心素材。"
    "**局限**：诊断≠改进有效（细化bin须新预注册验证）；本装置内；重建近似errors2203≈2200。"
    "**资源**：内存9.79GB、单进程、affinity=0xFFFF、BelowNormal、19.4s、外部GLM避让。"
    "产物docs/1232+1233+scripts/stage7_split_diag.py+results/stage7_split_diag_20261114_v2.json**。"
)

EDITS = [
    ("docs_cursor: 1231（", "docs_cursor: 1233（" + SUMMARY + "**前班摘要保留如下**：1231（"),
    ("running: 1232 1095真根因深化分裂诊断（复用Stage6日志零新带）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 16:0x（docs/1228/1229）：",
     "next_chain: **⇒ 2026-11-14 16:3x（docs/1232/1233）：1095真根因深化——97%反例无候选被丢弃，粮余bin粗99.45%无分离力**——"
    "高错误claim反例2343次97%被丢弃（width上限2.5无法widen+粮余bin粗cut=0无法split）。三原假设（cut竞争/widen吸收/最近≠吃的）均否证。"
    "真根因=粮余bin粗（10/20两档）同bin内资源剩余变化无分离力。1095方向A细化粮余bin对症。因果框架可读性优势实证（论文素材）。成文以v8(docs/1199)为权威版不变。"
    "**chain下一步可自主候选（按价值）**：①**细化粮余bin实验**（1095方向A对症，scripts层自定义词汇粮余0–5/5–15/15–30/30+，重跑fit/val测errors降，新预注册+新带+两带复现）；"
    "②**forage增益建模为资源剩余函数**（1095方向B，链预测增益≈最近资源剩余非固定区间）；"
    "③**判据语义调整**（1095方向C，forage预测增益>0非具体值）；④锚龄分布独立带复现（1217的94%）；⑤Ring2 use-check/Ring3负边泛化（1140）/核验GLM v3–v8后续。"
    "**勿重做**：注册带静态零火假设（1212证伪）/S协议零火假设（1223相位边界有火）/简单负边否决（1210误否97–99%）/order-only重排（1215五门全灭）/回访路由重排/TTL兜底（1221+1225收口）/相位局部化（1093失败）/epoch域章单独采纳（1229种子依赖）/1-ULP进src（1210开IN无增益）/1095三原假设（1233否证）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**引用纪律**：1233诊断≠改进有效须同引；1229两带不一致带依赖；1225的V2≠TTL普遍无用须同引1075；1217的94%样本单带；1219静态零火限T协议；1227 firing族间异质；1231 v0.16采纳带两限定；其余沿用。"
    "**前情：**2026-11-14 16:0x（docs/1228/1229）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (cursor/running/next_chain); band lines untouched (zero new band)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))