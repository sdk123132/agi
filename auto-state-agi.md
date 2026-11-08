# auto-state-agi.md — 自动化状态

last_run: 2026-11-12 10:50
docs_cursor: 442
band_cursor: 964000（本轮零命；下一可用从 964100 起，用前仍 grep）
running: 无
next: 四条仲裁已落地（docs/441），本线无未决 blocking。下一步从【主线方向】开放路线里选**新的**一条（①动作集合 / ③跨世界记忆），先检索 → 探针 → 预注册；不再在 deep_sweep 上做实验
blocking: 无（原两条已裁决：v7 空格维持 0.05；不加第 6 族；历史不回扫改挂清单；`deep_sweep` 不设默认）
last_blocks: 15（423–424 的 sparse_mid 四臂；425–441 为工具/模板/探针/收口/更正/裁决，无新效应）
last_mde: 0.0081（T−S，424）
last_verdict_word: 低于可判门（424 主对比 T−S +0.0026）；本线最强正向证据为 410 的 T−M +0.0177（15 块，p=0.0225），按裁决只能写"显著"（p<0.05 达标）

## 本轮（441）要点

- **裁决落地**：① v7 空格维持 p<0.05（402 p=0.0703、424 p=0.109 一律"优于（未达显著）"）；② 不加第 6 族；③ 历史不回扫，改挂清单；④ `deep_sweep` 不设默认
- **已作废表述清单**（11 条）：392 的 9/9、416 的 h=6 最好、420 的"更差一档"、428 的 6.8×、433 的"区间几乎相同"、434 的 no_target、435 的两处、436 的两项补齐、438 的首餐解释、probe2 的恒等式
- 使用约定：引用清单左列句子必须同段注明右列文档号

## 本轮顺带修的环境问题

- `.venv\Scripts\python.exe` 一度报 `No module named 'encodings'`，原因是 shell 里 `PYTHONHOME` 被指向仓库目录；清空 `PYTHONHOME`/`PYTHONPATH` 后恢复正常（`sys.base_prefix` 回到 runtime python）。**后续调用 python 前建议先清这两个变量。**

## 门禁凭据（2026-11-12 10:45）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中；上次 strict 全量 3711367）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**

## history（近 10 轮，一行一轮）

- 2026-11-12 06:20 docs/436–437　F217/F219 + F220/F221 更正　提交 9b44587
- 2026-11-12 08:20 docs/438　实测首餐步 + 三项预算　提交 76c8b21
- 2026-11-12 09:10 docs/439　步数账工具化　提交 b9dc063
- 2026-11-12 10:00 docs/440　F223 恒等式更正 + 末段空转　提交 8df11f6
- 2026-11-12 10:50 docs/441　四条裁决落地 + 作废清单　零命　本轮提交
