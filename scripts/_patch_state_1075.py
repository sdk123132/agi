"""One-shot bounded state patch for docs/1075 round (auto-state-agi.md).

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
    "running: docs/1074 Stage3b ttl3_eid 健全性确立（chain，band_chain 2202600，2026-11-13 15:0x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续5（chain，docs/1072–1073：Stage3b ttl25_eid 健全性独立带复现，探针带 2201600–2201899 hyb_ref n=300 筛出 1 判别力种子 D=[193] 基线 15 违例 + short6 对照带 2201900–2201999 n=100 + T 子块 2202100–2202119，判 `replication_failed`",
    "last_run: 2026-11-13 下午班续6（chain，docs/1074–1075：Stage3b ttl3_eid 健全性确立，探针带 2202600–2202899 hyb_ref n=300 筛出 4 判别力种子 D=[202,264,274,278] 基线 26 违例 + short6 对照带 2202900–2202999 n=100 + T 子块 2203000–2203019，判 `ttl3_soundness_established_two_bands`——ttl3_eid 本带 sparse_8 26→0（逐种子[20,1,1,4]→0）/short6 46→0、主张保留 1.089/1.005、静界 0 误作废、T 主张保留 1.0、零漂移 4/4，与首带 1073 ttl3 两族 0 构成两带确立（硬规则3）；ttl5 对照也两族 0 验证短档≤5 稳健；chain 线首个跨带确立正结果；产物 results/stage3b_ttl3_2202600_20261113.json、脚本 stage3b_ttl3_run.py（cert_ttl_agent 未改）；src/ 一字未改；本机时钟 15:0x–15:1x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1072–1073：Stage3b ttl25_eid 健全性独立带复现，探针带 2201600–2201899 hyb_ref n=300 筛出 1 判别力种子 D=[193] 基线 15 违例 + short6 对照带 2201900–2201999 n=100 + T 子块 2202100–2202119，判 `replication_failed`",
))

EDITS.append((
    "docs_cursor: 1073（**1072+1073 = chain Stage3b ttl25_eid 健全性独立带复现（复用 CertTTLAgent 机制冻结，探针带 2201600–2201899 hyb_ref n=300 + short6 对照带 2201900–2201999 n=100 + T 子块 2202100–2202119）判 `replication_failed`",
    "docs_cursor: 1075（**1074+1075 = chain Stage3b ttl3_eid 健全性确立（复用 CertTTLAgent 机制冻结，探针带 2202600–2202899 hyb_ref n=300 + short6 对照带 2202900–2202999 n=100 + T 子块 2203000–2203019）判 `ttl3_soundness_established_two_bands`：探针筛 4 个 sparse_8 判别力种子 D=[202,264,274,278]（hyb_ref 26 违例），ttl3_eid 同带同种子 sparse_8 26→0（逐种子[20,1,1,4]→0）、short6 46→0，主张保留 1.089/1.005、静界 instant/dual 全 0、T 主张保留率全 1.0、零漂移 4/4、C0 逐位；与首带 1073（ttl3 两族 0）构成两带确立（硬规则3 满足）；ttl5_eid 对照也两族 0（主张量逐位同 477/9784）验证短档≤5 稳健。**chain 线首个跨带确立正结果（历经 1063 单带正→1065 复现失败→1069 无判别力→1071 单带正→1073 ttl25 失败/ttl3 清零→1075 ttl3 确立）。机制定论：即时作废 K=1 清重观测大位移 + TTL≤5 清未重观测/小位移覆盖换世界早期窗；ttl25 窗太长漏早期违例。健全配置=ttl3_eid/ttl5_eid（TTL3–5+即时作废 K=1，eid scope）。下一步 Stage3c：把已健全认证链接回 ChainLearner 候选→独立验证→回滚闭环，缺四件（哈希链锚点/空间谓词/fit-validation 切分/序列化），动 src/ 须 owner 指定单一 owner（blocking⑭）先在 scripts 层做；健全性确立≠采纳基线（采纳权 owner）**）。**前班摘要保留如下**：1072+1073 = chain Stage3b ttl25_eid 健全性独立带复现（复用 CertTTLAgent 机制冻结，探针带 2201600–2201899 hyb_ref n=300 + short6 对照带 2201900–2201999 n=100 + T 子块 2202100–2202119）判 `replication_failed`",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2202600–2202899（docs/1074/1075 Stage3b ttl3 确立探针带，2026-11-13，hyb_ref sparse_8 n=300 + 3 臂×4 判别力种子，results/stage3b_ttl3_2202600_20261113.json；开轮前 Python 精确核验空闲，2202437 命中系 res_positions_sha 哈希前缀误匹配已排除）**；**2202900–2202999（docs/1074/1075 short6 对照带，2026-11-13，4 臂×100，同产物）**；**2203000–2203019（docs/1074/1075 T 子块，2026-11-13，2 臂×2 族×20，同产物）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage3b ttl25 独立带复现失败（docs/1072/1073，判 `replication_failed`）",
    "next_chain: **Stage3b ttl3_eid 健全性两带确立（docs/1074/1075，判 `ttl3_soundness_established_two_bands`）：chain 线首个跨带确立正结果。健全配置=ttl3_eid/ttl5_eid（TTL3–5+即时作废 K=1，eid scope），两带两族 0 违例、主张保留≈100%、静界 0 误作废。下一步最高价值=Stage3c 把已健全认证链接回 ChainLearner 候选→独立验证→回滚闭环，缺四件：①哈希链锚点（认证 anchor 接 event_log 哈希链）②空间谓词（when-do-then 语义）③fit-validation 切分（候选生成与独立验证分离）④序列化（链可存储/重放）；动 src/ 须 owner 指定单一 owner（blocking⑭），先在 scripts 层做。健全性确立≠采纳基线（采纳权 owner）。**前情：**Stage3b ttl25 独立带复现失败（docs/1072/1073，判 `replication_failed`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")