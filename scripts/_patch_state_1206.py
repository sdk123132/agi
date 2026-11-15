"""One-shot bounded state patch for docs/1205-1206 round (auto-state-agi.md)."""
import io
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1205+1206 = 已关闭路线证据资格重判轮（两线综合，纯离线零新带零新世界零实验；"
    "预注册1205先落盘；不改任何原文硬规则4）**。判 **`rejudge_downgrade_confirmed`**。"
    "**⚠恢复实质推进**：此前1203收敛暂停，恢复条件=inbox新高价值发现；本轮核实游标已到1204（夜班核实落盘）、"
    "inbox新增glm_attack_brief与glm_audit_closed_evidence（W8审计）⇒恢复条件满足。"
    "**W8审计C16最高优先项独立重算全部命中**（scripts/_verify_1010_rejudge.py只读非引散文）："
    "**1010 pilot A=0.95/oracle=0.85（oracle−A=−0.10）、M3_bite_disk_deflated违例=0（恒保守D2）、"
    "mutation_all_failed=False；1012 plan_gap=−0.15/−0.20（oracle被fullinfo支配D4）；"
    "1006 r-free 2/165 vs r-pinned 145/165、IN两侧≡0；1057 IN重开182次0违例全由≥2锚点支撑但存活未判D6 0.30<D 0.45**。"
    "**主更正C16**：docs/1010 closed_no_headroom路线级关闭读法**不够格**，降格为「单域外切装置+饱和试点（A=0.95）+"
    "被支配oracle天花板上未测；IN已由1057重开」——三条件各缺陷（①饱和试点非候选无空间②被支配天花板恒假门D4③M3恒保守扰动D2）"
    "+IN致残未建即关+1056/1057已换装重开。**这是记账更正非翻案为有增益**（1010判决词按1007§6不计成败语义本身诚实）。"
    "**附带更正**：C14③确定性路线无空间标not_established（P臂/A臂认证咬中未达成仍够格分层）；"
    "C12 1051任何成功率流收窄为进餐率与能量流band3 sparse_8 in-sample；C6 1016关闭对象是退化实现非绝对门形式。"
    "**可安心封账不翻案**：C4/C5/C7/C9/C10弱/C11冻结/C13/C15/C1/C2。"
    "**制度补丁四类缺陷并入预注册自查**：D1分母非零/D2无恒保守扰动/D3无自加约束/D4天花板先核被支配+确认分支可达。"
    "**不代签owner项**（v0.16采纳/1-ULP改src/funnel批带6000000-6100000只给前置）。"
    "**资源**：内存10.4GB、纯离线零实验、未碰其他应用进程。产物docs/1205+1206+scripts/_verify_1010_rejudge.py，无新results**。"
)

EDITS = [
    ("docs_cursor: 1204（", "docs_cursor: 1206（" + SUMMARY + "**前班摘要保留如下**：1204（"),
    ("next_algorithm: **⇒ 2026-11-14 05:0x（docs/1202/1203）：",
     "next_algorithm: **⇒ 2026-11-14 10:2x（docs/1205/1206）：⚠恢复实质推进（inbox新发现核验采纳）**——"
    "W8关闭证据审计C16独立重算命中，**docs/1010 closed_no_headroom降格为装置受限未测（IN已由1057重开）**，"
    "附带C14③not_established/C12范围收窄/C6退化实现口径；制度补丁D1-D4并入预注册自查。"
    "**下一步可自主候选（按价值）**：①**C8收割顺序2-opt几何探针**（零新世界，测1015未覆盖的74%步数顺序分量，W8§2.3）；"
    "②**T1/T2离线失败模式解剖**（核验GLM后续产出：60.9pp缺口信息vs搜索分离、85死命终局解剖）；"
    "③**Stage23三臂veto重测**（scripts层W5草案带2234000–2235799，主端点sparse_8单族，BB反例卡自检，关闭挂起六轮的重跑1112；开工前grep核band空闲）；"
    "④三带合并定价触发滞后斜率（n=1104纯离线）；⑤violating_anchor_age字段补丁（一行装置升级）。"
    "**勿重做**：short6第四带（结构性无效）/sparse_8观测触发器轮（按构造underpowered）/p_body oracle口径有空间前置（no_room_closed）/世界指纹硬版本语义（双重否证）。"
    "**owner签字三项只备料不执行**：①v0.16采纳（留一带脆弱+strong禁外推）②1-ULP内缩修法（src须指定单一owner+Stage23实测存活）③funnel新带6000000/6100000（批带+预注册+两带复现，离线100%≠在线兑现）。"
    "**前情：**2026-11-14 05:0x（docs/1202/1203）："),
    ("next_chain: **⇒ 2026-11-14 05:0x（docs/1202/1203）：",
     "next_chain: **⇒ 2026-11-14 10:2x（docs/1205/1206）：⚠恢复实质推进**——成文以v8(docs/1199)为权威版不变；"
    "本轮chain相关=关闭判据资格重判（1010降格、C14③/C12/C6附带更正、制度补丁D1-D4）。"
    "**chain下一步可自主候选**：①T4 RSI闭环缺三环scripts层原型（epoch域章入链/使用时检查/负条件边，W5原型基础上，动src只写设计）；"
    "②TTL兜底场景设计细化成可预注册形式（W4§13唯一未测场景）；③核验GLM后续chain相关产出。"
    "**owner边界不变**：改src须指定单一owner（blocking⑭）；采纳/批带/外发须owner直接指示。"
    "**引用纪律**：1010关闭读法已降格（按1206）；1057 IN打开≠存活收益；其余沿用（成文v8、[12]按1201、三上游按1193、决策层增益同引1167+1169+1171、1129/1131禁引）。"
    "**前情：**2026-11-14 05:0x（docs/1202/1203）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced; band lines untouched (zero new band); running was never set")
t2 = F.read_text(encoding="utf-8")
m = re.search(r"^docs_cursor:\s*(\d+)", t2, re.M)
print("cursor:", m.group(1) if m else "?")
m = re.search(r"^running:\s*(\S+)", t2, re.M)
print("running:", m.group(1) if m else "?")
print("has_1206:", "1206" in t2)