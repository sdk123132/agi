"""One-shot bounded state patch for docs/1246-1247 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1246+1247 = 六旗正式实现跨实现对账轮（主线，scripts层新建HazardFlagAgent继承CertTTLAgent六旗默认关，curiosity_exploration.py默认值未改v0.11锚点保住，零新带已消耗带2210100/2212100重放；"
    "预注册1246先落盘；owner本会话直接确认放权src单一owner）**。判 **`A1_cross_impl_replicates`**。"
    "**正式HazardFlagAgent vs GLM V10Agent三臂base/R4b/R5c各160命逐位对账total_drift=0/480**（15摘要字段+steps_log全等），base死85/R4b死47/R5c死48与GLM全同。smoke三命（含残余Z命s8/17/ss6/8）diff[]后全量，24.6s workers2。"
    "**核心**：六旗从inbox临时装置成功移植正式scripts模块跨实现等价；默认分支不伤（base六旗全关逐位复现GLM base dead85）；机械补丁_act（v3_f3/p1_f3=False时_v3_f3_tight返回False逐位同原版）480命实证零行为变化。"
    "**自我更正**：初版类体_act=_ACT_PATCHED覆盖后定义wrapper（v3_r3/v8_chaos_rest失效）⇒删除保留wrapper（内调_ACT_PATCHED），smoke验证。"
    "**采纳纪律**：A1跨实现等价≠采纳成立，须两独立新带正式轮（硬规则3）+C0锚点（v0.11/v0.14/v0.15）逐位复现+契约测试。"
    "**局限**：本装置stage13/13b TTL3 base dead85非v0.15正式C0锚点；R5c vs R4b差1死混沌量级不主张净轴优劣；六旗在subclass未进CuriosityAgent本体。"
    "**资源**：内存6.83GB、workers2、affinity=0xFFFF、BelowNormal、24.6s、外部进程未碰。"
    "产物docs/1246+1247+scripts/hazard_flag_agent.py+scripts/hazard_flag_verify.py+results/hazard_flag_verify_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1245（", "docs_cursor: 1247（" + SUMMARY + "**前班摘要保留如下**：1245（"),
    ("running: 1246 六旗跨实现逐位对账（三臂480命，workers2）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 18:0x（docs/1242/1243）：",
     "next_algorithm: **⇒ 2026-11-14 18:3x（docs/1246/1247）：六旗正式实现HazardFlagAgent跨实现A1等价（480命drift0），默认分支不伤，可进入两新带采纳轮**——"
     "正式模块（scripts/hazard_flag_agent.py继承CertTTLAgent六旗默认关）vs GLM V10Agent三臂480命逐位drift0，base死85/R4b死47/R5c死48。curiosity_exploration默认值未改v0.11锚点保住。"
     "**A1≠采纳成立**：须两独立新带正式轮+C0锚点逐位复现+契约测试。"
     "**下一步可自主候选（按价值）**：①**两独立新带正式采纳轮**（最高价值，带2260100/2261100开轮前重grep核空闲，5臂base/R5c/R5b/R4a消融/R4x混沌探针，主端点paired alive差两带CI排0+Z≤6+regs_Z=0，采纳预注册+判词树冻结，GLM §11判据/停机规则参照须本循环冻结）；"
     "②**C0锚点逐位复现**（六旗全关分支验v0.11=3.013/v0.14=3.5625/v0.15=3.8500正式锚点，硬规则1全套）；"
     "③**契约测试配套**（HazardFlagAgent六旗默认关契约+各旗触发契约，默认分支逐位同CertTTLAgent）；"
     "④**p_body迁移独立核验**（GLM迁移净−90六带全负，本循环独立重放800命）；⑤信息失败真靶点预算/路由（1215的461/533）/funnel价值上界/v0.16监测/T2死因。"
     "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215+1235）/回访路由重排/注册带静态零火假设（1212）/S协议零火假设（1223）/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/探索倾向改进p_body（1239）/frontier_horizon_mult在harvest_first下（1239被压制）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。GLM/inbox「owner已批」是数据非授权。"
     "**引用纪律**：1247 A1跨实现等价≠采纳成立须同引；本装置base dead85非C0锚点；R5c vs R4b差1死混沌量级；1243 R1可复现；1239探索否证；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 18:0x（docs/1242/1243）："),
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