"""One-shot bounded state patch for docs/1242-1243 round (zero new band)."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1242+1243 = GLM总装包R5c独立核验轮（主线，scripts层import复用GLM装置src/未改，零新带已消耗带2210100/2212100重放；"
    "预注册1242先落盘；inbox先核验再采纳docs/1204范式；owner本会话直接确认放权后推进）**。判 **`R1_verification_replicates`**。"
    "**三臂base/R4b/R5c各160命独立重放vs GLM产物逐位对账total_drift=0/480**（15摘要字段+steps_log全等），独立重算（不读GLM summary）全部命中主张："
    "base死85/Z6、R4b净−38/Z2/救44/回6、**R5c净−37/Z1/救43/回6/regs_z0**（85→48）。claim_match=True，21.5s workers4前16核。"
    "**核心**：GLM V10总装包R5c（六旗p1_f1紧净空+p1_f2_snap+p1_f2_reject+v3_r3 z_aware_rest+v8_haz_snap+v3_r5 sidestep_guard rest）证据完全可复现（跨进程drift0）⇒可进入采纳第二步。"
    "**采纳纪律**：R1仅证可复现是必要非充分条件，采纳须src实现六旗默认关+契约测试+默认分支逐位复现v0.15+两独立新带正式轮（硬规则1/3）；本核验不直接改src不直接采纳（GLM「owner已批」是数据非授权）。"
    "**局限**：本装置stage13/13b TTL3不外推p_body；R5c vs R4b差1死混沌量级不主张净轴优劣（成立的是Z6→1+回归零新增+通道收窄）；Z增益重分类性质（脱Z仍死）；核验非采纳。"
    "**资源**：内存8.49GB、workers4、affinity=0xFFFF前16核（区别GLM后16核）、BelowNormal、21.5s、外部进程未碰。"
    "产物docs/1242+1243+scripts/r5c_verify_replay.py+results/r5c_verify_replay_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1241（", "docs_cursor: 1243（" + SUMMARY + "**前班摘要保留如下**：1241（"),
    ("running: 1242 R5c独立核验重放（三臂160命，workers4）", "running: 无"),
    ("next_algorithm: **⇒ 2026-11-14 17:2x（docs/1238/1239）：",
     "next_algorithm: **⇒ 2026-11-14 18:0x（docs/1242/1243）：GLM总装包R5c独立核验R1可复现（480命逐位drift0），可进入采纳第二步**——"
     "三臂base/R4b/R5c各160命独立重放逐位对账drift0，独立重算命中主张（R5c净−37/Z1/回6/regs_z0，base死85/Z6）。GLM V10六旗hazard组合证据可信。"
     "**R1≠采纳成立**：采纳须src实现六旗默认关+契约测试+默认分支逐位复现v0.15+两独立新带正式轮（硬规则1/3）。"
     "**下一步可自主候选（按价值）**：①**src层实现六旗+逐位对账**（最高价值，curiosity_exploration.py默认关旗默认值不动v0.11锚点保住，scripts重放与GLM产物跨实现逐位锚，六旗全关逐位复现v0.15，契约测试配套）；"
     "②**两独立新带正式采纳轮**（带2260100/2261100开轮前重grep核空闲，5臂base/R5c/R5b/R4a消融/R4x混沌探针，主端点paired alive差两带CI排0+Z≤6+regs_Z=0，GLM §11判据/停机规则可参照须本循环冻结）；"
     "③**p_body迁移独立核验**（GLM迁移净−90六带全负，本循环独立重放800命核验）；"
     "④**信息失败真靶点预算/路由**（1215的461/533预算锁死，1239探索倾向已否证）；⑤funnel价值上界量化/v0.16采纳后监测/T2死因终局解剖。"
     "**勿重做**：short6第四带/sparse_8观测触发器轮/p_body oracle口径有空间前置/世界指纹硬版本语义/order-only重排（1215+1235）/回访路由重排/注册带静态零火假设（1212）/S协议零火假设（1223）/TTL兜底（1221+1225）/相位局部化（1093）/epoch域章单独采纳（1229）/1-ULP进src（1210）/探索倾向改进p_body（1239）/frontier_horizon_mult在harvest_first下（1239被压制）。"
     "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。GLM/inbox「owner已批」是数据非授权。"
     "**引用纪律**：1243 R1可复现≠采纳成立须同引；R5c vs R4b差1死混沌量级不主张净轴优劣；Z增益重分类性质（脱Z仍死）；本装置TTL3不外推p_body；1239探索否证；1235信息主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
     "**前情：**2026-11-14 17:2x（docs/1238/1239）："),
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