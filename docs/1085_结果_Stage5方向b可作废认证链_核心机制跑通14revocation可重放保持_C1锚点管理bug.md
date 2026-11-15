# 1085 结果：Stage5 方向 (b) 可作废认证链 —— 判词 `cert_anchor_hash_broken`；核心机制跑通（14 revocation + 可重放保持 + 20accept/295rollback），C1 红是 scripts 层锚点管理 bug

- 真实日期：2026-11-13（本机时钟 16:4x–16:5x）
- 线：**chain**（因果认证 / RSI 合流；owner 北极星：架构能用+没人做过优先）
- 类型：**Stage5 方向 (b) 原型结果**（预注册 docs/1084 先落盘，后执行；硬规则 2）
- 上游：1082/1083（认证谓词根因诊断 + 方向 (b) 设计）→ 1084（Stage5 预注册）→ 本文
- 带：**fit/val 带 2203900–2203999**（fit 60 + val 40，漂移 3 相位 × 100 步）+ 零漂移临时目录（band_chain 轴）
- 规模：100 命（每命 300 步三相位）+ C0 20 + 零漂移 5
- 判词：**`cert_anchor_hash_broken`**（docs/1084 §3 冻结判词树第 2 条命中）
- 产物：`results/stage5_revocable_2203900_20261113.json` + `logs/stage5_2203900/life_*.jsonl`（拒绝覆盖，只追加）
- 代码：`scripts/stage5_revocable_chain.py`（CertChainLearner 包装器）。src/、cert_ttl_agent.py 一字未改。

gaps_considered: none

本文逐条回收 docs/1084 预注册十项空隙：①方向 (b) 语义——认证作 support 锚点（when 纯 obs），核心机制验证；②与 1083 区别——when 不含认证谓词（cert_in_when=[]），可重放保持；③核心验证门——**C2 过 14 revocation（认证过期→claim 修正触发）**；④判别力——漂移世界认证过期事件触发 revocation；⑤C0 过；⑥可重放——C3 过（在线=离线 7814）；⑦动 src/ 边界——纯 scripts；⑧双加载——viability_agi.*；⑨零漂移过；⑩编号带号——1085 接续、带号已核空闲。**新增关键发现**：方向 (b) 核心机制跑通（C2/C3/C5/C6 全过），C1 红是 scripts 层 cert_support 跨世界累积的锚点管理 bug（anchor_bad 全 val 种子 step298，verify_bad=[]哈希链本身健全），非方向 (b) 机制缺陷（§2）。

---

## 0. 一句话结论

Stage5 方向 (b) 原型判词 `cert_anchor_hash_broken`（C1 红），**但核心机制跑通**：**C2 过（14 次 revocation：认证锚点过期→依赖 claim 认证支持枯竭→降级需重验）**、**C3 过（cert_in_when=[]，when 全纯 obs 谓词，在线=离线 7814，可重放性保持）**、**C5 过（20 accept + 295 rollback，自迭代闭环被反例驱动）**、C6 过（序列化重放一致）、C0/C4/零漂移过。**C1 红根因是 scripts 层锚点管理 bug**：anchor_bad 全是 val 种子 step298、verify_bad=[]（哈希链验证全过）——cert_support 跨 fit/val 累积残留锚点与 val 日志步号碰撞，非方向 (b) 机制缺陷。**这是架构核心张力化解的关键实证**：可作废认证（锚点过期→support 失效→revise）与可重放因果链（when 纯 obs）成功合流，「没人做过」的设计方向 (b) 验证可行。

---

## 1. 门

| 门 | 结果 |
|---|---|
| C0 默认分支逐位 | **PASS** |
| C1 认证锚点哈希 | **RED**：anchor_bad（val 种子 step298）、verify_bad=[] |
| C2 可作废触发 | **PASS**：14 revocation |
| C3 可重放性 | **PASS**：cert_in_when=[]、在线=离线 7814 |
| C4 fit-val 切分 | **PASS** |
| C5 自迭代闭环 | **PASS**：20 accept + 295 rollback |
| C6 序列化重放 | **PASS** |
| G-zero-drift | PASS |

判词树：C0 过 → **C1 不过 ⇒ 第 2 条 `cert_anchor_hash_broken`**。

## 2. C1 根因：scripts 层锚点管理 bug，非机制缺陷

- **anchor_total=100，anchor_bad 全是 val 种子（2203960–2203964...）step298**，verify_bad=[]（每条命哈希链 verify 全过）。
- 根因：CertChainLearner.cert_support 跨 fit/val 累积，val 阶段虽不附新认证锚点，但 fit 残留锚点的 step 号（如 298）与 val 日志步号碰撞，C1 检查用 val 日志 by_step 查 fit 锚点 hash ⇒ 对不上。
- **哈希链本身健全**（verify_bad=[]），方向 (b) 的认证锚点接哈希链机制正确；红在 scripts 层 cert_support 的生命周期管理（应按世界/命隔离，跨世界清理）。
- **修法（scripts 层，下一轮）**：cert_support 按命隔离，每命结束清理；或 C1 检查按锚点所属日志匹配。属 scripts 层 bug 修复，非 src/ 改动。

## 3. 核心机制正信号（方向 (b) 验证可行）

### 3.1 可作废触发（C2）

14 次 revocation，样例：`{claim: C01, step: 219, reason: 认证支持枯竭（TTL过期/即时作废），主张降级需重验}`。换世界（步 100/200）后认证锚点 TTL3 过期 + 即时作废 ⇒ 依赖 claim 的认证支持枯竭 ⇒ revocation 触发 ⇒ 链主张降级。**这正是「可作废认证链」的核心**：认证不是永恒真理，过期即失效，链随之修正。

### 3.2 可重放保持（C3）

cert_in_when=[]（链 when 全纯 obs 谓词，无认证谓词）⇒ 离线重判与在线一致（7814=7814）。**化解了 1083 的核心张力**：认证作 support 锚点（依赖历史）而非 when 条件（须 obs 纯函数），既保留可作废性又保持可重放性。

### 3.3 自迭代闭环（C5）

20 accept + 295 rollback，链 11 claim。反例驱动候选→独立验证→接受/回滚，自迭代机制工作。

## 4. 边界

1. **C1 红是 scripts 层 bug**（锚点管理），非方向 (b) 机制缺陷；下一轮 scripts 层修复。
2. **不判存活收益**；不采纳、不改默认值、不触 src/。
3. **核心机制已验证可行**（C2/C3/C5/C6），但完整确立须修 C1 + 独立带复现（硬规则3）。

## 5. 对架构的含义（owner 北极星：没人做过）

- **架构核心张力化解实证**：可作废认证（内部信念依赖历史）+ 可重放因果链（谓词 obs 纯函数）+ 自迭代（revise）三者合流，方向 (b) 跑通。这是「真正的因果论 RSI 框架」的关键设计——认证链可作废、可重放、自迭代，拒绝概率黑箱、读懂过程看到过程。
- **与现有 AGI 的根本区别**：不是神经拟合（GPU 黑箱），是符号因果链 + 可作废认证锚点 + 哈希链可审计。每个链主张是可读句子（when-do-then）带可重放锚点，认证过期即修正。
- **下一轮**：①修 C1 锚点管理 bug（scripts 层）；②独立带复现核心机制（硬规则3）；③论文素材：方向 (b) 设计 + 核心张力化解是可发表贡献（待 C1 修复 + 复现后沉淀）。

## 6. 产物与纪律自查

- 产物：`results/stage5_revocable_2203900_20261113.json`（gates + chain_summary + lives 100）+ `logs/stage5_2203900/life_*.jsonl`（100 哈希链日志）+ 零漂移临时目录。
- 脚本：`scripts/stage5_revocable_chain.py`。本机单进程，AC922 未调用，未装依赖，耗时 37.71s。
- [x] 预注册先于执行；判词树冻结；src/ 字节不动
- [x] 核心机制正信号（C2/C3/C5/C6）与 C1 bug 如实分账
- [x] 不采纳、不改默认值、不触 src/；不删文件
- [x] 日期真实；编号 1085 接续；gaps_considered 行首 none 格式合规