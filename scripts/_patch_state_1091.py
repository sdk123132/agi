"""One-shot bounded state patch for docs/1091 round (auto-state-agi.md).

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
    "running: docs/1090 Stage6 漂移因果链过拟合诊断加相位局部化（chain，band_chain 2204700，2026-11-13 17:3x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续13（chain，docs/1088–1089：Stage5c C1 历史锚点验证加强+第三带复现，fit/val 带 2204500–2204599 fit60+val40 漂移 3 相位×100 步，判 `stage5c_direction_b_three_bands` 全门过",
    "last_run: 2026-11-13 下午班续14（chain，docs/1090–1091：Stage6 漂移因果链过拟合诊断+相位局部化改进，fit/val 带 2204700–2204799 fit60+val40 漂移 3 相位×100 步两臂对照 200 命，判 `stage6_phase_local_reduces_overfit` 全门过——过拟合根因证实=链跨相位累积主张，相位局部化（换世界重置链）几乎消除过拟合：全局链 errors2200/coverage9399 错误率 23.4%/width8803.5/20claim → 相位局部链 errors43/coverage6034 错误率 0.7%/width1917/2claim，errors 降 98%、覆盖不塌（correct5991≥7199×0.8）；C0/C1 两臂可重放/零漂移过；产物 results/stage6_phase_local_2204700_20261113.json + logs/stage6_2204700/、脚本 stage6_phase_local_chain.py（stage5c 不改）；src/ 一字未改；本机时钟 17:3x–17:4x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1088–1089：Stage5c C1 历史锚点验证加强+第三带复现，fit/val 带 2204500–2204599 fit60+val40 漂移 3 相位×100 步，判 `stage5c_direction_b_three_bands` 全门过",
))

EDITS.append((
    "docs_cursor: 1089（**1088+1089 = chain Stage5c C1 历史锚点验证加强+第三带复现（scripts 层，fit/val 带 2204500–2204599 fit60+val40 漂移 3 相位×100 步，与首带 2203900、二带 2204300 独立）判 `stage5c_direction_b_three_bands` 全门过",
    "docs_cursor: 1091（**1090+1091 = chain Stage6 漂移因果链过拟合诊断+相位局部化改进（scripts 层两臂对照，fit/val 带 2204700–2204799 fit60+val40 漂移 3 相位×100 步 200 命）判 `stage6_phase_local_reduces_overfit` 全门过：过拟合根因证实=链跨相位累积主张（旧相位失效主张污染新相位预测，解释 1081/1087/1089 反复高 errors）；相位局部化（换世界步 100/200 重置链，每相位独立归纳）几乎消除过拟合——全局链 errors2200/coverage9399 错误率 23.4%/width8803.5/20claim → 相位局部链 errors43/coverage6034 错误率 0.7%/width1917/2claim，errors 降 98%、覆盖不塌（correct5991≥7199×0.8=5759，C3 过）；C0/C1 两臂 when 纯 obs 可重放/零漂移过。**架构「能用」关键改进：漂移因果链通过相位局部化实现低错误率泛化（0.7%）；与认证锚点 TTL（Stage3b）合流=信念有效期管理完整方案（认证锚点过期→support 失效 + 链主张换世界重置），处理非平稳世界核心机制，与神经黑箱 AGI 根本区别。单带须独立带复现（硬规则3）；覆盖降 36% 权衡如实记；正式集成（ChainLearner 相位重置 flag）须 owner src/ 边界。论文素材更扎实（方向 b+张力化解+三带复现+过拟合根因+相位局部化改进完整链条）。下一步：①相位局部化独立带复现；②replay 漂移支持（src/ owner）；③论文素材整理。主线仍待 owner 采纳意向**）。**前班摘要保留如下**：1088+1089 = chain Stage5c C1 历史锚点验证加强+第三带复现（scripts 层，fit/val 带 2204500–2204599 fit60+val40 漂移 3 相位×100 步，与首带 2203900、二带 2204300 独立）判 `stage5c_direction_b_three_bands` 全门过",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
    "；**2204700–2204799（docs/1090/1091 Stage6 过拟合诊断+相位局部化 fit/val 带，2026-11-13，两臂×100 漂移 3 相位 200 命，results/stage6_phase_local_2204700_20261113.json + logs/stage6_2204700/{global,phase_local}/；开轮前 Python 精确核验空闲 non-hash=0；零漂移临时目录 logs/stage6_2204700_zerodrift/）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用，2202000 段被 l1_phase_* 占用，2200300–2200419 已被 1062/1063 占用，2200600–2200719 已被 1064/1065 占用，2200800–2200919 已被 1068/1069 占用，2201100–2201519 已被 1070/1071 占用，2201600–2201999+2202100–2202119 已被 1072/1073 占用，2202600–2203019 已被 1074/1075 占用，2203100–2203199 已被 1078/1079 占用，2203500–2203699 已被 1080/1081 占用，2203900–2203999 已被 1084/1085 占用，2204300–2204399 已被 1086/1087 占用，2204500–2204599 已被 1088/1089 占用，2204700–2204799 已被 1090/1091 占用，2204000–2204099 被 l1_phase_b 占用，2201000–2201099 已被 1010 占用，开轮前必核）",
))

EDITS.append((
    "next_chain: **Stage5c 方向 (b) 三带加固 + C1 历史锚点验证实证（docs/1088/1089，判 `stage5c_direction_b_three_bands` 全门过）",
    "next_chain: **Stage6 相位局部化几乎消除过拟合（docs/1090/1091，判 `stage6_phase_local_reduces_overfit` 全门过）：过拟合根因=链跨相位累积主张，相位局部化（换世界重置链）errors2200→43 降 98%、错误率 23.4%→0.7%、覆盖不塌。架构「能用」关键改进，与认证 TTL 合流=信念有效期管理完整方案。下一步最高价值=① 相位局部化独立带复现（硬规则3 确立改进，新预注册新带）；② replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；③ 论文素材整理（方向 b+张力化解+三带复现+过拟合根因+相位局部化改进完整链条，架构为主论文顺带）；④ 相位局部化+方向 b 整合原型（认证锚点 TTL+链相位重置合流）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage5c 方向 (b) 三带加固 + C1 历史锚点验证实证（docs/1088/1089，判 `stage5c_direction_b_three_bands` 全门过）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")