"""One-shot bounded state patch for docs/1069 round (auto-state-agi.md).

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

# 1. running clear
EDITS.append((
    "running: docs/1068 Stage3b TTL 短档穷举（chain，band_chain 2200800，2026-11-13 14:2x 开跑，本循环唯一写入者）",
    "running: 无",
))

# 2. last_run
EDITS.append((
    "last_run: 2026-11-13 下午班续2（主线，docs/1066–1067：K_B=1 short6 第三带仲裁，band_algorithm 5600000–5604499 单段 n=1500 + 静态 5604500–5604699，27000 命，判 `underpowered_replication`",
    "last_run: 2026-11-13 下午班续3（chain，docs/1068–1069：Stage3b TTL 短档穷举{3,5,10,15,25}+即时作废，band_chain 2200800–2200899 主带 n=100 + T 子块 2200900–2200919，1560 命，判 `device_fidelity_suspect`——short6 全档 0 违例（hyb_ref 88→0 机制有效、主张保留 1.03、静界 0 误作废、T 主张保留 1.0），但 sparse_8 本带 hyb_ref 自身 0 违例无判别力（种子运气，1065 同族 27 违例）⇒ G-fidelity 门拦下伪确立；各档主张量逐位同 5889/10230、TTL 短档边际本带无法区分；C0 逐位、零漂移 5/5；产物 results/stage3b_ttlgrid_2200800_20261113.json、脚本 stage3b_ttlgrid_run.py（cert_ttl_agent 未改）；src/ 一字未改；本机时钟 14:2x–14:3x，workers=6，AC922 未调用，未装依赖；两线交替本轮 chain）。**前班摘要保留如下**：docs/1066–1067：K_B=1 short6 第三带仲裁，band_algorithm 5600000–5604499 单段 n=1500 + 静态 5604500–5604699，27000 命，判 `underpowered_replication`",
))

# 3. docs_cursor bump + prepend summary
EDITS.append((
    "docs_cursor: 1067（**1066+1067 = 主线 K_B=1 short6 第三带仲裁（复用 KBTriggerAgent 机制冻结，band_algorithm 5600000–5604499 单段 n=1500 + 静态 5604500–5604699，27000 命）判 `underpowered_replication`",
    "docs_cursor: 1069（**1068+1069 = chain Stage3b TTL 短档穷举{3,5,10,15,25}+即时作废（复用 CertTTLAgent 机制冻结，band_chain 2200800–2200899 主带 n=100 + T 子块 2200900–2200919，1560 命）判 `device_fidelity_suspect`：short6 全档 0 违例（hyb_ref 88→0、主张保留 1.03、静界 instant/dual 全 0、T 主张保留率全 1.0 短 TTL 静界代价为零），但 sparse_8 本带 hyb_ref 自身 0 违例无判别力（种子运气，1065 同族 27 违例）⇒ G-fidelity 门（hyb_ref 须∈[10,200]）拦下伪确立；各档主张量逐位同 5889/10230、instant_eid 同 389/775，TTL 短档边际本带无法区分（sparse_8 无违例可修、short6 即时作废已全覆盖）；C0 逐位、零漂移 5/5。**读数：short6 健全已三带一致（1063/1065/本轮），即时作废 K=1 是 short6 健全关键、ttl25 已够不需更短；sparse_8 健全仍需 TTL+即时作废互补（1065）但最佳档位待有判别力带确定。下一步：换 sparse_8 hyb_ref 仍违例的带（如 2200600 或新带先跑 hyb_ref 探针筛有判别力种子块）重测 TTL 短档对 sparse_8 边际；本轮不确立任何档（G-fidelity 拦下+单带）；健全性确立前不接 ChainLearner 闭环**）。**前班摘要保留如下**：1066+1067 = 主线 K_B=1 short6 第三带仲裁（复用 KBTriggerAgent 机制冻结，band_algorithm 5600000–5604499 单段 n=1500 + 静态 5604500–5604699，27000 命）判 `underpowered_replication`",
))

# 4. band_chain register new bands (anchor on trailing 下一空窗 note)
EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，开轮前必核）",
    "；**2200800–2200899（docs/1068/1069 Stage3b TTL 短档穷举主带，2026-11-13，100 种子三相位 1400 命，results/stage3b_ttlgrid_2200800_20261113.json；开轮前 Python 精确核验空闲 non-hash=0）**；**2200900–2200919（docs/1068/1069 Stage3b TTL 短档 T 子块，2026-11-13，20 种子静态 160 命，同产物；开轮前核验空闲）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，开轮前必核）",
))

# 5. next_chain prepend grid status
EDITS.append((
    "next_chain: **Stage3b 独立带复现失败（docs/1064/1065，判 `replication_failed`）",
    "next_chain: **Stage3b TTL 短档穷举（docs/1068/1069，判 `device_fidelity_suspect`）：short6 全档{3,5,10,15,25} 0 违例（hyb_ref 88→0 机制有效、主张保留 1.03、静界 0 误作废、T 主张保留 1.0），但 sparse_8 本带 hyb_ref 自身 0 违例无判别力（种子运气）⇒ G-fidelity 门拦下伪确立，不确立任何档。读数：short6 健全三带一致、即时作废 K=1 是关键、ttl25 已够；sparse_8 最佳 TTL 档位待有判别力带确定。下一步最高价值=① 换 sparse_8 hyb_ref 仍违例的带（如 2200600 已证 hyb_ref 27 违例，或新带先跑 hyb_ref 探针筛有判别力种子块）重测 TTL 短档对 sparse_8 边际，找两族 0 违例且主张保留≥50% 档；② 健全性确立后再接 ChainLearner 闭环（Stage3 四件）；③ 动 src/ 须 owner 指定单一 owner（blocking⑭）。**前情：**Stage3b 独立带复现失败（docs/1064/1065，判 `replication_failed`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")