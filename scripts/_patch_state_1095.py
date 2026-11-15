"""One-shot bounded state patch for docs/1095 round (auto-state-agi.md).

Replaces unique anchor substrings only; refuses if any anchor is not unique.
Zero new band (offline diagnosis), band_chain NOT touched.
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
    "running: docs/1094 Stage7 漂移因果链过拟合根因离线诊断（chain，零新带，2026-11-13 18:1x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续15（chain，docs/1092–1093：Stage6b 相位局部化独立带复现，fit/val 带 2204900–2204999 fit60+val40 漂移 3 相位×100 步两臂 200 命，判 `stage6b_replication_failed`",
    "last_run: 2026-11-13 下午班续16（chain，docs/1094–1095：Stage7 漂移因果链过拟合根因离线诊断，零新带读 Stage6 global 日志重建链+错误归因，判 `overfit_forage_dominated`——forage 占 errors98.2%（forage 错误率 64.3%、move1.5%/rest0.16% 几乎全对），重建复现 errors2203≈2200；真根因=forage 增益由资源剩余决定但链高错误 claim（C05 油不低于80 E[14.5,17] val 错 99.4%、C109 错 98.7%，贡献 89%errors）用油箱/危险条件没区分资源剩余⇒链没学到真因果；非相位切换主导（post-switch57.6%）非区间宽度问题；改进方向 A 细化粮余词汇/B forage 增益建模/C 接受不可精确预测（只建议诊断后新预注册）；产物 results/stage7_overfit_diag_20261113.json、脚本 stage7_overfit_diag.py；src/ 一字未改；本机时钟 18:1x–18:2x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1092–1093：Stage6b 相位局部化独立带复现，fit/val 带 2204900–2204999 fit60+val40 漂移 3 相位×100 步两臂 200 命，判 `stage6b_replication_failed`",
))

EDITS.append((
    "docs_cursor: 1093（**1092+1093 = chain Stage6b 相位局部化独立带复现（scripts 层两臂，fit/val 带 2204900–2204999 fit60+val40 漂移 3 相位×100 步 200 命，与首带 2204700 独立）判 `stage6b_replication_failed`",
    "docs_cursor: 1095（**1094+1095 = chain Stage7 漂移因果链过拟合根因离线诊断（零新带，读 Stage6 global 日志 transitions_from_log 重建链+错误归因）判 `overfit_forage_dominated`：forage 占 errors98.2%（forage errors2164/3364 错误率 64.3%，move33/2200=1.5%、rest6/3834=0.16% 几乎全对），重建复现 errors2203≈Stage6 2200；按相位 post-switch57.6% 非相位切换主导。**真根因（可读因果诊断）：forage 增益=min(资源剩余,25,油箱余量) 关键变量是资源剩余，但链高错误 claim C05（油不低于80 E[14.5,17] val 错 1119/1126=99.4%）/C109（无险可见+油不低于80 E[9.5,12] 错 844/855=98.7%）贡献 89%errors，用油箱/危险条件没区分资源剩余⇒链没学到「资源剩余决定 forage 增益」真因果；非区间宽度问题（C05 width2.5 已最宽）。改进方向（只建议诊断后新预注册）：A 细化粮余 bin 词汇（scripts 自定义或 src owner）/B forage 增益建模为资源剩余函数/C 接受 forage 不可精确预测改判「增益>0」。因果框架优势：错误可归因到具体 claim 具体条件缺失（读懂过程），与神经黑箱过拟合无法定位特征根本区别。下一步：方向 A/B/C 择一新预注册 scripts 层跨带验证；replay 漂移支持（src owner）；论文素材（方向 b 三带确立+过拟合可读诊断）。主线仍待 owner 采纳意向**）。**前班摘要保留如下**：1092+1093 = chain Stage6b 相位局部化独立带复现（scripts 层两臂，fit/val 带 2204900–2204999 fit60+val40 漂移 3 相位×100 步 200 命，与首带 2204700 独立）判 `stage6b_replication_failed`",
))

EDITS.append((
    "next_chain: **Stage6b 相位局部化复现失败（docs/1092/1093，判 `stage6b_replication_failed`）",
    "next_chain: **Stage7 过拟合根因诊断清楚（docs/1094/1095，判 `overfit_forage_dominated`）：forage 占 errors98.2%，真根因=链没学到「资源剩余决定 forage 增益」（高错误 claim 用油箱条件没区分资源剩余），可读因果诊断。下一步最高价值=① 改进方向择一新预注册 scripts 层跨带验证：A 细化粮余 bin 词汇（让链区分资源剩余）/B forage 增益建模为资源剩余函数/C 接受 forage 不可精确预测改判「增益>0」；② replay 漂移支持（src/replay.py，owner blocking⑭）写建议文档；③ 论文素材（方向 b 三带确立 1089 是核心稳健贡献 + 过拟合可读因果诊断是方法论贡献，架构为主论文顺带）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage6b 相位局部化复现失败（docs/1092/1093，判 `stage6b_replication_failed`）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 4 anchors replaced (running / last_run / docs_cursor / next_chain); band_chain untouched (zero new band)")