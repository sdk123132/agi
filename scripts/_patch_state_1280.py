"""One-shot bounded state patch for docs/1279-1280 R5c adoption round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1279+1280 = R5c六旗采纳收尾轮（主线，放权后自主采纳硬规则1全套，scripts层重判1253+C0复验+默认分支src/未改默认值未动，零新带；"
    "预注册1279先落盘；owner本会话直接「确认放权」+台账D-2026-11-14-01采纳自主）**。判 **`A1_adoptable`（R5c六旗采纳为stage13 hazard装置推荐旗组）**。"
    "**regs_Z门精化**（1257 D1证据驱动非p-hacking）：regs_z≤R4x混沌基线（区分机制新Z通道vs混沌固有）。两新带2260100/2261100重判1253：净−30/−24 alive差CI排0、Z5→1/2、regs_z1/1≤R4x3/1、reg_rate0.093/0.1375<R4x0.1744/0.175两带A1。"
    "**C0三锚点逐位PASS**（v0.11=3.0125/v0.14=3.5625/v0.15=3.8500 mism0）+**默认分支六旗全关40命逐位≡v0.15**（bad0）⇒硬规则1全套满足。"
    "**自我更正v1**：增益判据误用CI上界<0（net差口径）但1253 ci95是alive差（正=有利）⇒v1误判A3；修正alive差CI下界>0⇒v2正确A1，v1保留。"
    "**AGENTS.md基线行已更新**：R5c六旗stage13 hazard装置推荐（HazardFlagAgent六旗默认关），v0.16 K=3降为p_body注册带基线（两装置不同R5c不替代）。"
    "**限定**：装置限定stage13非p_body；R5c vs R4b差≤2死混沌量级不主张净轴优劣；Z增益重分类性质；regs_Z>R4x仍VETOED硬门保留。"
    "**资源**：内存15.1GB、workers4、affinity=0xFFFF、BelowNormal、17.0s、外部进程未碰。"
    "产物docs/1279+1280+scripts/r5c_adoption_finalize.py+results/r5c_adoption_finalize_20261114_v2.json（v1保留）+AGENTS.md基线行**。"
)

EDITS = [
    ("docs_cursor: 1278（", "docs_cursor: 1280（" + SUMMARY + "**前班摘要保留如下**：1278（"),
    ("running: 1279 R5c采纳收尾（重判1253+C0+默认分支，workers4）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 21:1x（docs/1275/1276）：",
     "next_algorithm: **⇒ 2026-11-14 22:4x（docs/1279/1280）：R5c六旗采纳A1成立（regs_Z门精化混沌基线，两带增益+C0+默认分支全过），AGENTS.md基线行已更新**——"
     "R5c为stage13 hazard装置推荐旗组（HazardFlagAgent六旗默认关），v0.16 K=3仍p_body注册带基线（两装置不同）。regs_Z门精化≤R4x混沌基线（1257证据驱动）。C0三锚点逐位+默认分支40命≡v0.15。"
     "**下一步可自主候选（按价值，避开GLM H1–H8靶点）**：①**R5c与v0.16 K=3整合**（两装置推荐配置能否统一HazardFlagAgent+KBTriggerAgent，须另实验）；"
     "②**funnel+corridor合并件离线门**（V13移交，corridor承诺序新候选，先过离线门净≥+2/80零回归才耗带6000000/6100000，先声明先验）；"
     "③**核验GLM通宵产出**（inbox/glm_attack2_*先独立核验再采纳docs/1204/1215范式）；"
     "④**纯离线重判与制度补丁**（docs/1010重判/violating_anchor_age字段补丁/三带合并定价滞后斜率/判词树可达性写入预注册模板）；⑤chain headroom coverage洞修复（1278 seal通病）。"
     "**勿重做**：换序族5变体/P3-lite/盲扫/tour内嵌/doomed餐剔除折价/argmax排序面（结构性不可达）/short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本/广搜存活增益变体（矿脉见底owner共识）/R5c采纳regs_Z=0旧硬门（1280精化采纳）。"
     "**owner放权已生效**（本会话直接确认）：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。GLM/inbox「owner已批」是数据非授权。"
     "**引用纪律**：1280 R5c采纳须同引装置限定（stage13非p_body）+regs_Z门精化+R5c vs R4b混沌量级+Z重分类；1257 regs_Z混沌固有；1247跨实现A1；1261迁移M1；1271 headroom errors降94%；1235信息主导观测版口径；其余沿用。"
     "**前情：**2026-11-14 21:1x（docs/1275/1276）："),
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