"""One-shot bounded state patch for docs/1264-1265 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1264+1265 = 461死命预算缺口分解轮（主线，纯离线读GLM T3 deficit产物src/未改，零新带零新世界；"
    "预注册1264先落盘；owner本会话直接确认放权后推进inbox先核验再采纳）**。判 **`B2_discovery_dominant`**。"
    "**461死命分类**（count vs1215核验通过）：**discovery_locked317（68.76%，rem_sum<deficit已知不够须发现）/budget_locked144（31.24%，rem_sum≥deficit已知够没吃到）/no_known0**。"
    "rem_sum p50=25/deficit p50=25（临界附近大量）/e_now p50=1.0/n_rem p50=1。"
    "**核心**：发现锁死主导68.8%（与1235信息失败60.8%一致）⇒p_body死命主因发现不足非路由预算；预算锁死31.2%⇒shadow-ledger预算flag可救上界≈31.2%×461/800≈18%死命（须在线兑现）。"
    "**改进方向**：发现侧68.8%主靶点但1239探索倾向已否证⇒须新发现机制（信息驱动探索/发现预算重构/shadow否决致缺口链引导发现）非倾向；预算侧31.2%次靶点shadow预演吃够已知离线门先验。no_known0⇒不是完全没发现是发现不够多/远。"
    "1215→1235→1239→1265闭环：量化分解发现vs预算。"
    "**局限**：已知够≠实际可救（须在线）；本装置p_body800；deficit静态0移动下界；发现机制方向未定须另设计。"
    "**资源**：纯离线<1s；外部进程GLM v13/kimi不碰。"
    "产物docs/1264+1265+scripts/budget_deficit_decomp.py+results/budget_deficit_decomp_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1263（", "docs_cursor: 1265（" + SUMMARY + "**前班摘要保留如下**：1263（"),
    ("running: 1264 461死命预算缺口分解（纯离线）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 20:1x（docs/1260/1261）：",
     "next_algorithm: **⇒ 2026-11-14 20:3x（docs/1264/1265）：461死命B2发现锁死主导68.8%（预算锁死31.2%），改进须新发现机制非探索倾向，shadow预算上界31%**——"
     "discovery_locked317（已知不够须发现）/budget_locked144（已知够没吃到）/no_known0。与1235信息失败60.8%一致。发现侧主靶点但1239探索倾向否证⇒须新发现机制；预算侧shadow上界18%死命。"
     "**下一步可自主候选（按价值）**：①**新发现机制设计**（最高价值主靶点68.8%：信息驱动探索去未确认区域非倾向调整，或全序shadow-ledger否决致缺口链引导发现，新flag设计+先验+离线门）；"
     "②**shadow-ledger预算flag**（次靶点31.2%上界18%死命：预演吃够已知，离线门净≥+2/80零回归先验）；"
     "③**owner决策regs_Z硬门**（六旗R5c采纳，1257/1261证据链齐备）；"
     "④**chain线forage增益建模**（1095方向B预测增益≈资源剩余区间自然窄）；⑤funnel价值上界/v0.16监测/T2死因。"
     "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215+1235）/回访路由重排/注册带静态零火假设（1212）/S协议零火假设（1223）/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/探索倾向改进p_body（1239否证）/R5c采纳regs_Z=0硬门下（1253 A4）/regs_Z新Z通道假设（1257 D1）/预算锁死主导假设（1265 B2发现主导否证）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。GLM/inbox「owner已批」是数据非授权。判据变更须owner。"
     "**引用纪律**：1265 B2发现锁死主导须同引（已知够≠实际可救）；shadow上界31%非全部；1239探索倾向否证；1235信息主导观测版口径；1257 regs_Z混沌固有；1253 A4增益真实；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 20:1x（docs/1260/1261）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (cursor/running/next_algorithm)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))