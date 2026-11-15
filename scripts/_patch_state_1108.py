"""One-shot bounded state patch for docs/1108 round (auto-state-agi.md).

Architecture-diagnosis round: zero new band -> band_chain NOT touched.  Updates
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
    "last_run: 2026-11-13 下午班续23（chain，docs/1107：replay 漂移世界支持建议文档",
    "last_run: 2026-11-13 下午班续24（chain，docs/1108：链-动作解耦架构诊断——源码逐行核实因果链是旁路观察器不参与动作选择（certified_curiosity_agent.py:148–179 act=CuriosityAgent 规划+认证区域几何否决，无 chain.predict；cert_ttl_agent.py:37–187 认证用几何凸区域非符号链；stage10 run_world 链 observe_fit/validation 旁路学习不反馈 act；eval_forage 符号判据只改离线评估不改行为）⇒纠正 next_chain①「存活端点测量」前提不成立（符号判据/链改进不在动作决策路径上⇒不可能转化存活收益，盲跑会得零差异）；精确界定已确立贡献作用层（推断层 vs 决策层，不否定）；真正靶点=链→动作反馈闭环（选项 A 链预测否决 forage 最小闭环 scripts 层默认关闭 flag，须新预注册+有空间前置；src 须 owner）；论文素材 1106 §7.1 修正建议（不改原文硬规则4）；纯离线零新带不跑实验不动 src。本机时钟 19:5x，workers=6，AC922 未调用，未装依赖）。**前班摘要保留如下**：docs/1107：replay 漂移世界支持建议文档",
))

EDITS.append((
    "docs_cursor: 1107（**1107 = chain replay 漂移世界支持建议文档（只写建议不执行 src 改动留 owner blocking⑭，纯文档不跑实验不占新带不动 src）",
    "docs_cursor: 1108（**1108 = chain 链-动作解耦架构诊断（纯离线源码逐行核实零新带不跑实验不动 src）：关键架构事实——因果链（CausalChain/ChainLearner）是旁路观察器不参与动作选择。动作由 CuriosityAgent 规划（super().act）+认证区域几何否决（c_regions 凸区域，c==out 移向区域或 rest）决定（certified_curiosity_agent.py:148–179，无 chain.predict）；CertTTLAgent 认证用几何凸区域非符号链（cert_ttl_agent.py:37–187）；run_world 链 observe_fit/validation 旁路学习，chain.predict 仅用于附认证锚点（C1）不反馈 act；eval_forage 符号判据只改链离线评估不改代理行为。**纠正 next_chain①「存活端点测量」前提不成立**：符号判据/链学习改进不在动作决策路径上⇒不可能转化存活收益，盲跑存活对照会得零差异（动作序列逐位相同）——「全零警觉」预防，先诊断避免铺量。精确界定已确立贡献作用层（方向 b/过拟合诊断/符号判据/整合=推断层，不影响动作；认证区域几何否决=决策层但非因果链贡献），不否定已跨带确立机制贡献。真正靶点=链→动作反馈闭环（选项 A 链预测否决 forage 最小闭环 scripts 层默认关闭 flag，符号判据 forage 精度 99.7% 已高；选项 B 链规划/C 链指导探索；须新预注册+硬规则10 有空间前置 oracle−dflt≥5pp CI 下界>0；src 须 owner blocking⑭）。论文素材 1106 §7.1 修正建议（链旁路不反馈动作，存活须先实现闭环；不改 1106 原文硬规则4）。下一步：①链→动作反馈闭环（选项 A 最小闭环新预注册+有空间前置，scripts 层）；②符号判据正式集成草案（src 须 owner）；③replay 漂移实施（owner 拍板）；④论文撰写（owner 取用 1106 素材按 1108 修正）。主线仍待 owner 采纳意向（K_B=1/v0.15）**）。**前班摘要保留如下**：1107 = chain replay 漂移世界支持建议文档（只写建议不执行 src 改动留 owner blocking⑭，纯文档不跑实验不占新带不动 src）",
))

EDITS.append((
    "next_chain: **replay 漂移支持建议已写（docs/1107，只建议不执行 src 留 owner blocking⑭）",
    "next_chain: **链-动作解耦架构诊断（docs/1108）：因果链是旁路观察器不反馈动作（源码核实），纠正「存活端点测量」前提不成立（符号判据/链改进不影响动作⇒不影响存活）。真正靶点=链→动作反馈闭环。下一步最高价值=① 链→动作反馈闭环（选项 A 最小闭环：代理 forage 前查链 predict，预测没吃到则否决改 move/rest，预测吃到则执行；scripts 层 CertTTLAgent.act 增链查询分支默认关闭 flag；符号判据 forage 精度 99.7% 已高；须新预注册+硬规则10 有空间前置 oracle−dflt≥5pp CI 下界>0+独立带复现；这是把已确立因果推断框架接入决策的关键一步，架构能用从推断层走向行动层）；② 符号判据正式集成草案（Effect 符号主张类型，src/ 须 owner，只写草案）；③ replay 漂移实施（owner 拍板选项后指定单一 owner，blocking⑭）；④ 论文撰写（owner 取用 docs/1106 素材，§7.1 按 docs/1108 修正：链旁路不反馈动作）。主线仍待 owner 采纳意向（K_B=1/v0.15）。**前情：**replay 漂移支持建议已写（docs/1107，只建议不执行 src 留 owner blocking⑭）",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 3 anchors replaced (last_run / docs_cursor / next_chain); running already 无; band_chain untouched (zero new band)")