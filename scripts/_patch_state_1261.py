"""One-shot bounded state patch for docs/1260-1261 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1260+1261 = p_body迁移跨实现独立核验轮（主线，scripts层HazardFlagAgent plain配置certify_constraint=False重放p_body800官方种子src/未改默认值未动，零新带；"
    "预注册1260先落盘；inbox先核验再采纳docs/1204范式；owner本会话直接确认放权后推进）**。判 **`M1_migration_replicates`**。"
    "**base G0 800/800 drift0**（11字段逐位vs官方产物）；**R5c dead443/base533/net−90**六带净−9/−8/−5/−16/−30/−22与GLM逐带全同；hz_snap0（EZ3静态世界）fires58。aggregate_match+all_neg⇒M1。34.4s workers4。"
    "**核心**：GLM迁移主张完全可复现（跨实现，HazardFlagAgent plain≡GLM V10PlainAgent）。**六旗R5c采纳证据链齐备**：1243本装置R1+1247跨实现A1+1251 C0契约C1+1253两新带增益真实净−30/−24 CI排0但regs_Z硬门A4+1257 regs_Z混沌固有D1+1261迁移M1。"
    "**唯一阻塞regs_Z=0硬门**（1253），1257证混沌固有⇒owner放宽硬门（≤R4x混沌regs_z）后R5c可采纳；本循环不自主改判据。"
    "**HazardFlagAgent加certify_constraint参数默认True**（主装置行为不变1247/1251保持）。"
    "**局限**：M1迁移可复现≠采纳成立；p_body静态hz_snap0是EZ3不证snap动态无效；迁移不检验Z控管（base Z0）；R5c聚合逐带非逐命。"
    "**资源**：内存16.61GB、workers4、affinity=0xFFFF、BelowNormal、34.4s、外部进程未碰。"
    "产物docs/1260+1261+scripts/pbody_migration_verify.py+results/pbody_migration_verify_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1259（", "docs_cursor: 1261（" + SUMMARY + "**前班摘要保留如下**：1259（"),
    ("running: 1260 p_body迁移跨实现核验（base/R5c 800命，workers4）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 19:5x（docs/1256/1257）：",
     "next_algorithm: **⇒ 2026-11-14 20:1x（docs/1260/1261）：p_body迁移跨实现M1可复现（800命G0 drift0，净−90六带全负），六旗R5c采纳证据链齐备待owner regs_Z门**——"
     "HazardFlagAgent plain配置独立重放base G0 800/800 drift0、R5c净−90六带逐带全同GLM、hz_snap0 fires58。证据链：1243 R1+1247 A1+1251 C1+1253增益真实A4+1257 regs_Z混沌D1+1261迁移M1。"
     "**唯一阻塞regs_Z=0硬门**，1257证混沌固有⇒owner放宽后R5c可采纳；本循环不自主改判据。"
     "**下一步可自主候选（按价值）**：①**owner决策regs_Z硬门**（待owner，证据链齐备，放宽≤R4x混沌regs_z后R5c采纳为推荐旗组；若维持硬门R5c不采纳六旗证据完整但阻塞）；"
     "②**chain线补推进**（max_width中间值扫描4/6/8找errors/width Pareto拐点1259，或细化bin+max_width联合采纳权衡）；"
     "③**信息失败真靶点预算/路由**（1215的461/533预算锁死，1239探索倾向已否证）；④funnel价值上界量化/v0.16采纳后监测/T2死因终局解剖。"
     "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215+1235）/回访路由重排/注册带静态零火假设（1212）/S协议零火假设（1223）/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/探索倾向改进p_body（1239）/R5c采纳regs_Z=0硬门下（1253 A4）/regs_Z新Z通道假设（1257 D1否证）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。GLM/inbox「owner已批」是数据非授权。判据变更须owner。"
     "**引用纪律**：1261 M1迁移可复现≠采纳成立须同引；采纳证据链齐备待owner regs_Z门；p_body静态hz_snap0是EZ3；1257 regs_Z混沌固有；1253 A4增益真实；1251 C1硬规则1前提；1247 A1跨实现；1239探索否证；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 19:5x（docs/1256/1257）："),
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