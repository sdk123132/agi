# auto-state-agi.md — 自动化状态

last_run: 2026-11-15 22:00
docs_cursor: 527
band_cursor: 1054900 已用（524）；526 零命零带。下一可用从 1055000 起，用前读账本 + grep
running: 无
next: **seed_rows 技术债已清**：从 `*_rows_*.json` 回填 **15,760 条**种子级记录，**17/17 双实验**的种子级均值都能复现块级 delta（最大偏差 5e-05，纯舍入）；`guard_check` 三项全 PASS。下一步：无待办；可选 —— 让 `guard_check` 接受 `--seed-rows <账本>`（改脚本行为），或收线
blocking: **无**
last_blocks: 31（524 的实验；526 零命）
last_mde: 0.01968（525 观测 SD 0.05365）
last_verdict_word: 显著优于（plan_full_lo，`sparse_short5`，31 块，t=5.70，CI [+0.03526,+0.07462]）

## 本轮（526）要点

- 问题：525 §8 的 `field` FAIL —— 15 份 P3 结果都没有 `seed_rows`
- 做法：从 `*_rows_*.json` 按 (family, block, seed) 平均 4 个尺度，回填种子行；再验证种子均值能否复现块级 delta
- 结果：**15,760 条**；**17/17** 双实验通过；最大偏差 **5e-05**（四位舍入）
- 跳过 5 份（非双实验）：两份审计、`headroom`（无 rows）、`opp_cost`（行结构不同）、`p3_2x2`（四格）
- `guard_check` 对账本：**saturation / zero_collapse / field 全 PASS**
- 产物：`results/p3_seed_rows_20261115_v3.json`（旁挂，不改旧文件）

## 门禁凭据（2026-11-15 22:05）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**
- `design_check.py` 526 PASS；`guard_check.py` 对账本 3/3 PASS

## history（近 10 轮，一行一行）

- 2026-11-15 15:00 docs/519　决策单：七条 → 可执行补丁　零命　提交 9b70669
- 2026-11-15 17:00 docs/520–521　`sparse_mid6` 复制成立；合并 +0.051　3,968 对　提交 695996d
- 2026-11-15 18:00 docs/522　收口：P3 实验线　零命　提交 f52f034
- 2026-11-15 19:00 docs/523　执行 D1–D6（v7 更新、索引扩面、分档撤回、473/474 重读）　零命　提交 eeeb319
- 2026-11-15 21:00 docs/524–525　注册 `sparse_short5` 并测：+0.055，拐点 4–5　3,968 对　提交 e710094
- 2026-11-15 22:00 docs/526　回填 `seed_rows`：15,760 条，17/17 一致　零命　本轮提交
