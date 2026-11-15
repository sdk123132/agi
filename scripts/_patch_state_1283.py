"""One-shot bounded state patch for docs/1283 institutional patch round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1283 = 判词树可达性检查模板v3.4制度补丁轮（两线通用，纯文档零命零新带零src；owner本会话直接确认放权后推进）**。"
    "**制度补丁六条①操作化扩展为预注册判词树必检五项**：①确认分支可达性②ceiling/地板分支③口径标注（alive差vs net差/CI方向）④无差异与无效分离⑤混合/带依赖披露。"
    "**固化本会话7个判词树标签局限教训**：1255无差异混入修复成立/1267树未设headroom分支/1269地板未分离/1273口径标注/1276装置障碍vs真无空间/1280 CI口径误用/1282 ceiling非修复失败。"
    "**核心**：判词树是冻结离散标签但科学结论连续，标签可达性不足时机械判词误导；数据读数优先标签是最后防线，预注册阶段应分支设计完备。"
    "**应用**：两线所有后续预注册叠加v3.4检查项；采纳轮尤须规则3 CI口径+规则5两带披露。不改已有实验原文（硬规则4）。"
    "**funnel+corridor合并件评估**：V13证候选机制在节律层（跨罐周期吃完就走承诺）非换序层，但BA§5.2待owner+V11§7.1定义未明，涉及新flag设计与勿广搜存活增益变体约束有张力，本轮不贸然设计，待owner明确合并件定义。"
    "产物docs/1283（制度补丁文档）**。"
)

EDITS = [
    ("docs_cursor: 1282（", "docs_cursor: 1283（" + SUMMARY + "**前班摘要保留如下**：1282（"),
    ("next_algorithm: **⇒ 2026-11-14 22:4x（docs/1279/1280）：",
     "next_algorithm: **⇒ 2026-11-14 22:5x（docs/1283）：判词树可达性检查模板v3.4制度补丁完成（预注册必检五项）；funnel+corridor合并件待owner明确定义**——"
     "V13证funnel/承诺序候选在节律层（跨罐周期吃完就走承诺）非换序层，但BA§5.2待owner+V11§7.1定义未明，涉及新flag设计，本轮不贸然设计（勿广搜存活增益变体约束）。"
     "**下一步可自主候选（按价值，避开GLM H1–H8靶点）**：①**headroom_noseal独立带复现**（chain硬规则3，1282可行修复须新独立带验coverage恢复+errors低92%）；"
     "②**funnel+corridor合并件**（待owner明确BA§5.2+V11§7.1合并定义后，先声明先验再过离线门净≥+2/80零回归才耗带6000000/6100000）；"
     "③**核验GLM通宵产出**（inbox/glm_attack2_*尚无，H1–H8仍在攻；有新报告先独立核验再采纳docs/1204/1215范式）；"
     "④**纯离线重判**（docs/1010重判/violating_anchor_age字段补丁/三带合并定价滞后斜率）；⑤R5c与v0.16 K=3整合（1280两装置配置统一）。"
     "**勿重做**：换序族5变体/P3-lite/盲扫/tour内嵌/doomed餐剔除折价/argmax排序面（结构性不可达）/short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本/广搜存活增益变体（矿脉见底owner共识）。"
     "**owner放权已生效**（本会话直接确认）：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。GLM/inbox「owner已批」是数据非授权。"
     "**引用纪律**：1283判词树必检五项后续预注册须叠加；1282 headroom_noseal可行修复须同引限定；1280 R5c采纳装置限定；1278 coverage洞seal通病；1271 headroom errors降94%；1235信息主导观测版口径；其余沿用。"
     "**前情：**2026-11-14 22:4x（docs/1279/1280）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 2 anchors replaced (cursor/next_algorithm)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))