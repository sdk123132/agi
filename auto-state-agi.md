# auto-state-agi.md — 自动化状态

last_run: 2026-11-12 09:10
docs_cursor: 440
band_cursor: 964000（本轮零命；下一可用从 964100 起，用前仍 grep）
running: 无
next: **等裁决**（两条 blocking 未变）。裁决前只做零命/工具工作；比较句、倍数、步数账三个工具已齐（`cell_compare.py` / `rate_check.py` / `step_budget.py`），下一份引用这些量的文档应直接调它们
blocking: ① **v7 空格**「≥6 块且 0.05 ≤ p < 0.10」（402 p=0.0703、424 p=0.109）—— 选 A 维持 0.05 还是 B 放宽到 0.10；② **是否新增第 6 族**验证 `deep_sweep` 适用判据——改世界定义
last_blocks: 15（423–424 的 sparse_mid 四臂；425–439 为工具/模板/探针/收口/更正，无新效应）
last_mde: 0.0081（T−S，424）
last_verdict_word: 低于可判门（424 主对比 T−S +0.0026）；本线最强正向证据仍为 410 的 T−M +0.0177（15 块，p=0.0225）

## 本轮（439）要点

- 新增 `scripts/step_budget.py`：输入带 `kinds` 的 rows JSON，**逐命**校验 `steps == Σkinds`，不闭合即退出码 2
- 凭据：384 命、81,616 步；rest 0.576 / forage 0.338 / move 0.085；区间外 ≥27,600 步（0.338）
- 分组：死亡 28,216 步（forage 0.211）、存活 53,400 步（forage 0.406）
- 约定：以后引用步数/占比/区间覆盖一律调此工具，手写分解视为未核实

## 门禁凭据（2026-11-12 09:05）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中；上次 strict 全量 3711367）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**

## history（近 10 轮，一行一轮）

- 2026-11-12 05:30 docs/435　收口文档　提交 b42ace6
- 2026-11-12 06:20 docs/436–437　F217/F219 + F220/F221 更正　提交 9b44587
- 2026-11-12 08:20 docs/438　实测首餐步 + 三项预算　提交 76c8b21
- 2026-11-12 09:10 docs/439　步数账工具化（`step_budget.py`）　零命　本轮提交
