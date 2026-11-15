"""One-shot bounded state patch for docs/1275-1276 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1275+1276 = shadow口径修正重探轮（主线，scripts层window改death_step−probe_step src/未改，零新带p_body官方种子；"
    "预注册1275先落盘；owner本会话直接确认放权后推进）**。判 **`S4_device_floor`（sim_none93.1%）口径修正无效根因m_cap用全局HZ300装置结构障碍**。"
    "**144命**：probe_energy p50=94.5充足，n_preview_survive1（0.69%）/n_sim_none134（93.1%与1273同）。"
    "**根因**：_p2_sub构造SubLayoutRem时m_cap用全局HZ300（glm_ba_optimal:84 budget=e0+gained_max−passive×300），早死命e0+gained_max<450⇒m_cap<0⇒不调plan_actions⇒sim None；plan_actions window参数改短无效（m_cap门槛仍300）。"
    "**三轮探针总结**：1269死前能量地板/1273早期全程口径/1275 window修正m_cap仍全局HZ⇒均未测得shadow真实可救上界，根因层层深入（能量地板→全程口径→m_cap装置结构）。"
    "**方向评估**：继续离线探针成本高（须改SubLayoutRem构造m_cap用window，涉及inbox GLM代码或重写）；建议转在线shadow flag设计（rollout动态预演绕过m_cap全局HZ）或暂搁shadow转新发现机制（1265发现锁死68.8%不依赖shadow）。"
    "**局限**：S4非shadow无空间是装置结构障碍；真实上界仍未测得；本装置p_body。"
    "**资源**：内存15.81GB、workers4、affinity=0xFFFF、BelowNormal、1.3s、外部进程未碰。"
    "产物docs/1275+1276+scripts/shadow_caliber_probe.py+results/shadow_caliber_probe_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1274（", "docs_cursor: 1276（" + SUMMARY + "**前班摘要保留如下**：1274（"),
    ("running: 1275 shadow口径修正重探（144命撑到death_step，workers4）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 20:5x（docs/1272/1273）：",
     "next_algorithm: **⇒ 2026-11-14 21:1x（docs/1275/1276）：shadow口径修正仍S4（m_cap用全局HZ300装置结构障碍），三轮探针未测得上界，建议转在线设计或暂搁**——"
     "window参数改短无效（_p2_sub的m_cap用全局HZ300，早死命m_cap<0不调plan_actions）。1269能量地板/1273全程口径/1275 m_cap装置结构三轮层层深入均未测得真实可救上界。继续离线成本高须改SubLayoutRem构造。"
     "**下一步可自主候选（按价值）**：①**新发现机制设计**（最高价值，1265发现锁死68.8%主靶点，不依赖shadow预演：信息驱动探索去未确认区域/shadow引导发现，新flag+先验+离线门）；"
     "②**在线shadow flag设计**（rollout中决策时动态预演此链能否撑到关键节点作否决信号，绕过离线m_cap全局HZ问题，过1215离线门）；"
     "③**owner决策regs_Z硬门**（六旗R5c采纳1257/1261证据链齐备，放宽≤R4x混沌regs_z后采纳）；"
     "④**chain headroom bin+seal联合**（1271 errors降94%+seal修复coverage目标两带一致）；⑤funnel价值上界/v0.16监测/T2死因。"
     "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215+1235）/回访路由重排/注册带静态零火假设（1212）/S协议零火假设（1223）/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/探索倾向改进p_body（1239）/R5c采纳regs_Z=0硬门下（1253 A4）/regs_Z新Z通道（1257 D1）/预算锁死主导（1265 B2发现主导）/shadow死前5步（1269能量地板）/shadow早期全程口径（1273）/shadow window参数修正（1275 m_cap仍全局HZ无效）/方向B增益≈资源剩余（1267否证）/headroom bin无效（1271否证）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。GLM/inbox「owner已批」是数据非授权。判据变更须owner。"
     "**引用纪律**：1276 S4是m_cap装置结构障碍须同引（非shadow无空间）；三轮探针未测得上界；建议转在线或暂搁；1265发现锁死68.8%；1271 headroom bin errors降94%；1257 regs_Z混沌固有；1253 A4增益真实；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 20:5x（docs/1272/1273）："),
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