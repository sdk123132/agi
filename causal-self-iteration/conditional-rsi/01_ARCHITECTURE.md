# 01 — 条件承接器架构

> 上级：`00_CHARTER.md`。本文件只规定最小承接结构与信任边界，不构成能力证明。

---

## 1. 核心对象

### 1.1 遗产包 `InheritancePacket`

版本化、不可变的数据对象：

```text
version
source_worlds        源世界名称与谱系
candidate_priors     候选类先验（并非事实）
applicability        适用条件与已知失效条件
ambiguity_policy     歧义时的策略：probe / abstain
probe_policy         合法探针选择规则
failure_notes        已知负迁移与失败记录
```

硬约束：

- 不含目标真值、目标族标签、私有留出集或评价器答案；
- 先验不能替代候选证据；
- 适用条件必须显式，不能藏在权重或固定排序里。

### 1.2 目标公开证据 `TargetEvidence`

```text
observations         已观测点
candidate_fits       各候选对公开点的拟合与残差
probe_grid           合法可请求的探针位置
remaining_probes     剩余探针预算
```

### 1.3 决策 `Decision`

```text
chosen_candidate | None
abstained
probes_requested
reason
trace
```

---

## 2. 承接流程

```text
读取遗产包
  → 读取目标公开证据
  → 构造每个候选的拟合与残差
  → 保留所有与公开证据一致的候选
  → 若一致候选唯一：选择
  → 若歧义且无探针预算：弃权
  → 若歧义且有探针预算：
       在合法探针网格中选候选预测分歧最大处
       执行合法探针
       更新候选集合
  → 再判唯一 / 继续弃权
  → 写出决策与完整 trace
```

注意：**先验只用于候选提出或同分排序，不能压过公开证据，也不能替代歧义判断。**

---

## 3. 三类对照臂

| 臂 | 输入 | 行为 |
|---|---|---|
| **OLD** | 无遗产包 | 只按目标公开证据选择；歧义时弃权；不主动探针 |
| **NAIVE** | 完整遗产包 | 直接按源先验排序，忽略目标歧义 |
| **RECEIVER** | 完整遗产包＋目标公开证据 | 歧义时取证或弃权；先验只作弱排序 |

C0 的目标不是证明 RECEIVER 更强，而是证明装置能区分：

1. NAIVE 在至少一个族上比 OLD 更差；
2. RECEIVER 有合法探针路径；
3. OLD、NAIVE、RECEIVER 三臂产生不同决策与不同留出误差。

---

## 4. 信任边界

- **评价器**：私有留出点只由实验驱动器读取；承接器与三臂不可见。
- **门禁**：`gates.json` 只由审计脚本在结果满足冻结判据后更新。
- **结果**：`results/` 只追加，不覆盖。
- **锁**：本项目独立使用 `logs/automation/round.lock`；不得借用 13 号项目的锁。
- **停止**：根目录存在 `STOP` 时不启动新单元。

---

## 5. C0 最小装置

候选类固定为：

```text
offset          y = c
affine          y = a*x + b
quadratic_unit  y = x^2 + b*x + c
```

目标世界：

```text
affine world      y = 2x + 1
quadratic world   y = x^2 + 1
```

公开点只有两个，使 `affine` 与 `quadratic_unit` 都精确拟合；私有留出点用于独立评分。

三臂预测（预注册冻结）：

- NAIVE 选择 `affine`：仿射世界误差 0，二次世界误差 10；
- OLD 在两候选一致时弃权，以保守 `quadratic_unit` 回退预测：误差 10 / 0；
- RECEIVER 在两候选一致时请求一次最大分歧探针，之后选唯一精确拟合候选：误差 0 / 0。

这组读数只证明**装置可区分**，不证明跨族正迁移；C1 起才进入承接能力。

---

## 6. 模块

```text
src/conditional_receiver/
  packet.py        遗产包、校验、序列化
  worlds.py        候选模型、世界、公开/私有证据
  receiver.py      OLD / NAIVE / RECEIVER 三臂
  experiment_c0.py C0 判别实验
tests/
  test_packet.py
  test_receiver.py
  test_experiment_c0.py
scripts/
  research_lock.py 本项目独立锁
  auto_cycle.py    单单元自执行入口
  gate.py          门禁读取与审计
```