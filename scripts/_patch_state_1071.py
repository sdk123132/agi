"""One-shot bounded state patch for docs/1071 round (auto-state-agi.md).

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
    "running: docs/1070 Stage3b sparse_8 判别力探针+TTL 短档（chain，band_chain 2201100，2026-11-13 14:3x 开跑，本循环唯一写入者）",
    "running: 无",
))

# 2. last_run
EDITS.append((
    "last_run: 2026-11-13 下午班续3（chain，docs/1068–1069：Stage3b TTL 短档穷举{3,5,10,15,25}+即时作废，band_chain 2200800–2200899 主带 n=100 + T 子块 2200900–2200919，1560 命，判 `device_fidelity_suspect`",
    "last_run: 2026-11-13 下午班续4（chain，docs/1070–1071：Stage3b sparse_8 判别力探针+TTL 短档，探针带 2201100–2201399 hyb_ref n=300 筛出 6 判别力种子 D=[8,88,187,194,271,277] 基线 35 违例 + short6 对照带 2201400–2201499 n=100 + T 子块 2201500–2201519，判 `sound_ttl_discriminative_found`——TTL 全档{3,5,10,15,25}+即时作废在有判别力种子上 sparse_8 35→0/short6 41→0、主张保留 0.9985/1.01、静界 0 误作废、T 主张保留 1.0、零漂移 5/5；ttl25_eid 已够不需更短 TTL（修正 1065「TTL25 漏早期违例」为种子差异）；chain 健全性首个有判别力正结果但单带不确立；产物 results/stage3b_discrim_2201100_20261113.json、脚本 stage3b_discrim_run.py（cert_ttl_agent 未改）；src/ 一字未改；本机时钟 14:3x–14:4x，workers=6，AC922 未调用，未装依赖；两线交替本轮 chain）。**前班摘要保留如下**：docs/1068–1069：Stage3b TTL 短档穷举{3,5,10,15,25}+即时作废，band_chain 2200800–2200899 主带 n=100 + T 子块 2200900–2200919，1560 命，判 `device_fidelity_suspect`",
))

# 3. docs_cursor bump + prepend summary
EDITS.append((
    "docs_cursor: 1069（**1068+1069 = chain Stage3b TTL 短档穷举{3,5,10,15,25}+即时作废（复用 CertTTLAgent 机制冻结，band_chain 2200800–2200899 主带 n=100 + T 子块 2200900–2200919，1560 命）判 `device_fidelity_suspect`",
    "docs_cursor: 1071（**1070+1071 = chain Stage3b sparse_8 判别力探针+TTL 短档（复用 CertTTLAgent 机制冻结，探针带 2201100–2201399 hyb_ref n=300 + short6 对照带 2201400–2201499 n=100 + T 子块 2201500–2201519）判 `sound_ttl_discriminative_found`：探针筛出 6 个 sparse_8 判别力种子 D=[8,88,187,194,271,277]（hyb_ref 基线 35 违例，逐种子[1,10,3,14,1,6]），TTL 全档{3,5,10,15,25}+即时作废在同带同种子上 sparse_8 35→0、short6 对照 41→0，主张保留 0.9985/1.01、静界 instant/dual 全 0、T 主张保留率全 1.0、零漂移 5/5、C0 逐位。**关键发现：ttl25_eid 已够健全（不需更短 TTL），全档主张量逐位同 683/9922、instant_eid 同 29/652，TTL 长短只改 ttl_expired 不改健全性；修正 1065「TTL25 漏早期违例」为那批种子差异。chain 健全性首个有判别力正结果（前四轮 1063 单带正/1065 复现失败/1069 无判别力），但单带不确立（硬规则3）。方法论：判别力探针先筛 hyb_ref 有违例种子再测修复，解决 sparse_8 违例稀疏（2%）导致的无判别力问题。下一步：独立带复现 ttl25_eid 健全性（新带探针筛 D）→ 接 ChainLearner 闭环（Stage3 四件）；动 src/ 须 owner 指定单一 owner**）。**前班摘要保留如下**：1068+1069 = chain Stage3b TTL 短档穷举{3,5,10,15,25}+即时作废（复用 CertTTLAgent 机制冻结，band_chain 2200800–2200899 主带 n=100 + T 子块 2200900–2200919，1560 命）判 `device_fidelity_suspect`",
))

# 4. band_chain register new bands
EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，开轮前必核）",
    "；**2201100–2201399（docs/1070/1071 Stage3b 判别力探针带，2026-11-13，hyb_ref sparse_8 n=300 + TTL 测量 6 臂×6 判别力种子，results/stage3b_discrim_2201100_20261113.json；开轮前 Python 精确核验空闲 non-hash=0）**；**2201400–2201499（docs/1070/1071 short6 对照带，2026-11-13，7 臂×100，同产物）**；**2201500–2201519（docs/1070/1071 T 子块，2026-11-13，4 臂×2 族×20，同产物）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

# 5. next_chain prepend discriminative status
EDITS.append((
    "next_chain: **Stage3b TTL 短档穷举（docs/1068/1069，判 `device_fidelity_suspect`）",
    "next_chain: **Stage3b 判别力正结果（docs/1070/1071，判 `sound_ttl_discriminative_found`，单带）：探针筛 sparse_8 判别力种子（hyb_ref 基线 35 违例），TTL 全档+即时作废 35→0、short6 41→0、主张保留≈100%、静界 0 误作废；ttl25_eid 已够不需更短 TTL。chain 健全性首个有判别力正结果。下一步最高价值=① 独立带复现 ttl25_eid 健全性（新带探针筛 D，硬规则3 确立）；② 健全性确立后接 ChainLearner 候选→独立验证→回滚闭环（Stage3 四件：哈希链锚点/空间谓词/fit-validation 切分/序列化）；③ 动 src/ 须 owner 指定单一 owner（blocking⑭）。**前情：**Stage3b TTL 短档穷举（docs/1068/1069，判 `device_fidelity_suspect`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")