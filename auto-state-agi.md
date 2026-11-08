# auto-state-agi.md — 自动化状态

last_run: 2026-11-12 17:20
docs_cursor: 449
band_cursor: 975100（本轮探针复用 949220/300/400；下一可用从 976100 起，用前仍 grep）
running: 无
next: 记录断链后 90 步的**容量轨迹**（cap、最近有货资源距离、能量），回答"油箱满了之后为什么没等到能吃的时刻"——这是单点探针测不出来的，必须时间序列
blocking: 无（四条裁决已落地，见 docs/441）
last_blocks: 3（448 探针：384 命）
last_mde: 0.0475（443 登记值；448 为探针，不出判决）
last_verdict_word: 无（448 为探针）

## 本轮（448）要点

- 断链点真值（最后一次觅食后第一步）：死亡组 `no_food` **0.61**、`unreachable` 0.36、`affordable_full` 0.03；有货时中位距离 **1 步**
- **桶名更正**：所谓 `unreachable` 实为**容量受限**——断链时 cap≈1.5，`gain=min(rem,25,cap)≈1.5`，任何行程都判负；距离只有 1 步
- 存活组对照：`no_food` 0.43、容量受限 0.57、`affordable_full` 0.00
- 未解问题：断链后 90 步里 95% 是 rest、能量 98.5→0，**为什么没等到 cap 涨起来再吃**？单点测不出，需要时间序列

## 门禁凭据（2026-11-12 17:15）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中；上次 strict 全量 3711367）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**

## history（近 10 轮，一行一行）

- 2026-11-12 14:50 docs/445　估计器打开后的通道（+0.5%）　提交 59d77f4
- 2026-11-12 15:40 docs/446　间距载荷会把 h 推错　提交 7753858
- 2026-11-12 16:30 docs/447　断链时刻（第 42 步、近满油）　提交 b877f96
- 2026-11-12 17:20 docs/448　断链点真值（61% 无食物 / 36% 容量受限）　本轮提交
