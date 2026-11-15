"""One-shot bounded state patch for docs/1125 round (auto-state-agi.md).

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
    "running: docs/1124 Stage13b 选择偏差干预确证独立带复现（chain，band_chain 2212100，2026-11-13 22:2x 开跑，本循环唯一写入者）",
    "running: 无",
))

EDITS.append((
    "last_run: 2026-11-13 下午班续38（chain，docs/1122–1123：**Stage13 选择偏差判决性检验**",
    "last_run: 2026-11-13 下午班续39（chain，docs/1124–1125：**Stage13b 选择偏差干预确证独立带复现**，band 2212100 stride600 3 相位，两族各 40 种子×2 臂=160 命，判 `stage13b_selection_bias_replicated` 全门过——C0 探针非侵入 **80 对 (steps,alive) 逐位全等**；C1「没吃到」主张 **observe 0 → probe 80**（两族各 40，每命恰 1 条）；C2 离策觅食 17227 次其中空点 4746（sparse_8 33.9%/short6 22.3%）；零漂移过。与首带 2210100（0→80、4097/15909、34.9%/20.1%）**同量级同形态**⇒**选择偏差干预确证两带确立（硬规则3）**，非种子依赖（区别于 Stage6→6b 先例）。机制定论：归纳器有能力产生负主张（排除归纳器限制），缺的是反例证据（既有策略隐式回避空点）⇒选择偏差是 1112 闭环惰性真实成因。**诚实边界不放松：克隆探测只在仿真免费，真实具身无世界副本⇒确证病因非可行解药，耦合死锁仍开放**；不判存活（两臂轨迹按设计相同）。产物 results/stage13b_selection_bias_2212100_20261113.json、脚本 stage13b_selection_bias_replicate.py（机制冻结复制 stage13）；src/装置一字未改；本机时钟 22:2x–22:3x，workers=6，AC922 未调用，未装依赖，耗时 29.31s）。**前班摘要保留如下**：docs/1122–1123：**Stage13 选择偏差判决性检验**",
))

EDITS.append((
    "docs_cursor: 1123（**1122+1123 = chain Stage13 选择偏差判决性检验",
    "docs_cursor: 1125（**1124+1125 = chain Stage13b 选择偏差干预确证独立带复现（scripts 层机制冻结复制 stage13，ProbeAgent 默认关闭 flag，克隆环境离策觅食探针，src 装置字节不动，band 2212100 stride600 3 相位，两族各 40 种子×observe/probe=160 命）判 `stage13b_selection_bias_replicated` 全门过：**C0 非侵入 80 对 (steps,alive) 逐位全等**；**C1「没吃到」主张 observe 0 → probe 80**（sparse_8 0→40、short6 0→40，每命恰 1 条）；**C2 离策觅食 17227 次、空点 4746 次**（sparse_8 7805 中 2648=33.9%、short6 9422 中 2098=22.3%）；G 零漂移过。**跨带对照：首带 2210100（0→80、15909/4097=25.8%、34.9%/20.1%）vs 独立带 2212100（0→80、17227/4746=27.5%、33.9%/22.3%）完全同量级同形态**⇒**选择偏差干预确证两带确立（硬规则3）**，非幸运抽样（区别于本仓库 Stage6→6b 首带正跨带失败先例）。**机制定论（两带）**：①归纳器**有能力**产生负主张（两带判词4均未命中，排除归纳器限制竞争解释）；②缺的是**反例证据**（observe 臂两带合计 0 条，既有策略隐式回避空点）；③选择偏差是 1112 闭环惰性的真实成因，路径=观察推断→单带干预确证→两带确立。**诚实边界不因两带确立而放松**：克隆探测只在仿真中免费（deepcopy(env)），真实具身体无世界副本、试空点须真花能量⇒**确证病因非提供可行解药**，对真实智能体耦合死锁仍开放（1114 方向 D 探索代价净收益未测）；不判存活（两臂轨迹按设计逐位相同）；每命 1 条负主张形态未剖析；单装置两族跨装置未测。论文素材影响：1112 根因可写「经两带干预实验确证」并同时写明仿真—真实落差，强化 C4 严谨性（本轮不改手稿）。下一步：①负主张形态离线剖析（零新带）；②真实探索代价测量（须新预注册+重定义有空间前置）；③手稿补两带确证结论（另写新版不改旧版）；④主线仍待 owner 采纳。**纪律提醒**：优先机制研究论文顺带（1116–1121 六轮论文偏移已纠）**）。**前班摘要保留如下**：1122+1123 = chain Stage13 选择偏差判决性检验",
))

EDITS.append((
    "；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
    "；**2212100–2213899（docs/1124/1125 Stage13b 选择偏差干预确证独立带复现 band 2212100 stride600 3 相位，2026-11-13，两族各 40 种子×observe/probe=160 命，results/stage13b_selection_bias_2212100_20261113.json；开轮前 Python 精确核验空闲 non-hash=0；无日志目录纯结果）**；下一空窗 2197000 起（2197000–2199999 未用；⚠ 2197000 已被 zero_drift_v05 占用",
))

EDITS.append((
    "next_chain: **Stage13 选择偏差判决性检验确证（docs/1122/1123",
    "next_chain: **Stage13b 选择偏差干预确证两带确立（docs/1124/1125，判 `stage13b_selection_bias_replicated` 全门过）：独立带 0→80 与首带同量级同形态，C0 非侵入 80 对全等，空点 4746/17227⇒选择偏差是 1112 闭环惰性真实成因，**两带确立非种子依赖**。**诚实边界不放松：克隆探测只在仿真免费⇒确证病因非解药，真实具身耦合死锁仍开放**。下一步最高价值=① **负主张形态离线剖析**（每命恰 1 条的 when 条件/支持数/跨相位稳定性，读现有产物或重跑单命零新带，理解链学到什么）；② **真实探索代价测量**（把 1114 方向 D 推为可行机制：真实环境主动试空点的能量代价 vs 因果知识收益，须新预注册+重定义有空间前置，非克隆）；③ 手稿补两带确证结论（另写新版，不改 1116/1119/1121 原文）；④ 剩余文献精读与图表（论文顺带）。**纪律**：优先机制研究，论文顺带。仍待 owner：决策层方向 D/E/F（1114）、符号判据正式集成（1115，src）、replay 漂移实施（1107，src）、主线采纳（K_B=1/v0.15）、捕获率追查（owner-gated）、门禁 4 红处置。**前情：**Stage13 选择偏差判决性检验确证（docs/1122/1123",
))

for old, new in EDITS:
    n = text.count(old)
    if n != 1:
        print(f"ABORT: anchor count={n} for {old[:40]!r}")
        raise SystemExit(2)
    text = text.replace(old, new)

F.write_text(text, encoding="utf-8")
print("OK: 5 anchors replaced (running / last_run / docs_cursor / band_chain / next_chain)")