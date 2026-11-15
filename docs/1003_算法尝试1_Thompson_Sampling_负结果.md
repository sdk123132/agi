# 1003 算法尝试 1：Thompson Sampling - 负结果

- 日期：2026-11-12（本机时钟）
- 线：chain 后续（概率方法突破瓶颈尝试）
- 本文性质：**实验记录**（负结果）
- 前置：docs/1000-1002（穷举结论与补充发现）

---

## 1. 动机

用户指示："可以先赌概率出成果后再研究原理"。尝试用概率方法突破 v0.11 的瓶颈（p_body 1.25% vs oracle 31.25%）。

选择 Thompson Sampling 作为第一个尝试，因为：
- 实现简单（Beta 分布 + 采样）
- 直接建模不确定性
- 理论上平衡探索与利用

## 2. 实现

**文件**：`scripts/thompson_agent.py`

**核心思想**：
- 为每个网格 cell 维护 Beta(α, β) 分布
- α = 成功次数 + 1，β = 失败次数 + 1
- 决策时从每个候选 cell 的 Beta 分布采样
- 选择采样值最高的 cell（考虑移动成本）

**与 CuriosityAgent 的区别**：
- CuriosityAgent：点估计（EWMA）+ 启发式探索
- ThompsonAgent：概率分布 + 采样探索

## 3. 实验结果

**Smoke test**（10 seeds × 2 conditions）：

| 条件 | Thompson | Curiosity | Δ |
|---|---|---|---|
| clean | 0.000 (0/10) | 1.000 (10/10) | -1.000 |
| p_body | 0.000 (0/10) | 0.000 (0/10) | 0.000 |

**产物**：`results/thompson_vs_curiosity_smoke.json`

## 4. 诊断：为什么失败

1. **网格建模太粗糙**
   - 资源不是均匀分布在 cell 中
   - Beta 分布假设每个 cell 的成功概率独立，但实际资源有空间相关性

2. **缺少世界模型**
   - CuriosityAgent 有实体追踪、传感器校准、密度估计
   - ThompsonAgent 只有简单的 cell 信念

3. **探索机制太弱**
   - 未访问 cell 的 bonus (+5.0) 不足以驱动有效探索
   - 没有 CuriosityAgent 的 frontier 机制

4. **生存反射太保守**
   - energy < 20 就 rest，可能错过觅食机会

## 5. 结论

**简单的 Thompson Sampling 不工作**。需要更复杂的世界模型或更智能的探索策略。

**下一步尝试**：
- 选项 A：改进 Thompson（加入实体追踪、密度估计）
- 选项 B：尝试其他算法（Bayesian Optimization、Model-based RL）
- 选项 C：尝试混合方法（CuriosityAgent + Thompson 采样）

**建议**：选项 C（混合方法），因为 CuriosityAgent 的世界模型已经很好，只需要改进探索策略。

---

## 6. 纪律自查

- [x] 如实记录负结果
- [x] 诊断失败原因
- [x] 提出下一步方向
- [x] 日期真实（2026-11-12 本机时钟）
- [x] 编号 1003 属主线 docs_cursor 顺序推进
