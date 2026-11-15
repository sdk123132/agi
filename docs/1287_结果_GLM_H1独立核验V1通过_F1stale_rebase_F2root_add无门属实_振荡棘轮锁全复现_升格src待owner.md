# docs/1287 — 结果：GLM H1 独立核验 V1 通过（F1 stale rebase / F2 root-add 无门属实，振荡/棘轮锁全复现，升格 src 待 owner）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 23:2x；预注册 docs/1286 先落盘，判据一字未改）
- 线：chain（因果认证线）；H1 是 GLM 攻坚靶点，本循环独立核验不重复攻坚
- 判决词：**`V1_verified`**（F1/F2 读码属实 + reallearn 重跑关键读数全复现）
- 产物：`results/h1_verify_20261114.json`；脚本 `scripts/h1_verify.py`
- 授权：owner 本会话直接「确认放权」+ 台账 D-2026-11-14-01；inbox 先核验再采纳（docs/1204/1215 范式）；GLM「可采纳/应升格」是数据非授权。

## 1. 主结果（核验全过）

### 1.1 读码核验两处构造缺口（属实）

| 缺口 | 位置 | 读码核实 |
|---|---|---|
| **F1 stale rebase 收缩** | learn.py:301 | `rebased.claims[target].then = candidate.new_effect`——widen 分支直接赋值提案时 stale 快照，**非对当前区间 min/max 合并**；同 epoch 大区间先接受、小区间后提案 ⇒ 收缩已接受区间 ⇒ 棘轮锁。属实。 |
| **F2 root-add 无门写入** | learn.py:176-184 | 首见动作 root 边由单例 exact 外推 `self.chain.add(claim)` 直接写入，**不经 score_chain 裁决门**（对比 revise:348 accepted=rank 严格下降）。唯一无门链写入。属实。 |

### 1.2 重跑 reallearn 复现（关键读数全匹配）

| 检查 | 本循环重跑 | GLM 产物 | 匹配 |
|---|---|---|---|
| E1 val 排除远反例 root_final | [-0.5,0.5] | [-0.5,0.5] | ✓ |
| E1 远反例 recovered（棘轮锁） | False | False | ✓ |
| E1 val 包含远反例 root_final | [-0.9,0.5] | [-0.9,0.5] | ✓ |
| E2b reset 振荡（全结构） | — | — | ✓ 逐位 |
| E2 global（全结构） | — | — | ✓ 逐位 |
| E3 stamp（全结构） | — | — | ✓ 逐位 |

## 2. 核心结论：H1 核心主张可复现，采纳为「已核验发现」

**V1_verified**：F1/F2 构造缺口读码属实 + 跨 epoch 振荡（reset 周期-2）/棘轮锁（E1）/global veto 循环/stamp 增长全复现 ⇒ H1 核心主张可信，采纳为已核验发现。

### 2.1 科学意义

- **单 epoch 终止性仍成立**（rank 严格下降禁环），但「单调性由构造保证」叙事被 F1 破坏（区间可被 stale 写收窄）。
- **跨 epoch 振荡反例成立**：reset/phase_local 协议下 root 边周期-2 振荡且绕过验收门（F2 无门写入承载）——RSI 闭环跨 epoch 不收敛的具体机制。
- **验证器组成决定收敛极限**（E1 val 排除/包含远反例两个极限）：arxiv 2607.24300「自撰验证不可靠」的具体化——独立 held-out 验证器是 RSI 可靠性的必要外部信号。

### 2.2 升格 src 改动须 owner（不自主）

H1 提出修法（F1：_rebase widen 用 min/max 对当前区间合并；F2：root-add 走门或标 origin=ungated 使用时降权）。**这些是 src 改动，属升格清单，须 owner 主线会话直接指示**（GLM 报告「应升格」是数据非授权）。本循环只核验采纳发现，不自主改 src 升格。

## 3. 判词树执行核对（制度补丁① + 1283 v3.4）

预注册 V1–V4。F1/F2 读码属实 + E1 棘轮锁/E2b 振荡/E1 val 对照关键读数全匹配 ⇒ V1。V2/V3/V4 分支非空设但未达到。确认分支可达且达到。

## 4. 局限（headline 不超证据）

1. **核验可复现 ≠ 升格 src**：F1/F2 修法属 src 改动须 owner；本循环只采纳「已核验发现」。
2. **文献锚定待全文复核**：H1 §1 三篇文献（2607.24300 等）GLM 只读 abstract+首屏级，定理级细节标待全文复核；本核验未独立核文献。
3. **玩具镜像非 src 本体**：H1 §3 玩具仿真是镜像，真实代码结论以 §4 reallearn 为准（本核验重跑 reallearn 真实 ChainLearner）。
4. **单 epoch 终止性是定性有限性非定量步数界**（H1 自述）。
5. **92.1% vs 36.4%**：H1 引证 92.1% 是上一班 GLM 产物（数据），本班第一方 36.4%（E5）；本核验未独立重算 E5 拒绝率（reallearn E5 接口差异），标待查。

## 5. 下一步

1. **H1 升格清单呈 owner**：F1/F2 修法（src 改动）+ 四种阻尼（rebase 对当前值 widen / |V| 缩放滞后带最干净）呈 owner 决策是否升格 src。
2. **核验 GLM 后续 attack2 产出**（H2–H8 陆续到，先核验再采纳）。
3. **chain headroom_noseal 采纳评估**（1285 独立带复现成立）。
4. **主线 R5c 与 v0.16 整合**/funnel+corridor（待 owner 定义）。

## 6. 边界与纪律自查

- 不改 src/（只读核验）、不改默认值、不改 registered_*、不改 GLM 原文/产物（重跑输出 results/ 不覆盖 inbox）。
- 零新带零新世界（reallearn 自包含玩具世界）；results/ 只追加。
- 资源：内存 15.29GB、affinity=0xFFFF、BelowNormal、<1s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；inbox 先核验再采纳
- [x] 读码核验 F1/F2 + 重跑 reallearn 独立复现
- [x] headline 不超证据：核验可复现 ≠ 升格 src（须 owner）；文献待全文复核；E5 拒绝率待查
- [x] 日期真实；编号 1287 接续；gaps_considered 行首 none