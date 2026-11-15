"""One-shot bounded state patch for docs/1073 round (auto-state-agi.md).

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

EDITS.append((
    "running: docs/1072 Stage3b ttl25_eid 健全性独立带复现（chain，band_chain 2201600，2026-11-13 14:5x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续4（chain，docs/1070–1071：Stage3b sparse_8 判别力探针+TTL 短档，探针带 2201100–2201399 hyb_ref n=300 筛出 6 判别力种子 D=[8,88,187,194,271,277] 基线 35 违例 + short6 对照带 2201400–2201499 n=100 + T 子块 2201500–2201519，判 `sound_ttl_discriminative_found`",
    "last_run: 2026-11-13 下午班续5（chain，docs/1072–1073：Stage3b ttl25_eid 健全性独立带复现，探针带 2201600–2201899 hyb_ref n=300 筛出 1 判别力种子 D=[193] 基线 15 违例 + short6 对照带 2201900–2201999 n=100 + T 子块 2202100–2202119，判 `replication_failed`——sparse_8 ttl25 15→0 修复成功，但 short6 ttl25_eid 残余 2 违例（种子 58 步 209/211，换世界 200 后 9/11 步 TTL25 窗内锚点未超龄）、hyb_ref 79→2；ttl3_eid short6 清零（0 违例）；修正 1071「ttl25 已够」为种子依赖、确认 1065「TTL25 漏早期违例」是真实机制盲区；C0 逐位、G-retain/G-quiet 过、零漂移 1/1；产物 results/stage3b_replicate2_2201600_20261113.json、脚本 stage3b_replicate2_run.py（cert_ttl_agent 未改）；src/ 一字未改；本机时钟 14:5x–15:0x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1070–1071：Stage3b sparse_8 判别力探针+TTL 短档，探针带 2201100–2201399 hyb_ref n=300 筛出 6 判别力种子 D=[8,88,187,194,271,277] 基线 35 违例 + short6 对照带 2201400–2201499 n=100 + T 子块 2201500–2201519，判 `sound_ttl_discriminative_found`",
))

EDITS.append((
    "docs_cursor: 1071（**1070+1071 = chain Stage3b sparse_8 判别力探针+TTL 短档（复用 CertTTLAgent 机制冻结，探针带 2201100–2201399 hyb_ref n=300 + short6 对照带 2201400–2201499 n=100 + T 子块 2201500–2201519）判 `sound_ttl_discriminative_found`",
    "docs_cursor: 1073（**1072+1073 = chain Stage3b ttl25_eid 健全性独立带复现（复用 CertTTLAgent 机制冻结，探针带 2201600–2201899 hyb_ref n=300 + short6 对照带 2201900–2201999 n=100 + T 子块 2202100–2202119）判 `replication_failed`：sparse_8 判别力种子 193（hyb_ref 15 违例）ttl25 15→0 修复成功，但 short6 ttl25_eid 残余 2 违例（种子 58 步 209/211，换世界 200 后 9/11 步，TTL25 窗内锚点未超龄、即时作废未清到）、hyb_ref 79→2；ttl3_eid short6 清零 0 违例（两族全 0）；主张保留 1.04/1.026、静界 instant/dual 全 0、T 主张保留 1.0、C0 逐位、零漂移 1/1。**机制修正（不改 1065/1071 原文）：1071「ttl25 已够」被否证为种子依赖——ttl25 多数种子健全但少数种子换世界后 9–11 步早期违例落在 TTL25 窗内需 ttl3 才清；1065「TTL25 漏早期违例」是真实机制盲区非纯种子运气（1071 修正只对一半）。正确图景：即时作废清重观测大位移+TTL 清未重观测/小位移，TTL 须短（≤3–5）覆盖换世界早期窗。下一步：以 ttl3_eid/ttl5_eid 为主候选预注册独立带复现（本轮 ttl3 两族 0 是正信号但只对照未正式判）；健全性确立前不接 ChainLearner 闭环；动 src/ 须 owner 指定单一 owner**）。**前班摘要保留如下**：1070+1071 = chain Stage3b sparse_8 判别力探针+TTL 短档（复用 CertTTLAgent 机制冻结，探针带 2201100–2201399 hyb_ref n=300 + short6 对照带 2201400–2201499 n=100 + T 子块 2201500–2201519）判 `sound_ttl_discriminative_found`",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2201600–2201899（docs/1072/1073 Stage3b ttl25 复现探针带，2026-11-13，hyb_ref sparse_8 n=300 + 3 臂×1 判别力种子，results/stage3b_replicate2_2201600_20261113.json；开轮前 Python 精确核验空闲 non-hash=0）**；**2201900–2201999（docs/1072/1073 short6 对照带，2026-11-13，4 臂×100，同产物）**；**2202100–2202119（docs/1072/1073 T 子块，2026-11-13，2 臂×2 族×20，同产物；避开 2202000 段 l1_phase_*）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage3b 判别力正结果（docs/1070/1071，判 `sound_ttl_discriminative_found`，单带）",
    "next_chain: **Stage3b ttl25 独立带复现失败（docs/1072/1073，判 `replication_failed`）：short6 ttl25_eid 残余 2 违例（种子 58 步 209/211，TTL25 窗内锚点未超龄），ttl3_eid 清零（两族 0）；修正 1071「ttl25 已够」为种子依赖、确认 1065 TTL25 早期盲区真实。下一步最高价值=① 以 ttl3_eid/ttl5_eid 为主候选预注册独立带复现（判别力探针筛 D + 跨带确立，TTL 短档覆盖换世界早期窗）；② 健全性确立后接 ChainLearner 候选→独立验证→回滚闭环（Stage3 四件：哈希链锚点/空间谓词/fit-validation 切分/序列化）；③ 动 src/ 须 owner 指定单一 owner（blocking⑭）。**前情：**Stage3b 判别力正结果（docs/1070/1071，判 `sound_ttl_discriminative_found`，单带）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")