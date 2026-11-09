# auto-state-agi.md — 自动化状态

last_run: 2026-11-15 19:00
docs_cursor: 524
band_cursor: 1051800 已用（520）；523 零命零带。下一可用从 1051900 起，用前读账本 + grep
running: 无
next: **七条已落地（D1–D6，D7 保留）**：v7 `per_family` 原地更新到 31 块证据（未建 v8，避免词汇双源）；`verdict_index.py` 现在覆盖 `*_blocks_*.json` 并现算词；473/474 按 M1 重读为 **显著优于**（+1.2pp，触发率仍漂）；分档提案正式撤回。备份分支 `backup/pre-decisions-20261115` 已推。下一步：无新方向时本线转低活动（只做记账）
blocking: **仅剩 D7**：是否注册新族（半径 4.5/5.0/5.5 或 6×50）以定拐点——只影响曲线形状，不改变任何采纳决定
last_blocks: 31（520 的实验；523 零命）
last_mde: 0.02289（521 观测 SD 0.06240）
last_verdict_word: 显著优于（延迟触发规则；473 数据按 M1 重读，+0.01234，CI [+0.00667,+0.01801]，17 正/3 负）

## 本轮（523）要点

- **备份**：`backup/pre-decisions-20261115` @ f52f034，已推 origin
- **v7 原地更新**（不改词汇与 ceiling_rule）：short6 +0.130/62 块｜sparse_8 & sparse_short "below the gate (31)"｜sparse_mid −0.076 显著劣｜sense_long −0.049 显著劣
- **未建 v8**：`verdict.py` 硬编码读 v7，建 v8 会分裂词汇源（F181）→ 改在原地更新，文件头加 `updated`
- **D6**：`verdict_index.py` 加 `*_blocks_*.json`、缺 verdict 时现算、缺 p 时按符号计数现算 → 新索引 24 条（含 15 份 P3 块文件）
- **D1**：分档提案正式撤回（写在 523，不改 469/471）
- **D2**：473/474 按 M1 重读 → **显著优于（+1.23pp，CI [+0.67,+1.80]pp）**；触发率 0.000–0.219 的漂移作为范围写清
- **D7** 未做：注册新族只改曲线形状，不加

## 门禁凭据（2026-11-15 19:05）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**
- `design_check.py` 523 PASS

## history（近 10 轮，一行一行）

- 2026-11-15 12:00 docs/515–516　2×3 网格：半径阈值 6.0；short4 预测被否证　11,904 对　提交 cb8d59b
- 2026-11-15 14:00 docs/517–518　第三行：`sense_short` −9.0pp；网格完整　3,968 对　提交 9a25953
- 2026-11-15 15:00 docs/519　决策单：七条待裁 → 可执行补丁　零命　提交 9b70669
- 2026-11-15 17:00 docs/520–521　`sparse_mid6` 复制成立；合并 +0.051　3,968 对　提交 695996d
- 2026-11-15 18:00 docs/522　收口：P3 实验线　零命　提交 f52f034
- 2026-11-15 19:00 docs/523　**执行**：D1–D6 落地（v7 更新、索引扩面、分档撤回、473/474 重读）　零命　本轮提交
