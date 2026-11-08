# auto-state-agi.md — 自动化状态

last_run: 2026-11-14 14:00
docs_cursor: 495
band_cursor: 1020500 已用（485）；494 零命零带。下一可用从 1020600 起，用前仍 grep
running: 无
next: 494 把 9 份块级统计全部重算对账：**9/9 自洽**（blocks 字段、mean、SD、t、CI、MDE、符号、`delta = p3 − base` 全对；t 与 MDE 最大偏差 0.0）。v1 的 4 处 MISMATCH 全是审计器误报（舍入容差卡边界 ×3、`rule_ab` 符号存在 `block_delta` ×1），v2 已修正。下一步可做**文档→JSON 的反向核对**（抓 F233 那类"文档抄错、JSON 正确"）
blocking: **待裁决（三条）**：① 是否正式撤销 469/471 的"按出生点分档"提案；② 475 §4 判据更正（G1b 非装置门）→ 473/474 是否按 M1 重判；③ `sparse_8` 是否明令禁入族内采纳表
last_blocks: 31（485 的实验；494 零命）
last_mde: 0.02240（486 观测 SD 0.06107）
last_verdict_word: 低于可判门（plan_full_lo，`sparse_8` 全族，31 块，t=−1.79，CI [−0.04206,+0.00274]）

## 本轮（494）要点

- **审计**：从 `per_block` 重算 mean/SD/SE/t/CI/MDE/符号/每块 delta，逐项核对
- **9/9 全部自洽**；blocks 字段与 `len(per_block)` 无一处不符；t、MDE 重算偏差 **0.0**
- **v1 → v2 的两个修正**（都是审计器的问题，不是数据）：
  - delta 偏差恰为 0.0001（4 位舍入），浮点比较卡边界 → 容差放到 1.5e-4
  - `rule_ab` 的符号存在 `block_delta` 内、不在顶层 → 兼容两种布局
- t 临界值用 Cornish–Fisher（ν≥29，误差 <1e-4）

## 门禁凭据（2026-11-14 14:05）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**
- `design_check.py` 494 PASS

## history（近 10 轮，一行一行）

- 2026-11-14 09:00 docs/489　探针：前沿出餐率两族反向（0.863 vs 0.610）　4,096 次命跑　提交 1e05534
- 2026-11-14 10:00 docs/490　探针：估价水平两族相同；校准一升一降　4,096 次命跑　提交 c4bd38f
- 2026-11-14 11:00 docs/491　探针：预测值零漂移可捕获但不区分成败　2,048 对　提交 b41f7ab
- 2026-11-14 12:00 docs/492　探针：同命内弱正相关 → 更正 491　2,048 对　提交 34019bc
- 2026-11-14 13:00 docs/493　收口：P3 机制支线 24 篇 → 一页　零命　提交 ad468e0
- 2026-11-14 14:00 docs/494　审计：9 份块级统计 9/9 自洽；审计器两处误报已修　零命　本轮提交
