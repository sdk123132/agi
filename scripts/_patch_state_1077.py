"""One-shot bounded state patch for docs/1077 round (auto-state-agi.md).

Replaces unique anchor substrings only; refuses if any anchor is not unique.
Zero new band this round (offline synthesis), so band_algorithm NOT touched.
Internal _-prefix script.
"""
import io
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
F = ROOT / "auto-state-agi.md"
text = F.read_text(encoding="utf-8")

EDITS = []

EDITS.append((
    "running: docs/1076 主线 K_B=1 三带证据离线整合（零新带，2026-11-13 15:2x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续6（chain，docs/1074–1075：Stage3b ttl3_eid 健全性确立，探针带 2202600–2202899 hyb_ref n=300 筛出 4 判别力种子 D=[202,264,274,278] 基线 26 违例 + short6 对照带 2202900–2202999 n=100 + T 子块 2203000–2203019，判 `ttl3_soundness_established_two_bands`",
    "last_run: 2026-11-13 下午班续7（主线，docs/1076–1077：K_B=1 三带证据离线整合，零新带零新世界，纯离线读 kb1052/kb1054/kb1066 产物重算，判 `kb1_sparse8_robust_short6_thin`——sparse_8 三带全正 +2.33/+3.0/+3.07pp 池化 +2.8pp[+1.95,+3.65] 排 0、G2 净救 24/22/24、捕获率 0.6566→0.598→0.5932 递减警示；short6 三带 +/±/+（第二带含 0）池化 +1.38pp[+0.63,+2.13] 排 0 但每带过门未达；池化与 1066 逐位核对一致；厘清 K_B=1=v0.16(K=3) 的 B 侧参数变体；附采纳预注册草案 docs/1077 §6（只草案不采纳，采纳权 owner）；产物 results/kb1076_synthesis_20261113.json、脚本 kb1076_synthesis.py；src/ 一字未改；本机时钟 15:2x–15:3x，workers=6，AC922 未调用，未装依赖；两线交替本轮主线）。**前班摘要保留如下**：docs/1074–1075：Stage3b ttl3_eid 健全性确立，探针带 2202600–2202899 hyb_ref n=300 筛出 4 判别力种子 D=[202,264,274,278] 基线 26 违例 + short6 对照带 2202900–2202999 n=100 + T 子块 2203000–2203019，判 `ttl3_soundness_established_two_bands`",
))

EDITS.append((
    "docs_cursor: 1075（**1074+1075 = chain Stage3b ttl3_eid 健全性确立（复用 CertTTLAgent 机制冻结，探针带 2202600–2202899 hyb_ref n=300 + short6 对照带 2202900–2202999 n=100 + T 子块 2203000–2203019）判 `ttl3_soundness_established_two_bands`",
    "docs_cursor: 1077（**1076+1077 = 主线 K_B=1 三带证据离线整合（零新带零新世界，纯离线读 kb1052/kb1054/kb1066 产物重算）判 `kb1_sparse8_robust_short6_thin`：sparse_8 三带全正 +2.33/+3.0/+3.07pp、池化 n=4500 +2.8pp[+1.95,+3.65] 排 0、G2 净救 24/22/24、捕获率 0.6566→0.598→0.5932 递减警示；short6 三带 +/±/+（第二带含 0）、池化 +1.38pp[+0.63,+2.13] 排 0 但每带过门未达（硬规则3 不宣称两族确立）；池化与 1066 judge 逐位核对一致（两族 match=True）。**厘清 K_B=1=v0.16(K=3) 双信号触发器的 B 侧参数变体（kb3=v0.16，ΔΔ=kb1−kb3 是 K 3→1 边际增益）；取舍：K=3 两族三带确立（1046，§A 草案）、K=1 sparse_8 更强但 short6 薄。附采纳预注册草案 docs/1077 §6（v0.16-kb1=v0.15+KBTriggerAgent k_b=1，判据 C0 三锚点+7×80 登记带仲裁+词表+short6 监测；只草案不采纳，采纳权 owner）。下一步主线：等 owner 采纳意向（v0.16(K=3) §A / v0.16-kb1 §6 / 暂不采纳），或换机制类 p_body 候选（须新预注册+决策出口/剂量两道预门）；捕获率递减追查须新预注册**）。**前班摘要保留如下**：1074+1075 = chain Stage3b ttl3_eid 健全性确立（复用 CertTTLAgent 机制冻结，探针带 2202600–2202899 hyb_ref n=300 + short6 对照带 2202900–2202999 n=100 + T 子块 2203000–2203019）判 `ttl3_soundness_established_two_bands`",
))

EDITS.append((
    "next_algorithm: **⇒ 2026-11-13 下午（docs/1066/1067）：K_B=1 short6 第三带仲裁判 `underpowered_replication`",
    "next_algorithm: **⇒ 2026-11-13 下午（docs/1076/1077）：K_B=1 三带证据离线整合判 `kb1_sparse8_robust_short6_thin`——sparse_8 三带全正池化 +2.8pp[+1.95,+3.65] 排 0 稳健、short6 池化 +1.38pp 排 0 但第二带含 0 每带过门未达；厘清 K_B=1=v0.16(K=3) 的 B 侧参数变体；采纳预注册草案 docs/1077 §6 已备（只草案不采纳）。**主线采纳决策归 owner：可选 (a) v0.16(K=3) 两族三带确立（agentF1_handoff §A）(b) v0.16-kb1 sparse_8 更强 short6 列监测（docs/1077 §6）(c) 暂不采纳。v0.15 追认仍待 owner（D-2026-11-12-04）。下一主线候选：等 owner 采纳意向，或换机制类 p_body 候选（须新预注册+决策出口/剂量两道预门）；捕获率 sparse_8 三带递减追查须新预注册（1050 已判 underpowered）。** **⇒ 2026-11-13 下午（docs/1066/1067）：K_B=1 short6 第三带仲裁判 `underpowered_replication`",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced (running / last_run / docs_cursor / next_algorithm); band_algorithm untouched (zero new band)")