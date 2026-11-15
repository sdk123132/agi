"""One-shot bounded state patch for docs/1123 round (auto-state-agi.md).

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
    "running: docs/1122 Stage13 选择偏差判决性检验 克隆环境离策觅食探针（chain，band_chain 2210100，2026-11-13 22:1x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续37（chain，docs/1121：**论文手稿 v2**",
    "last_run: 2026-11-13 下午班续38（chain，docs/1122–1123：**Stage13 选择偏差判决性检验**（回到机制研究，纠正 1116–1121 连续六轮论文偏移；owner 北极星架构能用优先），band 2210100 stride600 3 相位，两族各 40 种子×2 臂=160 命，判 `stage13_selection_bias_confirmed` 全门过——**C0 探针非侵入 80 对生命 (steps,alive) 逐位全等**（克隆 deepcopy(env) 内执行离策觅食，真实轨迹不受影响，差异只在链证据集）；**C1「没吃到」主张 observe 0 → probe 80**（两族各 40，每命恰 1 条）；C2 离策觅食 15909 次其中空点 4097（sparse_8 34.9%/short6 20.1%）；零漂移过。**1112 选择偏差诊断由观察升级为干预确证**：排除「归纳器无能」竞争解释（有反例即能归纳负主张），缺的是反例证据（既有策略隐式回避空点）。**诚实边界：克隆探测只在仿真中免费**，真实具身体无世界副本、试空点要真花能量⇒**确证病因非提供可行解药**，耦合死锁对真实智能体仍开放；仿真—真实落差本身是可写入论文的结构性观察。产物 results/stage13_selection_bias_2210100_20261113.json、脚本 stage13_selection_bias_probe.py（ProbeAgent 默认关闭 flag）；src/装置一字未改；本机时钟 22:1x–22:2x，workers=6，AC922 未调用，未装依赖，耗时 26.17s）。**前班摘要保留如下**：docs/1121：**论文手稿 v2**",
))

EDITS.append((
    "docs_cursor: 1121（**1121 = chain 论文手稿 v2 第二修订版",
    "docs_cursor: 1123（**1122+1123 = chain Stage13 选择偏差判决性检验（scripts 层 ProbeAgent 默认关闭 flag，克隆环境离策觅食探针，src 装置字节不动，band 2210100 stride600 3 相位，两族各 40 种子×2 臂 observe/probe=160 命）判 `stage13_selection_bias_confirmed` 全门过：**C0 非侵入性 80 对 (steps,alive) 逐位全等**（离策觅食执行在 deepcopy(env) 克隆中，真实环境仍按原策略行动⇒两臂身体轨迹完全相同，**唯一差异是链的训练证据**，故本轮是因果干预检验而非再观察）；**C1「没吃到」主张（energy_hi<=0）observe 合计 0 → probe 合计 80**（sparse_8 0→40、short6 0→40，每命恰 1 条负主张）；**C2 离策觅食 15909 次，空点（增益<=0）4097 次**（sparse_8 6073 中 2118=34.9%、short6 9836 中 1979=20.1%）；G 零漂移 5 命过。**机制定论**：1112 的选择偏差诊断**由观察性推断升级为干预确证**——①归纳器**有能力**产生负主张（排除「归纳器限制」竞争解释，判词4未命中）；②缺的是**反例证据**（既有策略隐式回避空点，链从未见过空点觅食）；③故选择偏差是 1112 闭环惰性的真实成因。**诚实边界（最重要）**：克隆探测**只在仿真中免费**，真实具身体没有世界副本、试空点须真花能量与时间⇒本轮**确证病因而非提供可行解药**；对真实智能体打破死锁仍需探索代价，其净收益未测；**仿真—真实落差**是可写入论文的结构性观察（可审计链在仿真中可廉价获反事实证据，该便利在真实具身消失）。不判存活（两臂轨迹按设计相同）；单带须独立带复现（硬规则3）；每命 1 条负主张形态未剖析可另做离线分析。对论文素材影响：1112 根因可补「干预确证（单带）」并同时写明仿真—真实落差，强化 C4 贡献严谨性（本轮不改手稿）。下一步：①Stage13b 独立带复现确证；②负主张形态离线剖析；③真实探索代价测量（须新预注册+重定义有空间前置）；④手稿补本轮结论。主线仍待 owner 采纳意向（K_B=1/v0.15）**）。**前班摘要保留如下**：1121 = chain 论文手稿 v2 第二修订版",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
    "；**2210100–2211899（docs/1122/1123 Stage13 选择偏差判决性检验 band 2210100 stride600 3 相位，2026-11-13，两族各 40 种子×observe/probe=160 命，results/stage13_selection_bias_2210100_20261113.json；开轮前 Python 精确核验空闲 non-hash=0；无日志目录纯结果）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
))

EDITS.append((
    "next_chain: **论文手稿 v2 已落盘（docs/1121",
    "next_chain: **Stage13 选择偏差判决性检验确证（docs/1122/1123，判 `stage13_selection_bias_confirmed` 全门过）：轨迹逐位不变下仅追加克隆离策觅食证据，「没吃到」主张 0→80，空点证据 4097/15909⇒1112 选择偏差诊断获**干预确证**（排除归纳器限制）。**诚实边界：克隆探测只在仿真免费，真实具身无世界副本⇒确证病因非解药，死锁仍开放**。下一步最高价值=① **Stage13b 独立带复现**（硬规则3 确证该机制诊断，新预注册新带，机制冻结复制 stage13）；② 负主张形态离线剖析（每命恰 1 条的 when 条件/支持数/稳定性，零新带）；③ 真实探索代价测量（把方向 D 推为可行机制须测真实试空点能量代价 vs 因果知识收益，须新预注册+重定义有空间前置）；④ 手稿补本轮结论（§5.5/§6.3 补干预确证+仿真—真实落差，不改旧版另写）。**注意纪律**：1116–1121 连续六轮论文已纠偏，后续优先机制研究，论文顺带。仍待 owner：决策层方向 D/E/F（1114）、符号判据正式集成（1115，src）、replay 漂移实施（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查（owner-gated）。**前情：**论文手稿 v2 已落盘（docs/1121",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")