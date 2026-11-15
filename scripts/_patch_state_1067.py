"""One-shot bounded state patch for docs/1067 round (auto-state-agi.md).

Replaces unique anchor substrings only; refuses if any anchor is not unique.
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

# 1. running: clear
EDITS.append((
    "running: docs/1066 K_B=1 short6 第三带仲裁（主线，band_algorithm 5600000，2026-11-13 13:4x 开跑，本循环唯一写入者）",
    "running: 无",
))

# 2. last_run
EDITS.append((
    "last_run: 2026-11-13 下午班续（docs/1064–1065：Stage3b 独立带复现，带 2200600–2200699 主带 n=100 + 2200700–2200719 T 子块 n=20，1280 命，判 `replication_failed`",
    "last_run: 2026-11-13 下午班续2（主线，docs/1066–1067：K_B=1 short6 第三带仲裁，band_algorithm 5600000–5604499 单段 n=1500 + 静态 5604500–5604699，27000 命，判 `underpowered_replication`——short6 第三带 ΔΔ=+1.67pp[+0.37,+2.97] 本带排 0、三带池化 +1.38pp[+0.63,+2.13] 排 0，但第二带 lo=−1.03<0 ⇒ 三带判词树第 3 条「每带下界>0」不满足、落第 7 条；sparse_8 三带全正 +2.33/+3.0/+3.07pp 池化 +2.8pp[+1.95,+3.65] 排 0 稳健加固；静界 T 协议 12000 命总开火 0、C0 704/704×2 逐位、零漂移 40/40；产物 results/kb1066_*.json、脚本 kb1066_{device,c0,run,judge}.py（kb1052_device 未改）；src/ 一字未改；本机时钟 13:4x–13:5x，workers=6，AC922 未调用，未装依赖；两线交替本轮主线）。**前班摘要保留如下**：docs/1064–1065：Stage3b 独立带复现，带 2200600–2200699 主带 n=100 + 2200700–2200719 T 子块 n=20，1280 命，判 `replication_failed`",
))

# 3. docs_cursor bump + prepend summary
EDITS.append((
    "docs_cursor: 1065（**1064+1065 = Stage3b 独立带复现（复用 CertTTLAgent 机制冻结，主带 2200600–2200699 n=100 + T 子块 2200700–2200719 n=20，1280 命）判 `replication_failed`",
    "docs_cursor: 1067（**1066+1067 = 主线 K_B=1 short6 第三带仲裁（复用 KBTriggerAgent 机制冻结，band_algorithm 5600000–5604499 单段 n=1500 + 静态 5604500–5604699，27000 命）判 `underpowered_replication`：short6 第三带 ΔΔ=+1.67pp[+0.37,+2.97] 本带排 0、三带池化 +1.38pp[+0.63,+2.13] 排 0、三带符号 +/±/+（第二带是低估非方向翻转），但第二带 lo=−1.03<0 ⇒ 三带判词树第 3 条「每族每带下界>0」不满足、第 4 条「short6 本带含 0」也不满足（本带已排 0）⇒ 落第 7 条；sparse_8 三带全正 +2.33/+3.0/+3.07pp、池化 +2.8pp[+1.95,+3.65] 排 0 稳健加固；G2 两族几乎只救不杀（sparse_8 净 24/short6 净 21）；静界 T 协议 12000 命总开火 0、C0 704/704×2 逐位、零漂移 40/40、泄漏零命中；capture sparse_8 0.598/short6 0.546 仍<1 不关闭缺口。**机制读数：short6 真实效应可能 ~1.4pp（池化排 0、第三带排 0、无负带），判词未确立是「每带独立过门标准未达」非「效应不存在」；sparse_8 三带稳健是 v0.16 强可采纳证据。下一步：采纳决策归 owner（可基于 sparse_8 三带+short6 池化排 0 写采纳预注册把 short6 列监测，或改判词树为池化+多数带口径再跑第四带，均属新预注册/owner 边界）；本轮不写采纳预注册**）。**前班摘要保留如下**：1064+1065 = Stage3b 独立带复现（复用 CertTTLAgent 机制冻结，主带 2200600–2200699 n=100 + T 子块 2200700–2200719 n=20，1280 命）判 `replication_failed`",
))

# 4. band_algorithm register new band (anchor on the trailing 下一未分配空窗 note)
EDITS.append((
    "**下一未分配空窗：offset +5600000**（5600000–5600979 + 5650000–5650079；未核实，下线开轮前必核）。",
    "**+5600000 已消耗（docs/1066/1067 K_B=1 short6 第三带仲裁，2026-11-13：单段 stride 1500 n=1500，实占 5600000–5604499（4500 raw = 1500 命 × 3 相位）+ 静态子块 5604500–5604699（200 数）；27000 命 + 静态 400 命；5604700–5609999 保留未消耗；凭据 results/kb1066_main.json 的 band_segment/consumed_seed_blocks；开轮前 Python 精确核验空闲，16 个 560xxxx 命中全为 record_hash 哈希子串误匹配 non-hash=0）**。**下一未分配空窗：offset +5700000**（5700000–5700979 + 5750000–5750079；未核实，下线开轮前必核）。",
))

# 5. next_algorithm prepend arbitration status
EDITS.append((
    "next_algorithm: **⇒ 2026-11-13 凌晨（docs/1030/1032）：deep_sweep 救援轮",
    "next_algorithm: **⇒ 2026-11-13 下午（docs/1066/1067）：K_B=1 short6 第三带仲裁判 `underpowered_replication`——short6 第三带 +1.67pp[+0.37,+2.97] 本带排 0、三带池化 +1.38pp[+0.63,+2.13] 排 0、三带符号 +/±/+（第二带低估非翻转），但第二带 lo<0 ⇒ 三带「每带下界>0」标准未达；sparse_8 三带全正 +2.33/+3.0/+3.07pp 池化 +2.8pp 排 0 稳健加固。**主线 K_B=1 现状：sparse_8 三带强可采纳证据；short6 指向真实 ~1.4pp 小效应但每带过门标准未达。采纳决策归 owner（可基于 sparse_8 三带+short6 池化排 0 写采纳预注册把 short6 列监测，或改判词树为池化+多数带口径再跑第四带，均新预注册/owner 边界）；v0.15 追认仍待 owner（D-2026-11-12-04）。p_body 末端预算与捕获缺口剩余 ~40–45% 仍是开着观察。下一主线候选：等 owner 采纳意向，或换机制类 p_body 候选（须新预注册+决策出口/剂量两道预门）。** **⇒ 2026-11-13 凌晨（docs/1030/1032）：deep_sweep 救援轮",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_algorithm / next_algorithm)")