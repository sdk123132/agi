# 1083 结果：chain 认证谓词可重放性诊断 —— 判词 `cert_predicate_inert_confirmed`；根因=运行时上下文在离线 fit 时为空致谓词恒 False；正确设计方向

- 真实日期：2026-11-13（本机时钟 16:2x–16:3x）
- 线：**chain**（因果认证 / RSI 合流；owner 北极星：架构能用+没人做过优先）
- 类型：**离线诊断结果**（预注册 docs/1082 先落盘，后诊断；硬规则 2；先证明后实验）
- 上游：1080/1081（Stage4：C2 认证谓词未集成）→ 1082（诊断预注册）→ 本文
- 带：**零新带零新世界**（纯离线读 Stage4 产物 + 日志重建 transition）
- 判词：**`cert_predicate_inert_confirmed`**（docs/1082 §3 冻结判词树第 3 条命中）
- 产物：`results/stage4_cert_replay_diag_20261113.json`（拒绝覆盖，只追加）
- 代码：`scripts/stage4_cert_replay_diag.py`（只读产物）。src/、stage3c_predicates.py、cert_ttl_agent.py 一字未改。

gaps_considered: none

本文逐条回收 docs/1082 预注册十项空隙：①核心假设——认证谓词用 id(obs) 读运行时上下文非 obs 纯函数，违反 predicates.py:9 契约 + docs/930 D6；②诊断方法——有/无上下文 score 比较；③MAX_CLAIM_WIDTH=2.5 已收紧，1081「widen 吸收」诊断修正；④先证明后实验——本轮论证+离线检验；⑤判别力——三上下文 score 全同（cert_claims=[]故谓词惰性）；⑥正确设计方向——§3 三选项；⑦动 src/ 边界——纯 scripts 诊断；⑧双加载——viability_agi.*；⑨零新带；⑩编号——1083 接续。**新增根因发现**：认证谓词没进链的真根因不是 widen 优先，而是**离线 fit 时 _CERT_CTX 为空 → 认证谓词恒 False → _separators 永不选认证谓词**（§2）。

---

## 0. 一句话结论

诊断判词 `cert_predicate_inert_confirmed`：认证谓词当前**惰性**（cert_claims=[]，没进链），三种上下文（清空/随机/全 IN）下链 score 完全相同（errors 1849, correct 5099, coverage 6948）⇒ 可重放性缺陷尚未实际触发（因谓词没进链）。**但根因诊断清楚了**：认证谓词没进链不是 1081 初诊的「widen 优先吸收」（MAX_CLAIM_WIDTH=2.5 已收紧），而是**离线 fit 时运行时上下文 _CERT_CTX 为空 → 认证谓词恒 False → `_separators` 的 `holds(认证IN, transition.pre)` 永假 → 认证谓词永不被选为 separator**。这是运行时上下文注入方式的根本缺陷：认证状态依赖代理历史，不是 obs 纯函数，离线重放时无法复现。

---

## 1. 诊断读数

| 上下文 | errors | coverage | correct | width |
|---|---:|---:|---:|---:|
| clear（清空，谓词全 False） | 1849 | 6948 | 5099 | 1900.0 |
| random（随机设 in/out/amb） | 1849 | 6948 | 5099 | 1900.0 |
| allin（全设 in） | 1849 | 6948 | 5099 | 1900.0 |

- fit_trans 12724、val_trans 7591（从 Stage4 日志 transitions_from_log 重建，无世界重跑）。
- 链 7 claim，**cert_claims=[]**（无 claim 的 when 含认证谓词）。
- 三上下文 score 逐位相同 ⇒ replay_broken=False（谓词惰性，没进链故上下文无影响）。

## 2. 根因：运行时上下文在离线 fit 时为空

### 2.1 因果链

1. 认证谓词 `认证IN/认证OUT` = `_cert_of(obs) == "in"/"out"`，`_cert_of` 读 `_CERT_CTX[id(obs)]`（stage3c_predicates.py:48）。
2. **在线运行**（stage4_drift_loop）：CertAgent.act 每步 set_cert(obs, claim)，上下文有值。
3. **离线 fit**（本轮诊断 + 任何第三方重判）：transitions_from_log 重建 obs 是新对象，`_CERT_CTX` 为空 ⇒ `_cert_of` 返回 "amb" ⇒ 认证IN/OUT 恒 False。
4. ChainLearner.`_separators`（learn.py:279）：`if not predicates.holds(name, transition.pre): continue` ⇒ 认证谓词恒 False ⇒ **永不被选为 separator** ⇒ split 候选不含认证谓词 ⇒ cert_claims=[]。

### 2.2 为什么 1081 在线运行也没集成

1081 在线 fit 时上下文有值，但 `_separators` 选 separator 要求 `cut > 0`（能排除 support）。认证 IN 在 forage 成功步几乎恒真（几何一致），对 support 的 cut=0 ⇒ 不选。加上 widen 上限 2.5 内可容纳的反例 ⇒ 认证谓词无区分力。**双重原因**：在线时区分力不足 + 离线时上下文丢失。

### 2.3 修正 1081 诊断

1081 初诊「widen 优先吸收反例」不准确：MAX_CLAIM_WIDTH=2.5 已收紧（learn.py:36），单 claim widen 超 2.5 即拒绝。width 7115.5/1900.0 是**所有 claim 宽度总和**（score_chain 累加），非单 claim。真根因是认证谓词的运行时上下文依赖（§2.1）+ 在线区分力不足（§2.2）。

## 3. 正确设计方向（只建议，动 src/ 须 owner）

认证（依赖历史的内部信念）要成为因果链的可观测条件，有三条路：

- **(a) 几何代理谓词**：用「最近可见资源距离 ≤ 交互半径」（纯 obs 函数）作链条件。优点：可重放、纯 obs。缺点：这是**真值几何**，不是代理的认证信念（代理可能认证 amb 但几何上在半径内）——语义不同，丢了「认证」的认知含义。
- **(b) 认证作为 support 锚点证据，而非 when 条件**：链的 when 仍用纯 obs 谓词，认证主张作为 claim 的 support/refutation anchor（已接哈希链）。认证的可作废性体现在「锚点过期 → support 失效 → 链主张被修正」，而非 when 条件。优点：保持谓词纯 obs + 可重放，认证通过锚点生命周期参与自迭代。**这是与现有架构最兼容的方向**。
- **(c) 扩展 Observation 携带认证字段**：让认证状态成为 obs 的一部分（动 src/environment.py + Observation，owner 边界 blocking⑭）。优点：认证成为可观测。缺点：改 src/ 信任根，且认证是代理内部状态放进环境观测语义上别扭。

**推荐 (b)**：认证作为锚点证据参与链自迭代，when 条件保持纯 obs 谓词。这保留了「可作废认证链」的核心（锚点过期→support 失效→revise 修正），又不破坏可重放性。下一轮可 scripts 层原型验证 (b)。

## 4. 边界

1. **本轮判诊断结论**，不修 src/、不采纳。
2. **可重放性缺陷潜在但未实际触发**（谓词惰性）；一旦认证谓词进链 when 就会触发。
3. **正确方向 (b) 是建议**，下一轮 scripts 层原型验证。

## 5. 对架构的含义（owner 北极星）

- **「没人做过」的核心难题定位清楚**：可作废认证（内部信念、依赖历史）与因果链可重放性（谓词须 obs 纯函数）的张力。方向 (b)「认证作为锚点证据而非 when 条件」是化解张力的关键设计，与现有哈希链架构兼容。
- 这是架构能不能用的关键一步，比盲目调参有价值。论文素材：这个张力与化解方案本身是可发表的设计贡献（待原型验证后沉淀）。

## 6. 产物与纪律自查

- 产物：`results/stage4_cert_replay_diag_20261113.json`（三上下文 score + cert_claims + 论证）。
- 脚本：`scripts/stage4_cert_replay_diag.py`。本机单进程，AC922 未调用，未装依赖，耗时 20.62s。
- [x] 预注册先于执行；判词树冻结；先证明后实验；src/ 字节不动
- [x] 零新带零新世界；不利读数（谓词惰性、根因缺陷）如实记
- [x] 不采纳、不改默认值、不触 src/；不删文件
- [x] 日期真实；编号 1083 接续；gaps_considered 行首 none 格式合规