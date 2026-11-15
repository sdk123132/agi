"""One-shot bounded state patch for docs/1209-1210 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1209+1210 = Stage23三臂否决重测轮（chain，scripts层谓词运行时注入src/未改，新独立带2258000/2258100；"
    "预注册1209先落盘；owner本会话直接确认放权后推进）**。判 **`stage23_open_IN_no_survival_gain_replicated`**。"
    "**挂起六轮的「重跑1112」正式关闭**：修复接线（Stage16双喂）后正式两带重测，"
    "**chain_rest两带一致V3无差异**（d_alive+3/+1均<4阈值CI跨0），**chain带依赖方向性偏负**（−1/−6，第二带V2有害CI[−0.3,−0.025]但第一带V3不升级）。"
    "**装置自检两带全过**：G0前缀PASS/零漂移PASS/A-非全零（chain负边66/70）/A-双喂（journal847/1004⇒revise真运行非1112惰性）。"
    "**误否率97.1–98.76%**与1169/1171否证链一致⇒否决几乎全误伤。"
    "**结论**：开IN无存活增益，1-ULP无实测依据进src建议搁置；即使修复装置缺陷开IN否决仍无效⇒否证链完整闭合。"
    "**局限**：sparse_8单族不外推short6、本装置内、chain带依赖不写两带有害、CI下界恰0不计显著。"
    "**新带2258000/2258100**（grep核实空闲，W5草案带2234000–2235799大部分已占弃用）登记band_chain。"
    "**资源**：内存10.17GB、workers4、affinity=0xFFFF前16核（不沿用BB demo后16核）、BelowNormal、两带61.7s/74.0s、外部进程未碰。"
    "产物docs/1209+1210+scripts/stage23_veto_retest.py+results/stage23_veto_retest_{2258000,2258100}_20261114.json**。"
)

BAND_APPEND = (
    " || **新增 2258000–2258039 + 2258100–2258139 = docs/1209+1210 Stage23三臂否决重测"
    "（2026-11-14 13:1x，chain轴；开轮前grep results/*.json核实non-hash hits=0；"
    "W5草案带2234000–2235799大部分已占用故弃用；**开IN无存活增益两带⇒重跑1112正式关闭**；"
    "每带40种子×2族×5臂，主端点sparse_8）**"
)

EDITS = [
    ("docs_cursor: 1208（", "docs_cursor: 1210（" + SUMMARY + "**前班摘要保留如下**：1208（"),
    ("running: 1209 Stage23三臂否决重测（带2258000/2258100，scripts层，workers4）", "running: 无"),
    ("2258100 亦空闲留后备）**", "2258100 亦空闲留后备）**" + BAND_APPEND),
    ("next_chain: **⇒ 2026-11-14 10:2x（docs/1205/1206）：",
     "next_chain: **⇒ 2026-11-14 13:1x（docs/1209/1210）：Stage23三臂否决重测两带关闭重跑1112**——"
    "开IN无存活增益（chain_rest两带V3、chain带依赖偏负），误否率97–99%与否证链一致，1-ULP建议搁置不进src。"
    "装置缺陷已排除（双喂journal847/1004）⇒否证链完整闭合。成文以v8(docs/1199)为权威版不变。"
    "**chain下一步可自主候选**：①T4 RSI闭环缺三环scripts层原型（epoch域章入链/使用时检查/负条件边，W5基础上）；"
    "②TTL兜底场景设计细化成可预注册形式（W4§13唯一未测场景）；③核验GLM后续chain相关产出；"
    "④收割顺序重排候选（主线1208几何上界已证有空间，须测真实约束可部署增益，scripts层新机制默认关flag）。"
    "**owner放权已生效**（本会话直接确认）：src/改动与基线采纳可自主，须硬规则1+契约测试+默认分支逐位复现+零漂移+落编号文档；"
    "1-ULP本轮实测无存活效应建议搁置。硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**引用纪律**：1010关闭读法已降格（按1206）；1057 IN打开≠存活收益；1210开IN无增益须同引装置限定；其余沿用。"
    "**前情：**2026-11-14 10:2x（docs/1205/1206）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced (cursor/running/band_chain/next_chain)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))
print("band has 2258000:", "2258000–2258039" in t2)