# auto-state-agi.md — 自动化状态

last_run: 2026-11-15 09:00
docs_cursor: 514
band_cursor: 1036300 已用（510）；513 零命零带。下一可用从 1036400 起，用前读账本 + grep
running: 无
next: 513 建了 P3 子树索引（13 份 blocks，词由 `verdict.word()` 按 v7 算出），并抓到一处用词偏差：**484 应为「劣于（未达显著）」，原文写「劣于」**（更正记在 513，484 不改）。两个结构缺口已记：`verdict_index.py` 的 PATTERNS 不含 `*_blocks_*.json`；13 份文件均无 `verdict` 字段。修这两处须批
blocking: **待裁决（六条）**：① 撤销 469/471 分档提案；② 475 §4 判据更正 → 473/474 按 M1 重判；③ `sparse_8` 不入表；④ `sparse_short6` 口径改 +0.13；⑤ 写 v8（证据/状态更新，开关不变）；⑥ 让新结果带 `verdict` 字段并把 `*_blocks_*.json` 加进 `verdict_index.py` 的 PATTERNS
last_blocks: 31（510 的实验；513 零命）
last_mde: 0.02555（511 观测 SD 0.06966）
last_verdict_word: 显著劣于（plan_full_lo，`sparse_mid`，31 块，t=−6.10）；**另：484 的用词更正为「劣于（未达显著）」**

## 本轮（513）要点

- 缺口一：`results/verdict_index_*.json` 只扫 5 个老模式，469–511 的 blocks 文件**全在视野外**
- 缺口二：**13/13 份 blocks 文件没有 `verdict` 字段** → 即便加模式也读不到词
- 建 `results/p3_index_20261115.json`：13 条，词由 `verdict.word()` 从 v7 算出
- **抓到偏差**：`p3_sparse8_ge2` 机器词 = **「劣于（未达显著）」**，484 写的是「劣于」——少了限定；更正记在 513，484 原文不改
- 其余 12 条机器词与文档一致

## 门禁凭据（2026-11-15 09:05）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**
- `design_check.py` 513 PASS

## history（近 10 轮，一行一行）

- 2026-11-15 03:00 docs/506–507　独立复制 +0.1217；合并 +0.1303　3,968 对　提交 ca0080c
- 2026-11-15 05:00 docs/508–509　`sense_long` −4.9pp 显著劣于　3,968 对　提交 9d89f88
- 2026-11-15 07:00 docs/510–511　`sparse_mid` −7.6pp 显著劣于 → 五族闭环　3,968 对　提交 b68c10e
- 2026-11-15 08:00 docs/512　审计：v7 五条族状态全部过期（开关不变）　零命　提交 b17a169
- 2026-11-15 09:00 docs/513　索引：P3 子树 13 条；抓到 484 用词偏差　零命　本轮提交
