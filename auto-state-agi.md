# auto-state-agi.md — 自动化状态

last_run: 2026-11-15 08:00
docs_cursor: 513
band_cursor: 1036300 已用（510）；512 零命零带。下一可用从 1036400 起，用前读账本 + grep
running: 无
next: 512 审计发现 `configs/policy_axisA_v7.json` 的**五条族状态全部过期**（F180 同型）：4 条语义升级（sparse_8 方向→判不出；sparse_mid/sense_long 方向→显著劣；sparse_short 未定→判不出），1 条（short6）证据与数值仍旧（0.0872 → 0.130）。**开关一个都不用改**，纯文字更新 → v8 待批
blocking: **待裁决（五条）**：① 撤销 469/471 分档提案；② 475 §4 判据更正 → 473/474 是否按 M1 重判；③ `sparse_8` 明令不入表；④ `sparse_short6` 口径改 **+0.13**；⑤ **写 v8**（配置文件的证据/状态追上 31 块，开关不变）
last_blocks: 31（510 的实验；512 零命）
last_mde: 0.02555（511 观测 SD 0.06966）
last_verdict_word: 显著劣于（plan_full_lo，`sparse_mid`，31 块，t=−6.10，CI [−0.10191,−0.051]）

## 本轮（512）要点

- 对账 `policy_axisA_v7.json#per_family` 与 31 块的现状 → **5/5 过期**
- 语义升级 4 条：`sparse_8` 方向负→**判不出**；`sparse_short` 未定→**判不出**；`sparse_mid` 方向→**显著劣**；`sense_long` 方向→**显著劣**
- 证据过期 1 条：`sparse_short6` 仍写 371 的 6 块 +0.0872，现为 62 块 **+0.13029**
- **开关无需改动**（true/false/null 全对）→ 这是纯文字更新，不改行为
- v8 内容已写在 512 §4，可直接抄；数字全部来自 `results/*_blocks_*.json`

## 门禁凭据（2026-11-15 08:05）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**
- `design_check.py` 512 PASS

## history（近 10 轮，一行一行）

- 2026-11-15 01:00 docs/505　探针：8.7 vs 14.0 是 6 块抽样噪声　零命　提交 44b0552
- 2026-11-15 03:00 docs/506–507　独立复制 +0.1217；合并 +0.1303　3,968 对　提交 ca0080c
- 2026-11-15 05:00 docs/508–509　`sense_long` **−4.9pp 显著劣于**　3,968 对　提交 9d89f88
- 2026-11-15 07:00 docs/510–511　`sparse_mid` **−7.6pp 显著劣于** → 五族闭环　3,968 对　提交 b68c10e
- 2026-11-15 08:00 docs/512　审计：v7 五条族状态全部过期（开关不变）　零命　本轮提交
