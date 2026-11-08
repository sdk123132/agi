# auto-state-agi.md — 自动化状态

last_run: 2026-11-12 05:30
docs_cursor: 436
band_cursor: 964000（本文零命；下一可用从 964100 起，用前仍 grep）
running: 无
next: **等裁决**。两条 blocking 决定下一步：(a) v7 空格补不补、怎么补；(b) 是否新增第 6 个族。裁决前最多做零命工作（数据前审计），不再开新臂
blocking: ① **v7 空格**「≥6 块且 0.05 ≤ p < 0.10」（本线多次落在这格附近：402 p=0.0703、424 p=0.109）—— 选 A 维持 0.05 还是 B 放宽到 0.10；② **是否新增第 6 族**验证 `deep_sweep` 适用判据——改世界定义
last_blocks: 15（423–424 的 sparse_mid 四臂；425–435 为工具/模板/探针/收口，无新效应）
last_mde: 0.0081（T−S，424）
last_verdict_word: 低于可判门（424 主对比 T−S +0.0026）；本线最强正向证据为 410 的 T−M +0.0177（15 块，p=0.0225，显著）

## 本轮（435）要点

- 收口文档：把 391–434 的证据链、机制、边界、判据层产物一次列清
- 一句话结论：`deep_sweep` 修的是"frontier 价值算在终点盘"的估值错位，只在**宽感知+稀疏**有效（+1.77pp ~ +3.65pp），窄感知归零；**不是全局开关**
- 最干净的单条：`sparse_short` 与 `sparse_short6` 资源数相同，感知 6.0→2.5，效应 +1.77pp → 0.0000
- 路线②已关闭（92.8% 无选项，oracle 窗口 0.39%）；路线①在本族无开关（等待不是差别、走偏是常数）
- 未做：`deep_sweep` 与 `plan_full_lo` 的交互检验；`sparse_8`/`sparse_short` 的四臂

## 门禁凭据（2026-11-12 05:25）

- `run_all_gates.py --skip-replay` → **ALL GATES GREEN (3 checks)，退出码 0**
- registered：41,641 文件 0/0/0 INTACT（缓存命中；上次 strict 全量 3711367）
- tests 100%（2 skipped）；doc numbers ALL CONSISTENT；replay **跳过**
- 注：该次门禁启动于 435 的 lint 修补之前；修补只动文档，随后单独复跑 lint 为 PASS

## history（近 10 轮，一行一轮）

- 2026-11-12 02:50 docs/431–432　模板 v3.3/3.4 + 复核功效　提交 d52dcc1
- 2026-11-12 03:40 docs/433　进食间隔解剖　提交 51f56ba
- 2026-11-12 04:30 docs/434　转场方向探针（走偏是常数）　提交 f5de25d
- 2026-11-12 05:30 docs/435　收口：证据链、边界、两条 blocking　零命　本轮提交
