"""One-shot bounded state patch for docs/1240-1241 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1240+1241 = stage6 coverage塌缩诊断轮（chain，scripts层纯离线import复用1237装置src/未改，零新带复用Stage6/6b日志；"
    "预注册1240先落盘；owner本会话直接确认放权后推进）**。判 **`V3_seal_carve_dominant`**（两带一致C2_frac=1.000）。"
    "**lost forage转移机制分类**：stage6 n_lost1068/stage6b n_lost14，**两带100% C2_seal_carve**（when全真但被exception carve掉），C1粮余超界=0/C3其他条件缺失=0/C4异常=0。"
    "when_sat全0+carve_blocked_gt0全中（stage6样本carve5–9父边）；粮余全在bin内（liang_pred_sat5，p50=50/65）。coarse自检两带偏差0（2164/1203=1237）。"
    "**核心**：1237 coverage塌真因=seal carve副作用——细化子边carve父边（chain.py:96 seal）但子边when更specific不覆盖父边被carve区域⇒留洞⇒predict=None。"
    "**预注册先验证实**：fine粮余谓词覆盖完整⇒C1理论≈0实测0⇒「粮余超界」假设否证。两带机制一致（100%seal carve）规模带依赖（stage6洞1068/stage6b14）⇒解释1237coverage塌带依赖（同机制不同洞数）。"
    "**因果框架可读性优势再实证**（coverage塌精确追溯seal carve+子边覆盖缺口，论文素材）。"
    "**局限**：n_lost1068 vs 1237cov差996口径略异（均指塌，机制分类不受影响）；stage6b小样本；诊断非修复。"
    "**资源**：内存7.64GB、workers2、affinity=0xFFFF、BelowNormal、56.7s、外部进程未碰。"
    "产物docs/1240+1241+scripts/stage6_coverage_diag.py+results/stage6_coverage_diag_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1239（", "docs_cursor: 1241（" + SUMMARY + "**前班摘要保留如下**：1239（"),
    ("next_chain: **⇒ 2026-11-14 17:0x（docs/1236/1237）：",
     "next_chain: **⇒ 2026-11-14 17:4x（docs/1240/1241）：stage6 coverage塌缩真因=seal carve副作用（两带100%），粮余超界假设否证**——"
     "细化子边carve父边但子边when更specific不覆盖被carve区域⇒留洞⇒predict=None。C1粮余超界=0（先验证实）/C3其他条件缺失=0。两带机制一致规模带依赖（stage6洞1068/stage6b14）。"
     "1233诊断→1237改进→1241塌缩真因闭环深化。因果框架可读性优势再实证（论文素材）。成文以v8(docs/1199)为权威版不变。"
     "**chain下一步可自主候选（按价值）**：①**seal策略改进实验**（最高价值对症：seal时保证子边覆盖父边被carve区域，选项A子边when不满足处不carve父边保留fallback/选项B carve时放宽子边when，新预注册+两带复现测coverage恢复且errors保持低）；"
     "②**细化bin+max_width交互**（放宽max_width让子边when更宽自然覆盖被carve区域，与seal修复互补）；"
     "③**细化bin采纳评估**（若seal修复使两带一致V1 errors大降+coverage不塌，细化bin可纳入chain过拟合对症改进）；"
     "④forage增益建模为资源剩余函数（1095方向B比bin更根本，备选）；⑤锚龄独立带复现/Ring2/Ring3/核验GLM后续。"
     "**勿重做**：注册带静态零火假设（1212）/S协议零火假设（1223）/简单负边否决（1210）/order-only重排（1215+1235）/回访路由重排/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/1095三原假设（1233）/粮余bin粗（1237细化对症）/coverage塌粮余超界假设（1241否证C1=0）/coverage塌其他条件缺失假设（1241否证C3=0）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
     "**引用纪律**：1241 seal carve机制两带稳健但洞规模带依赖须同引；1241诊断≠修复有效；1237 errors大降稳健coverage带依赖；1233诊断≠改进有效（1237验证）；1229两带不一致；1235信息失败主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 17:0x（docs/1236/1237）："),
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
print("running line:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))