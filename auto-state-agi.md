# auto-state-agi.md — 自动化状态

last_run: 2026-11-15 10:00
docs_cursor: 515
band_cursor: 1036300 已用（510）；514 零命零带。下一可用从 1036400 起，用前读账本 + grep
running: 无
next: 514 从配置读出族结构：**`sparse_short6` 就是 `sparse_short` 把 `sensor_radius` 2.5 换成 6.0**，资源与布局不动。五格读法更正为两因子：**看得远（半径 6）+ 食物大份（6×100）** 才受益。已写下可检验预测：`sparse_short4`(半径4,6×100) ≈ +0.05、`sparse_mid6`(6.0,12×50) 正但更小、`sparse_mid4`(4.0,12×50) ≈ 0 或负 → 下一轮跑这三个，画"半径×份量"二维面
blocking: **待裁决（六条，未变）**：① 撤销 469/471 分档提案；② 475 §4 判据更正 → 473/474 按 M1 重判；③ `sparse_8` 不入表；④ `sparse_short6` 口径改 +0.13；⑤ 写 v8；⑥ 新结果带 `verdict` 字段 + PATTERNS 扩充
last_blocks: 31（510 的实验；514 零命）
last_mde: 0.02555（511 观测 SD 0.06966）
last_verdict_word: 显著劣于（plan_full_lo，`sparse_mid`，31 块，t=−6.10）；484 另更正为「劣于（未达显著）」

## 本轮（514）要点

- 五族参数（同种子）：总能量**全是 600**；只有半径与份量在变
  - `sparse_short6` 6×100、**半径 6.0** → +0.130
  - `sparse_short` 6×100、**半径 2.5** → −0.020
  - `sparse_8` 8×75、2.5 → −0.020；`sparse_mid` 12×50、2.5 → −0.076；`sense_long` 24×25、**6.0** → −0.049
- **一个常数差 15pp**：半径 6.0 vs 2.5（其余全同）
- 第二因子是**份量**：同为半径 6.0，6×100 → +0.130，24×25 → −0.049
- **更正 511**："资源越少越受益"不成立（两族同为 6 资源）；准确说法＝**看得远 + 大份**
- 已写预测（下轮可验）：short4 ≈ +0.05、mid6 正但更小、mid4 ≈ 0/负

## 门禁凭据（2026-11-15 10:05）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**
- `design_check.py` 514 PASS

## history（近 10 轮，一行一行）

- 2026-11-15 05:00 docs/508–509　`sense_long` −4.9pp 显著劣于　3,968 对　提交 9d89f88
- 2026-11-15 07:00 docs/510–511　`sparse_mid` −7.6pp 显著劣于 → 五族闭环　3,968 对　提交 b68c10e
- 2026-11-15 08:00 docs/512　审计：v7 五条族状态全部过期（开关不变）　零命　提交 b17a169
- 2026-11-15 09:00 docs/513　索引：P3 子树 13 条；抓到 484 用词偏差　零命　提交 57aefeb
- 2026-11-15 10:00 docs/514　审计：两族只差 `sensor_radius`（6.0 vs 2.5）＝15pp；五格读法更正　零命　本轮提交
