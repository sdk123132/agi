"""One-shot bounded state patch for docs/1106 round (auto-state-agi.md).

Paper-material round: zero new band -> band_chain NOT touched.  Updates
running / last_run / docs_cursor / next_chain (4 anchors).  Refuses if any
anchor is not unique.  Internal _-prefix script.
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
    "last_run: 2026-11-13 下午班续21（chain，docs/1104–1105：Stage10b 方向 C+方向 b 整合独立带复现，fit/val 带 2205900–2205999 fit60+val40 漂移 3 相位×100 步 100 命，判 `stage10b_integration_replicated` 全门过 C0–C8+零漂移",
    "last_run: 2026-11-13 下午班续22（chain，docs/1106：论文素材整理——把已跨带确立的完整贡献链条组织成可发表框架（架构为主论文顺带）。纯文档交付不跑实验不占新带不动 src；四机制合流（可作废认证/可重放链/自迭代/符号判据）+张力化解（认证作 support 而非 when，1083/1089）+过拟合可读根因诊断（1095）+方向 C 符号判据两带确立（1099/1101）+整合收口两带确立（1103/1105）；与黑箱区别表+证据索引（产物路径+文档编号）+边界（存活未测/src 集成待 owner/replay 漂移缺口/单装置）+论文结构建议；不利结果（方向 A 无效 1097/相位局部化失败 1093）如实记；所有数字引自跨带确立产物。本机时钟 19:3x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1104–1105：Stage10b 方向 C+方向 b 整合独立带复现，fit/val 带 2205900–2205999 fit60+val40 漂移 3 相位×100 步 100 命，判 `stage10b_integration_replicated` 全门过 C0–C8+零漂移",
))

EDITS.append((
    "docs_cursor: 1105（**1104+1105 = chain Stage10b 方向 C+方向 b 整合独立带复现（scripts 层 src 字节不动，机制冻结复制 stage10，fit/val 带 2205900–2205999 fit60+val40 漂移 3 相位×100 步 100 命）判 `stage10b_integration_replicated` 全门过 C0–C8+零漂移",
    "docs_cursor: 1106（**1106 = chain 论文素材整理（纯文档交付不跑实验不占新带不动 src）：把已跨带确立的完整贡献链条组织成可发表框架（架构为主论文顺带）。四机制合流（可作废认证 TTL+即时作废 / 可重放因果链 when 纯 obs+序列化 / 自迭代 revocation→revise→accept/rollback / 符号判据 forage 预测可知因果结果）+张力化解（认证作 support 而非 when，1083/1089 三带）+过拟合可读根因诊断（1095 forage 占 98.2% 链没抓资源剩余）+方向 C 符号判据两带确立（1099/1101 降 99.3%/97.0%）+整合收口两带确立（1103/1105 降 99.0%/99.1%）；与神经黑箱区别表（因果表示/错误归因/可重放/认证作废/预测目标选择/自迭代对象）+证据索引（产物路径+文档编号引用纪律）+边界（存活收益未测须有空间前置/src 符号主张集成待 owner blocking⑭/replay 漂移缺口/单装置 multitrig1039）+论文结构建议 7 节；不利结果（方向 A 无效 1097/相位局部化失败 1093）如实记。所有数字引自跨带确立产物。下一步：①replay 漂移支持建议文档（src owner）；②存活端点测量（须新预注册+有空间前置）；③符号判据正式集成草案（src 须 owner）；④论文撰写（owner 取用素材）。主线仍待 owner 采纳意向（K_B=1/v0.15）**）。**前班摘要保留如下**：1104+1105 = chain Stage10b 方向 C+方向 b 整合独立带复现（scripts 层 src 字节不动，机制冻结复制 stage10，fit/val 带 2205900–2205999 fit60+val40 漂移 3 相位×100 步 100 命）判 `stage10b_integration_replicated` 全门过 C0–C8+零漂移",
))

EDITS.append((
    "next_chain: **Stage10b 整合架构收口两带确立（docs/1104/1105，判 `stage10b_integration_replicated` 全门过 C0–C8+零漂移）",
    "next_chain: **论文素材已整理（docs/1106）：完整贡献链条组织成可发表框架（四机制合流+张力化解+过拟合可读诊断+符号判据两带+整合收口两带+与黑箱区别表+证据索引+边界+论文结构建议），架构为主论文顺带。架构核心机制全部跨带确立，研究收口。下一步最高价值=① replay 漂移支持建议文档（src/replay.py 假设静态世界不支持漂移，owner blocking⑭，只写建议不执行）；② 存活端点测量（整合架构是否转化为存活收益，须新预注册+硬规则10 有空间前置 oracle−dflt≥5pp CI 下界>0）；③ 符号判据正式集成草案（Effect 符号主张类型，src/ 须 owner）；④ 论文撰写（owner 取用 docs/1106 素材）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**Stage10b 整合架构收口两带确立（docs/1104/1105，判 `stage10b_integration_replicated` 全门过 C0–C8+零漂移）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); running already 无; band_chain untouched (zero new band)")