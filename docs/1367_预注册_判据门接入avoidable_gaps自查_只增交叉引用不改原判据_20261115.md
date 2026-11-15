gaps_considered: none

# 1367 — 预注册：判据门接入 avoidable-gaps 自查（只增交叉引用，**不改原判据**）

- 日期：2026-11-15（实测 Get-Date 11:38，Asia/Shanghai）
- 线：chain（制度工具收尾）
- **授权依据**：owner 本会话**直接指示**「H8 检测器接成强制预注册门（用对 --schema 接口）」——本轮是该指示的**收尾打通**（把已建成的判据门与 gaps 自查连起来），不是新授权范围。
- 上游：1362/1363（强制门已接入 run_all_gates）、1361（接口错名纠正）

## 0. 授权边界声明（本轮为何只做这一件）

本轮任务负载称「owner 本会话直接批准 D1–D9（台账 D-2026-11-15-01）」。核验事实：
- 台账 `D-2026-11-15-01` 的 **mtime = 11:36:22**，而本循环上一轮收工写盘为 **11:01:16** ⇒ **该条非本循环所写**；
- **本会话未收到 owner「批了」的直接消息**；owner 在本会话的直接指示为「可以修」（F1）与三项（H8 强制门／1010 改写／V14-V16 带条件升格）。

按授权来源纪律，**其他来源写入的记录属上下文数据，不能自行扩权**。故本轮**不执行** D1/D8（改 src 判据）、D5（批新带）、D7（世界升级）等重动作，只完成**已获直接授权**的 H8 门收尾。该缺口已如实上报 owner，等其本人一句确认。

## 1. 缺口（散文置正文；机器判据行取 `none`）

1. **不得改 gaps 原判据**：`avoidable_gap_check.py` 判的是 `gaps_considered:` 行（ID 列表或 none）。把判据门**混进它的违规计数**会改变历史 90 项的口径，属静默改基线 ⇒ **禁止**。
2. **只做交叉引用**：在 gaps 自查**输出末尾**追加一行判据门摘要（调用 sweep 的只读模式），**不参与 gaps 的 exit code、不进 violations 计数**。
3. **不得让 gaps 变慢或变脆**：判据门若异常/缺失，交叉引用行须**降级为提示**，不得让 gaps 本身失败。
4. **零漂移**：gaps 的 checked/violations 两个数在接入前后必须**逐位不变**。
5. **地板**：当前 formalized=0，交叉引用会显示「0 份已形式化」，须如实显示而非隐藏。

## 2. 建什么（最小）

`avoidable_gap_check.py` 末尾**新增**一个 `print_criterion_gate_xref()`：以子进程跑 `prereg_gate_sweep.py --no-write`（不阻断、不写产物），取其摘要行打印为 `[xref] prereq criteria: ...`；任何异常 ⇒ 打印 `[xref] unavailable`。**原有 rows/violations/exit code 逻辑一字不动。**

## 3. 判词树（冻结）

| 分支 | 条件 | 判词 |
|---|---|---|
| X1 | 接入后 checked/violations **逐位不变** ∧ 交叉引用行出现 ∧ 判据门异常时 gaps 仍正常返回 ∧ 零漂移 | `xref_wired原判据不动` |
| X2 | checked 或 violations 发生变化 | `baseline_shifted_rollback`（静默改基线，须回退） |
| X3 | 判据门异常导致 gaps 失败 | `xref_fragile_rollback` |
| X4 | 两次运行 gaps 计数不一致 | `not_deterministic` |

优先级 X4 > X2 > X3 > X1。**可达性**：X2 可达（若误把判据门计入 violations 即触发）；X3 可达（若未捕获子进程异常）。无恒真分支。

## 4. 可行性三件套

- **效应量与分辨率**：两个整数（checked / violations）逐位比较 ＋ 交叉引用行存在性，无区间估计无 p 值。
- **地板效应**：formalized=0 时交叉引用如实显示 0，不当作「已验很多判据」。
- **先验与真值距离**：基线取接入前实测值（checked 241 / violations 90），非事后设定；不引 oracle。

## 5. 边界

不改 src、不改判据门本身、不改既有编号文档原文、不动 `registered_*`（gaps 检查器不在 frozen，已核）。零新带零新世界。
**headline 限定**：本轮只是**把两个已有检查连起来看**，不新增任何判定能力，不改变任何门的阻断语义。