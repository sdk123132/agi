# 1082 预注册：chain 认证谓词可重放性诊断 —— 运行时上下文缺陷论证（纯离线零新带）

- 真实日期：2026-11-13（本机时钟 16:2x 落盘，先于任何执行）
- 线：**chain**（因果认证 / RSI 合流；owner 北极星：架构能用+没人做过优先）
- 类型：预注册（硬规则 2：本文落盘后才做离线诊断；冷却已废除）
- 上游：1080/1081（Stage4 漂移闭环：C2 认证谓词未集成、C5 真链过拟合）→ 本文（诊断认证谓词注入的根本缺陷）
- 带：**零新带、零新世界**（纯离线读 Stage4 产物 results/stage4_drift_2203500_20261113.json + logs/stage4_2203500/life_*.jsonl + 重建链）。
- 代码：新离线脚本 `scripts/stage4_cert_replay_diag.py`（只读产物，检验认证谓词可重放性）。src/、cert_ttl_agent.py、stage3c_predicates.py、registered_*、信任根一字不动。
- 产物：`results/stage4_cert_replay_diag_20261113.json`（拒绝覆盖，只追加）。

gaps_considered: none

本轮未引用 forward claims registry 的 claim ID（用 none）；十项空隙分析如下（硬规则2 可行性预检配套）：①核心假设——认证谓词用 id(obs) 读运行时上下文（stage3c_predicates._CERT_CTX），不是观测的纯函数，破坏 ChainLearner 可重放性根基（docs/930 D6 第三方可离线重判）；②诊断方法——离线重建链后，在「有认证上下文 vs 清空上下文」下分别 score_chain，若预测不一致则证明缺陷；③MAX_CLAIM_WIDTH=2.5 已收紧——1081「widen 吸收」诊断需修正：单 claim widen 上限 2.5 已存在，width7115 是总和；真问题可能是认证谓词上下文缺陷而非 widen 优先；④先证明后实验——本轮先论证+离线检验，不盲目调参；⑤判别力——若认证谓词全 False（无上下文）链预测应改变（cert_claims 的 when 含认证谓词时）；⑥正确设计方向——认证状态需成为观测的可观测代理变量（如「最近资源距离≤交互半径」几何谓词，纯 obs 函数），或链条件直接引用锚点；⑦动 src/ 边界——纯 scripts 层诊断；⑧双加载——viability_agi.*；⑨零新带——不消耗带；⑩编号——1082/1083 接续 docs_cursor=1081。

---

## 1. 背景与本轮唯一问题

1081 Stage4 判 `hash_chain_anchor_broken`，C2 认证谓词未集成、C5 真链过拟合。初诊「widen 优先吸收反例」，但重读代码发现 **MAX_CLAIM_WIDTH=2.5 已收紧**（单 claim widen 超 2.5 即拒绝强制 split），1081 的 width7115.5 是所有 claim 宽度总和。故 widen 优先诊断需修正。

**更根本的缺陷**：认证谓词 `认证IN/认证OUT` 用 `id(obs)` 读运行时全局上下文 `_CERT_CTX`（stage3c_predicates.py:40），**不是观测的纯函数**。而 ChainLearner 的谓词契约（predicates.py:9「every predicate reads only the agent's own observation」）+ 可重放性根基（docs/930 D6：第三方可从日志+链 JSON 离线重判）要求谓词是 obs 的纯函数。认证状态依赖代理历史（锚点积累），用 id(obs) hack 注入破坏了这一契约。

本轮唯一问题：

> **认证谓词的运行时上下文注入是否破坏可重放性（离线重判与在线不一致）？正确的设计方向是什么？**

## 2. 诊断设计（冻结）

**离线检验**（scripts/stage4_cert_replay_diag.py）：
1. 读 Stage4 日志，用 transitions_from_log 重建 transition（带 anchor）。
2. 重建链（从 Stage4 产物的 chain JSON，或重新 fit）。
3. **有上下文**：重放日志时按代理认证逻辑重设 _CERT_CTX（需重跑代理认证，或从日志推断），score_chain。
4. **无上下文**：清空 _CERT_CTX（认证谓词全 False），score_chain 同一链同一 val。
5. 比较两者 correct/errors/coverage：若不一致 ⇒ 认证谓词依赖运行时上下文，离线重判不可复现 ⇒ **可重放性破坏**。

**论证**（先证明）：
- 认证 IN/OUT 是代理内部信念（依赖锚点历史），不是 obs 的函数。两个相同 obs 可对应不同认证状态（历史不同）。
- 故 `holds(认证IN, obs)` 无法仅从 obs 计算 ⇒ 违反谓词契约 ⇒ 第三方离线重判时无法复现认证谓词值 ⇒ D6 破坏。
- **正确方向**：(a) 用观测的几何代理变量（「最近资源距离≤交互半径」纯 obs 函数）替代内部认证状态作链条件——但这是真值几何，不是代理认证（语义不同）；(b) 链条件直接引用锚点（认证主张的 anchor），而非运行时谓词——把认证作为链的 support 证据而非 when 条件；(c) 扩展 Observation 携带认证字段（动 src/，owner 边界）。

## 3. 判词树（冻结，首个命中即判，无事后自由度）

1. 产物读取失败 ⇒ `diag_input_incomplete`。
2. **有上下文 vs 无上下文 score 不一致**（correct 或 errors 不同）⇒ **`cert_predicate_replay_broken`**（认证谓词运行时上下文破坏可重放性，证实根本缺陷）。
3. 两者一致（认证谓词不影响链预测，因 cert_claims=[]）⇒ **`cert_predicate_inert_confirmed`**（认证谓词当前未进链故无影响，但缺陷潜在；1081 C2 不过的根因是谓词没集成而非可重放性）。
4. 无法重建链/上下文 ⇒ `diag_rebuild_failed`。

**边界**：本轮判诊断结论，不修 src/、不采纳。正确设计方向只写建议（动 src/ 须 owner blocking⑭）。

## 4. 可行性预检三件套（硬规则 2）

1. **效应量与分辨率**：诊断端点是 score 一致/不一致（确定性），离线重算可逐位复核。
2. **地板效应**：1081 cert_claims=[]（认证谓词没进链），故无上下文时链预测可能不变（判词 3）；这本身是读数（谓词惰性）。
3. **先验与真值距离**：论证基于代码契约（predicates.py:9 + docs/930 D6），先验明确；离线检验证实/否证。

## 5. 资源与纪律

- 本机单进程，AC922 永久禁用，禁装依赖；纯 CPU。
- results/ 只追加；src/ 与 registered_* 与信任根一字不动；零新带零新世界。
- 日期诚实：真实本机日期 2026-11-13，禁未来日期。
- 不采纳、不改默认值、不删文件、不外发；动 src/ 须 owner。
- **防重叠**：本循环两线唯一写入者；开跑前 running 写上，收口清掉。

## 6. 执行清单（落盘后按序）

1. 写 `scripts/stage4_cert_replay_diag.py`（离线检验认证谓词可重放性）。
2. 设 running；执行离线诊断。
3. 写结果文档 1083（判词 + 论证 + 正确设计方向建议）。
4. 更新 auto-state + run_all_gates --strict + 追加当日日志。