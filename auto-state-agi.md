# auto-state-agi.md — 自动化状态

last_run: 2026-11-12 11:40
docs_cursor: 443
band_cursor: 964000（本轮探针复用 949220–949239 种子；实验带下一可用从 964100 起，用前仍 grep）
running: 无
next: 路线③第一项预注册：三臂 **无 carry / `export_transfer` / `export_carry`**，15 块 × 32 种子 × 4 尺度（每块串 10 条命的链），`export_carry` 作**负面控制**（应当更差，用来证明通道确实在传信息）
blocking: 无
last_blocks: 15（423–424 的 sparse_mid 四臂；425–442 为工具/模板/探针/收口/更正，无新效应）
last_mde: 0.0081（T−S，424）
last_verdict_word: 低于可判门（424 主对比 T−S +0.0026）；本线最强正向证据为 410 的 T−M +0.0177（15 块，p=0.0225）

## 本轮（442）要点

- 文献：lifelong RL via neuromodulation（2408.08446）、VERSE（2309.08227）、Dynamic Consolidation（Neural Comp 2023）——都在问"跨任务保留什么"
- **代码事实**：`export_transfer()` 只带家庭级先验；`export_carry()` 额外带 `discovered`/`new_cells_seen`（本命进度），而前者的注释明确说后者会关掉探索
- **探针**（20 命/组）：链式 `export_carry` → alive **0.05（1/20）**、median 143 步、前沿步数 **5**、起跑 `sweep_ok` **0.00**、`discovered` 0→16；独立 → alive 0.65、300 步、前沿 174、`sweep_ok` 0.95
- 机制结构性：第 1 条命后 `discovered/n ≥ 0.95` → `_sweep_ok` 恒 False → 前沿分支一次不进
- **结论**：跨世界记忆不是"要不要做"，而是"现成通道带错了东西"；安全的 `export_transfer` 从未被这条线用过

## 门禁凭据（2026-11-12 11:35）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中；上次 strict 全量 3711367）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**
- 环境：调用 python 前需清空 `PYTHONHOME`/`PYTHONPATH`（否则 venv 报 `No module named 'encodings'`）

## history（近 10 轮，一行一轮）

- 2026-11-12 08:20 docs/438　实测首餐步 + 三项预算　提交 76c8b21
- 2026-11-12 09:10 docs/439　步数账工具化　提交 b9dc063
- 2026-11-12 10:00 docs/440　F223 恒等式更正　提交 8df11f6
- 2026-11-12 10:50 docs/441　四条裁决落地 + 作废清单　提交 8719ff9
- 2026-11-12 11:40 docs/442　路线③开工探针（carry 带错东西）　本轮提交
