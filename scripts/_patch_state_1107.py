"""One-shot bounded state patch for docs/1107 round (auto-state-agi.md).

Suggestion-doc round: zero new band -> band_chain NOT touched.  Updates
last_run / docs_cursor / next_chain (3 anchors).  Refuses if any anchor is not
unique.  Internal _-prefix script.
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
    "last_run: 2026-11-13 下午班续22（chain，docs/1106：论文素材整理",
    "last_run: 2026-11-13 下午班续23（chain，docs/1107：replay 漂移世界支持建议文档——诊断 replay.py 静态世界假设缺口（单一 world_seed 重建+逐步 env.step 无换世界机制，源码 :26–170 逐行核实），漂移装置 switch_phase 用新 phase_seed 重建 config+remaining（:163–186）⇒Stage4 C1 红根因（1081）；辨析两种可重放语义（链 rejudge C3/C6 已确立 vs 世界 re-simulation 漂移缺口）；三设计选项（A 日志 phase_switch 事件+digest 校验推荐/B reset 多相位 seed 列表/C 世界快照不推荐违背重建哲学）+契约测试建议（静态 400/400 逐位不变/漂移重放通过/防篡改/零漂移/向后兼容）；只写建议不执行 src 改动留 owner blocking⑭；纯文档不跑实验不占新带不动 src。本机时钟 19:4x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1106：论文素材整理",
))

EDITS.append((
    "docs_cursor: 1106（**1106 = chain 论文素材整理（纯文档交付不跑实验不占新带不动 src）",
    "docs_cursor: 1107（**1107 = chain replay 漂移世界支持建议文档（只写建议不执行 src 改动留 owner blocking⑭，纯文档不跑实验不占新带不动 src）：诊断 replay.py 静态世界假设缺口（reset payload 单一 world_seed 重建 make_world/perturb 或 family_json+generate_world，逐步 env.step 重模拟无换世界机制，源码 :26–170 逐行核实）；漂移装置 switch_phase（multitrig1039_device.py:163）在 step100/200 用新 phase_seed 重建 config+remaining⇒replay 用相位 0 静态世界重放到换世界步 observation differs⇒Stage4 C1 红根因（1081 hash_chain_anchor_broken，哈希链可验但重模拟失败）。辨析两种可重放：链 rejudge（C3/C6 when 纯 obs 离线=在线，方向 b 已跨带确立）≠世界 re-simulation（replay.py 漂移缺口），互补不混淆。三设计选项：A 日志 append phase_switch 事件（family/phase_seed/step/world_digest）+replay 识别重建+digest 防篡改（推荐，契合重建哲学）；B reset payload 多相位 seed 列表按步切换（隐式不如显式可审计）；C 世界快照入日志（违背重建哲学不推荐）。契约测试建议：静态 400/400 逐位不变（硬规则1）/漂移重放 replayed=True/篡改 phase_seed 拒绝/零漂移/向后兼容。下一步：①存活端点测量（须新预注册+有空间前置）；②符号判据正式集成草案（src 须 owner）；③replay 漂移实施（owner 拍板选项后指定单一 owner）；④论文撰写（owner 取用 1106 素材）。主线仍待 owner 采纳意向（K_B=1/v0.15）**）。**前班摘要保留如下**：1106 = chain 论文素材整理（纯文档交付不跑实验不占新带不动 src）",
))

EDITS.append((
    "next_chain: **论文素材已整理（docs/1106）",
    "next_chain: **replay 漂移支持建议已写（docs/1107，只建议不执行 src 留 owner blocking⑭）：诊断 replay.py 静态世界假设缺口（Stage4 C1 红根因），三设计选项（A phase_switch 事件推荐/B 多相位 seed/C 快照不推荐）+契约测试建议；辨析链 rejudge（已确立）vs 世界 re-simulation（漂移缺口）。论文素材已整理（docs/1106）。架构核心机制全部跨带确立，研究收口。下一步最高价值=① 存活端点测量（整合架构是否转化为存活收益，须新预注册+硬规则10 有空间前置 oracle−dflt≥5pp CI 下界>0，scripts 层可做）；② 符号判据正式集成草案（Effect 符号主张类型，src/ 须 owner，只写草案）；③ replay 漂移实施（owner 拍板选项后指定单一 owner，blocking⑭）；④ 论文撰写（owner 取用 docs/1106 素材）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**论文素材已整理（docs/1106）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); running already 无; band_chain untouched (zero new band)")