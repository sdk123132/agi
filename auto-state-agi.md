# auto-state-agi.md — 自动化状态

last_run: 2026-11-12 13:50
docs_cursor: 445
band_cursor: 972100（本轮用到 964100–972100 的链式种子带：每块 640 个种子；下一可用从 973100 起，用前仍 grep）
running: 无
next: 路线③的结论是"当前没有可用的记忆载体"：`export_carry` 锁死下一条命，`export_transfer` 是空操作。下一步应**先决定**是否新增"家庭级先验"的更新量与估计器（属加新机制，需立项），或转回路线①
blocking: 无（四条裁决已落地，见 docs/441）
last_blocks: 9（链式：9 块 × 128 链 × 5 命 × 3 臂 = 17,280 命）
last_mde: 0.0475（443 的登记值；本轮装置门未过，未出判决）
last_verdict_word: 无（装置门 G1 未过：C 臂起跑 sweep_ok 0.611 > 0.20，按预注册不出效应判决）

## 本轮（443–444）要点

- 三臂链式 17,280 命（119.4 s）：N 0.468 / **T 0.468** / C 0.208；起跑 sweep_ok 1.000 / 1.000 / **0.611**
- **T 与 N 在 5,758/5,760 条命上步数完全相同** → `export_transfer` 传的是常数：`cal` 只在有 plan_hook 时累积、`passive_est`/`move_est` 只在 `estimate_costs=True` 时更新、`rho_prior_counts` 本配置不被写
- C 臂劣化随链内位置累积：sweep_ok j=0 1.000 → j=4 0.122，但整体 0.611 未过装置门（要求 ≤0.20）→ **不出判决**
- 结论：路线③当前**没有可用的记忆载体**；要做必须先定义真正会被更新的"家庭级先验"

## 门禁凭据（2026-11-12 13:45）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中；上次 strict 全量 3711367）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**

## history（近 10 轮，一行一轮）

- 2026-11-12 09:10 docs/439　步数账工具化　提交 b9dc063
- 2026-11-12 10:00 docs/440　F223 恒等式更正　提交 8df11f6
- 2026-11-12 10:50 docs/441　四条裁决落地 + 作废清单　提交 8719ff9
- 2026-11-12 11:40 docs/442　路线③开工探针（carry 带错东西）　提交 09caf02
- 2026-11-12 13:50 docs/443–444　三臂链式 17,280 命　T 是空操作 / G1 未过　本轮提交
