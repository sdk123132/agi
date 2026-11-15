"""One-shot bounded state patch for docs/1236-1237 round."""
import io, re, sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

SUMMARY = (
    "**1236+1237 = 细化粮余bin实验轮（chain，scripts层REGISTRY运行时注入src/未改，复用Stage6/6b两带日志零新世界；"
    "预注册1236先落盘；owner本会话直接确认放权后推进）**。判 **stage6`V3_collapse`/stage6b`V1_fine_effective`**（两带不一致⇒带依赖方向性）。"
    "**coarse vs fine（cut5/15/30/45/60注入10新谓词）**：stage6 forage_err2164→457（降78.9%）但forage_cov3364→2368塌29.6%（cov_ratio0.704）⇒V3；"
    "stage6b forage_err1203→523（降56.5%）forage_cov3087→3073不塌（0.996）⇒V1。粮余claims stage6 7→13/stage6b 2→9。"
    "**核心**：细化bin对症确认（1233真根因粮余bin粗⇒细化后cut>0可分离⇒分裂粮余子边⇒forage errors大降79%/57%两带稳健）。"
    "coverage带依赖（stage6塌/stage6b不塌）＝细化副作用（更specific claim覆盖更窄区域，stage6某些forage转移落无claim区）。errors大降是真改进。"
    "**1233诊断→1237改进闭环成立**（因果框架读懂过程→精确修复实证，论文素材）。"
    "**局限**：带依赖不写完全有效；errors大降稳健；coverage塌≠无用；width上限2.5未变（后续测交互）；本装置内。"
    "**资源**：内存9.57GB、workers4、affinity=0xFFFF、BelowNormal、49.4s、外部进程未碰。"
    "产物docs/1236+1237+scripts/fine_grain_bin_experiment.py+results/fine_grain_bin_20261114.json**。"
)

EDITS = [
    ("docs_cursor: 1235（", "docs_cursor: 1237（" + SUMMARY + "**前班摘要保留如下**：1235（"),
    ("running: 1236 细化粮余bin实验（coarse/fine两带日志重放，workers4）", "running: 无"),
    ("next_chain: **⇒ 2026-11-14 16:3x（docs/1232/1233）：",
     "next_chain: **⇒ 2026-11-14 17:0x（docs/1236/1237）：细化粮余bin对症有效forage errors大降79%/57%但coverage带依赖**——"
    "stage6降79%但覆盖塌V3/stage6b降57%不塌V1。1233诊断→1237改进闭环成立（因果框架读懂过程→精确修复实证）。"
    "errors大降两带稳健，coverage塌是细化副作用（specific claim覆盖窄）。成文以v8(docs/1199)为权威版不变。"
    "**chain下一步可自主候选（按价值）**：①**stage6 coverage塌缩诊断**（哪些forage转移落无claim区，粮余bin边界还是其他条件缺失，纯离线）；"
    "②**细化bin+max_width交互**（放宽max_width是否恢复coverage保持低errors，新预注册）；"
    "③**forage增益建模为资源剩余函数**（1095方向B，比bin更根本）；④细化bin采纳评估（若coverage塌缩可解决两带一致V1）；⑤锚龄分布独立带复现/Ring2/Ring3/核验GLM后续。"
    "**勿重做**：注册带静态零火假设（1212证伪）/S协议零火假设（1223）/简单负边否决（1210误否97–99%）/order-only重排（1215+1235信息主导）/回访路由重排/TTL兜底（1221+1225收口）/相位局部化（1093失败）/epoch域章单独采纳（1229种子依赖）/1-ULP进src（1210无增益）/1095三原假设（1233否证）/粮余bin粗（1237细化对症）。"
    "**owner放权已生效**：src/改动与采纳可自主须硬规则1；硬边界（删除/外发/不可逆/超仓库）仍绝不自主。"
    "**引用纪律**：1237 errors大降稳健但coverage带依赖须同引；1233诊断≠改进有效（1237已验证）；1229两带不一致；1235信息失败主导观测版口径；1231 v0.16采纳带两限定；其余沿用。"
    "**前情：**2026-11-14 16:3x（docs/1232/1233）："),
]

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:50]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (cursor/running/next_chain); band lines untouched (zero new band)")
t2 = F.read_text(encoding="utf-8")
print("cursor:", re.search(r"^docs_cursor:\s*(\d+)", t2, re.M).group(1))
print("running:", re.search(r"^running:\s*(\S+)", t2, re.M).group(1))