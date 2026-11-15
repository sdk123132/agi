"""One-shot bounded state patch for docs/1081 round (auto-state-agi.md).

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
    "running: docs/1080 Stage4 漂移世界驱动认证空间谓词集成（chain，band_chain 2203500，2026-11-13 16:0x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续8（chain，docs/1078–1079：Stage3c 认证链接回 ChainLearner 闭环最小原型，fit/val 带 2203100–2203199 fit60+val40 静态 horizon100，判 `spatial_predicate_not_integrated`",
    "last_run: 2026-11-13 下午班续9（chain，docs/1080–1081：Stage4 漂移世界驱动认证空间谓词集成，fit/val 带 2203500–2203699 fit60+val40 漂移 3 相位×100 步，判 `hash_chain_anchor_broken`——C1 红根因是 replay.py 对漂移世界限制（从单一 world_seed 重建静态世界换世界步对不上），哈希链锚点本身健全（anchor_bad=[]/verify_bad=[]/12734 锚点全解析）；C4 闭环被大量反例驱动 22accept+335rollback 链 13claim journal357；但 C2 认证谓词仍未集成（cert_claims=[]，widen 优先吸收反例 width7115）、C5 异常真链 errors1537>控制 173 真链过拟合、C7 无跨相位 span；C0/C3/C6/零漂移过；产物 results/stage4_drift_2203500_20261113.json + logs/stage4_2203500/、脚本 stage4_drift_loop.py；src/ 一字未改；本机时钟 16:0x–16:1x，workers=6，AC922 未调用，未装依赖；owner 北极星目标已记记忆（架构能用+没人做过优先论文顺带））。**前班摘要保留如下**：docs/1078–1079：Stage3c 认证链接回 ChainLearner 闭环最小原型，fit/val 带 2203100–2203199 fit60+val40 静态 horizon100，判 `spatial_predicate_not_integrated`",
))

EDITS.append((
    "docs_cursor: 1079（**1078+1079 = chain Stage3c 认证链接回 ChainLearner 闭环最小原型（scripts 层，fit/val 带 2203100–2203199 fit60+val40 静态 horizon100）判 `spatial_predicate_not_integrated`",
    "docs_cursor: 1081（**1080+1081 = chain Stage4 漂移世界驱动认证空间谓词集成（scripts 层，fit/val 带 2203500–2203699 fit60+val40 漂移 3 相位×100 步）判 `hash_chain_anchor_broken`：C1 红根因=replay.py 对漂移世界限制（单一 world_seed 重建静态世界，换世界步观测对不上），哈希链锚点本身健全（anchor_bad=[]、verify_bad=[]、12734 锚点全解析）；C4 闭环被大量反例驱动（22accept+335rollback、链 13claim、journal357）证明漂移产生反例、自迭代机制工作；但 C2 认证谓词仍未集成（cert_claims=[]，widen 候选优先吸收反例 width7115.5 淹没认证区分力）、C5 异常（真链 errors1537>控制 173，真链过拟合 fit 世界跨种子不稳）、C7 无跨相位 span；C0/C3/C6/零漂移过。**两个真问题：①replay 不支持漂移世界（哈希链可审计性漂移下断裂，修 src/replay.py 须 owner blocking⑭）②widen 优先吸收反例致空间谓词无法集成（须收紧 max_width 或 split 优先，新预注册 scripts 层可试）。架构新颖性方向正确（可作废认证因果链+非平稳自迭代合流），但 widen/split 与认证谓词集成有张力是必须解决的真问题。下一步：scripts 层试 max_width 收紧迫使 split 看认证谓词集成（新预注册）；replay 漂移支持建议写文档供 owner**）。**前班摘要保留如下**：1078+1079 = chain Stage3c 认证链接回 ChainLearner 闭环最小原型（scripts 层，fit/val 带 2203100–2203199 fit60+val40 静态 horizon100）判 `spatial_predicate_not_integrated`",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2203500–2203699（docs/1080/1081 Stage4 漂移闭环 fit/val 带，2026-11-13，fit60+val40 漂移 3 相位 100 命，results/stage4_drift_2203500_20261113.json + logs/stage4_2203500/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage4_2203500_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage3c 闭环原型就绪（docs/1078/1079，判 `spatial_predicate_not_integrated`）",
    "next_chain: **Stage4 漂移闭环暴露两真问题（docs/1080/1081，判 `hash_chain_anchor_broken`）：C1 红根因=replay 不支持漂移世界（哈希链锚点本身健全 anchor+verify 全过），C4 闭环被反例驱动（22accept+335rollback）但 C2 认证谓词被 widen 吸收未集成、C5 真链过拟合。下一步最高价值=① scripts 层试 max_width 收紧（迫使 split 而非 widen）看认证谓词能否集成（新预注册，不改 src）；② replay 漂移支持（记录每相位 world_seed+分段重放）属 src/ 须 owner blocking⑭，先写建议文档；③ 漂移因果链过拟合（C5 真链>控制 errors）是学习机制真问题须新预注册。架构方向正确（可作废认证因果链+非平稳自迭代合流，没人做过），widen/split 与认证谓词集成张力是必须解决的核心问题。**前情：**Stage3c 闭环原型就绪（docs/1078/1079，判 `spatial_predicate_not_integrated`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")