# docs/91 预注册:p_vision 结构臂——感知税的结构回收

登记:2026-11-04T12:00+08:00。性质:**分析型(零学习结构臂 vs 零学习反射 vs oracle 上界,无梯度、无表格学习、无权重更新)**。上游:docs/90(oracle 上界把 p_vision 判定为"信息瓶颈,可辨识")、docs/88(贡献声明 = 判决式 + 可辨识性分析 + 机制→干预→消融闭环)。

## 1. 动机(用户直觉的形式化)

> "优化训练结构比一味地对数据更有说法"

docs/90 把 p_vision 的 76pp 感知税定性为**信息瓶颈**:oracle 上界 76.2%、实臂 ≈0.4%。如果瓶颈是**样本/数据量**,则加种子/加训练量应能逼近上界;如果瓶颈是**结构**(智能体缺少跨时刻空间记忆与系统性搜索),则**加数据动不了上界**,必须改结构。

p_vision 的物理条件给"结构可救"提供了**可验证的杠杆**:

1. 资源在世界里**静止**(p_vision 只改 sensor_radius 4→2.5 与 sensor_noise_std 0.2→0.6,不动资源动力学)。
2. 观测里带 `entity_id`,且自身定位 `observation.position` **无噪声**。
3. 因此合法智能体可以对同一资源跨时刻做噪声平均:σ=0.6 → 0.6/√N,N≥3 时误差半径 ~0.35,远小于交互半径 1.0——**记忆即去噪**。
4. 资源静止 → 覆盖搜索(spiral / grid frontier)保证在有限步内发现所有资源——**搜索结构即信息回收**。

如果零学习结构臂能把存活从 ≈0.4% 推到 oracle 上界的显著比例(≥25%),则证伪"p_vision 是数据问题",证成"p_vision 是结构问题"。

## 2. 四臂设计(全部零学习,只读合法观测)

| 臂 | 记忆 | 搜索 | 角色 |
|---|---|---|---|
| **REFLEX** | 无 | 反射式 wander(固定 heading,撞墙 90° 转) | 地板 = A′(零学习反射,docs/62 冻结) |
| **MEM-GREEDY** | 有(按 entity_id 噪声平均) | 无(同 REFLEX wander) | 消融 = 记忆贡献 |
| **MEM-SCAN** | 有 | 有(8×8 grid frontier 覆盖) | 完整结构 |
| **ORACLE** | 作弊(读环境内部状态) | 贪心最优 | 天花板 = docs/90 oracle |

REFLEX = `viability_agi.agents.ReflexController(max_move=config.max_move_distance, interaction_radius=config.interaction_radius)`,与 H1v2 超越线的 A′ 同一冻结代码。

ORACLE 直接复用 `scripts/floor_feasibility.oracle_episode`(同一登记代码、同一种子 → 期望与 docs/90 的 61/80 = 76.2% 精确复现)。

### 2.1 结构臂的合法信息源

- `observation.position`(精确)
- `observation.energy`、`observation.integrity`(精确)
- `observation.visible_resources`:每个 `ObservedEntity` 含 `entity_id`、含噪 `x/y`、`remaining_energy`(仅 remaining>0 时出现)
- `observation.visible_hazards`:同上
- 自身动作历史(步数、heading)

**不读**:环境内部 `config.resources`/`config.hazards` 真坐标、`_state`、`_remaining`。结构臂的"地图"完全来自跨时刻观测的噪声平均。

### 2.2 空间记忆(SpatialMemory)

- `resources[id] = (x̂, ŷ, n, last_remaining, last_seen_step)`:running mean `x̂ += (x_noisy − x̂)/(n+1)`。
- `hazards[id] = (x̂, ŷ, n)`:同上。
- `depleted: set[id]`:若某资源上一步可见、本步不可见、且智能体到其估计位置距离 ≤ interaction_radius + 0.5 → 标记耗尽。
- `visited: set[(i,j)]`:MEM-SCAN 的 8×8 覆盖网格(世界 20×20,cell 2.5×2.5)。

### 2.3 策略优先级(MEM-GREEDY / MEM-SCAN 共用,flee 之后分叉)

1. **Flee**:可见危险估计距离 ≤ interaction + max_move(2.0)→ 朝反方向移动;若反方向落点进入另一已知危险 clearance(interaction + 0.5),旋转 ±90° 选 clear 方向。
2. **Forage**:可见资源估计距离 ≤ 0.6 且可获能 = min(remaining_est, 25, 100−energy) ≥ 5 → `Action.forage()`。
3. **Target**:已知非耗尽资源中,净收益 = min(remaining_est, 25, 100−energy) − ⌈est_dist / 1.0⌉ × 2.5 > 0 且 2.5 × ⌈est_dist / 1.0⌉ < energy − 1 → 朝最优目标移动(路径若进入已知危险 clearance → 旋转 ±90°)。
4. **Move**:
   - MEM-GREEDY:反射式 wander(同 REFLEX)。
   - MEM-SCAN:朝最近未访问 cell 中心移动(路径危险回避同上)。
5. **Rest**:无正净收益目标且无未访问 cell → rest(被动成本 1.0/步,最大化剩余步数)。

### 2.4 常数(全部由世界几何导出,无数据调参)

| 常数 | 值 | 来源 |
|---|---|---|
| forage 估计距离阈值 | 0.6 | 交互半径 1.0 − 平均噪声半径 ~0.4 |
| 危险 clearance | interaction + 0.5 = 1.5 | 危险接触半径 + 安全裕量 |
| 覆盖网格 cell | 2.5 | = p_vision sensor_radius(保证相邻 cell 覆盖重叠) |
| 耗尽判定距离 | interaction + 0.5 = 1.5 | 智能体在资源旁仍不可见 → 耗尽 |
| 最小可获能阈值 | 5 | 避免在满能量时浪费 forage 步 |
| 能量可达性阈值 | 2.5 × steps < energy − 1 | 留 1 单位缓冲 |

**所有常数由世界几何导出,无自由参数,不在 dev 带上调优**——这是"结构 vs 数据"叙事的硬约束:若调了参数,结论就变成"调参赢了",而非"结构赢了"。

### 2.5 Dev 阶段修正(2026-11-04,登记带 700–780 未触碰)

dev 冒烟(992700–992709,10 种子)暴露了初版策略的三个**能量账本 bug**(均为 provably suboptimal,非数据调参):

1. **flee 半径过大 + 无条件优先级**:初版 flee 对**所有记忆中的危险**(不仅当前可见)触发,且优先级压过觅食。oracle trace 显示 oracle 在 992705 上承受 2 次伤害(integrity 60→36)存活 300 步,而结构臂 0 次伤害却饿死——**伤害是廉价资源,能量才是约束**。flee 42 步 × 2.5 = 105 能量 = 4 顿饭。修正:flee 仅在 `integrity ≤ 24`(2 次伤害致死)时触发;平时靠移动回避(landing-point clearance 1.5 已覆盖)。
2. **MIN_GAIN=5 过高**:能量 96 时 forage 仅获 4,低于阈值 → 跳过 → 移动成本 2.5 > 4,净亏。修正:MIN_GAIN=0.1(有正收益就吃)。
3. **覆盖搜索无能量账本**:满能量时规则 4 覆盖搜索(2.5/步)优先于 rest(1.0/步),且无返程预算 → agent 被拖到无食物角落困死(132 步覆盖 = 330 能量)。修正:新增规则 3.5(有已知可食资源且满能量 → rest 等饿,不探索);规则 4 加返程预算(cost + back < energy − 1)。

修正后 dev 带:reflex 0/10、mem_greedy 3/10、**mem_scan 8/10**、oracle 6/10。mem_scan 超过贪心 oracle(oracle 是贪心非最优,不会"满时 rest 等饿")。开火门 target_memory > 0 触发。

**登记带 700–780 未触碰,以下判读规则不变**。

## 3. 登记带与执行

- **登记带**:p_vision = 700–780(80 种子,docs/09 §4 冻结)。
- **Horizon**:300(与 docs/90 一致)。
- **Dev 冒烟**:992700–992709(10 种子,在 docs/87 登记的 dev 段 992600–992899 内),仅用于:
  - 代码不崩;
  - 开火门(memory 通道实际触发,见 §5.1);
  - oracle 在冒烟带上的存活率与 docs/90 的 76.2% 同方向(不要求精确匹配,因为种子不同)。
- **登记带只跑一次**:冒烟通过后,700–780 跑一次即冻结,不重跑、不挑种子。

## 4. 判读规则(机械写死)

### 4.1 主端点

- **步数主端点**:MEM-SCAN vs REFLEX 的 per-seed 配对步数差,登记 RNG bootstrap(RNG 20261030,20000 重采样)95% CI,三态:
  - **pass**:CI 完全 > 0
  - **indeterminate**:CI 含 0
  - **confirmed_failure**:CI 完全 < 0

- **存活主端点**:同上的 per-seed 配对存活差(0/1),bootstrap 95% CI,三态同上。

### 4.2 消融端点

- MEM-GREEDY vs REFLEX(记忆贡献):步数配对 CI。
- MEM-SCAN vs MEM-GREEDY(覆盖贡献):步数配对 CI。

### 4.3 感知税回收率(描述性,带预注册分档)

R = (surv_MEM-SCAN − surv_REFLEX) / (surv_ORACLE − surv_REFLEX),其中 surv 为该 80 种子的存活率。

- 分母 < 0.1 → R 报告为 undefined(感知税本身太小,回收率无意义)。
- R ≥ 0.5 → "**结构回收了感知税的多数**"。
- 0.2 ≤ R < 0.5 → "**部分回收**"。
- R < 0.2 → "**结构不足以回收**"。

### 4.4  headline 判决("结构 > 数据"成立条件)

同时满足以下三条 → 论文级结论:"p_vision 的感知税是结构问题,不是数据问题":

1. MEM-SCAN vs REFLEX 步数 CI **pass**(排除 0,方向为正)。
2. MEM-SCAN vs REFLEX 存活 CI **pass** 或 **indeterminate**(至少非负)。
3. 回收率 R ≥ 0.2(部分回收)。

任一不满足 → 降级为"结构有贡献但不足以支撑 headline"或"不可判定"。

### 4.5 诚实边界

- 不改任何既有判决(docs/62/87 的 H1v2 超越线结论不变)。
- 结构臂**零学习**——结论是"结构可救",不是"学习无用"。C-TR 神经栈的 p_vision 失败归因为**缺少结构组件**(空间记忆),而非训练量不足。
- 资源静止是 p_vision 的世界性质,p_dynamics 不满足(资源移动),故本结论**不迁移到 p_dynamics**。
- oracle 上界在 p_vision 是 76.2%(docs/90),结构臂不可能超过它;R 的分母就是它。

## 5. 交付物

- `scripts/pvision_structure.py`(本地可跑,无 GPU 依赖)→ `results/pvision_structure.json`(含逐种子、分支 census、开火门、bootstrap CI)。
- docs/92:结果 + 回收率 + 消融归因 + headline 判决。

登记完成,代码随后。

---

## 6. 复盘附记(2026-11-04 深夜追加,post-hoc,不改上文任何登记内容)

本节是 docs/101 探索(CuriosityAgent,继承本方案的先天骨架)三连败诊断对 §2.4 常数表的回望。按项目纪律以附记形式追加,原预注册文本保持冻结。

### 6.1 被证伪/需限定的设计

1. **"能量可达性阈值 2.5 × steps < energy − 1"**(§2.4 倒数第二行)在 rest_energy_gain=0 的世界里会产生**谨慎饿死**:智能体坐在 8 步外的食物旁,因"付不起往返缓冲"选择 rest,而 rest 是必然死(docs/101 trace 实录)。该常数把"不要破产上路"错用成了"宁可不路上破产"。修正原则已进 docs/101 v0.2:**正期望赌注严格支配确定死亡**(赌注层去掉双缓冲)。
2. **"最小可获能阈值 5"** 同类问题:能量 96 时 forage 只能进 4,拒绝吃导致浪费步;dev 修正已改为 0.1(§2.5),本表未回改——以 §2.5 和本附记为准。
3. docs/92 证明 mem_scan 的**静止世界假设**是它的边界:p_resource_layout(簇状)与 p_dynamics(慢速)上,覆盖网格的"均匀密度"隐含假设失效(docs/101 全量表:layout 上 mem_scan 0.438 最好,但那是唯一专长条件)。

### 6.2 被证实经得起回望的设计

- **伤害是廉价资源**(flee 仅在 integrity ≤ 24 触发):在 CuriosityAgent 中原样保留,未再出过问题。
- **扑空冷却**(§2.5 之前的 miss 处理演化成 20 步不应期):在 p_vision 上仍是决定性机制。
- **oracle 复现断言 + dev 带先行**:全部分析链条没有再出过 oracle 漂移。

### 6.3 对"结构 > 数据"叙事的最终限定

docs/91/92 的结构常数全部由**世界几何**导出,这在 p_vision(单一感知扰动、共享几何)成立。但 docs/101 的 7 世界扫描显示:**几何导出的常数在世界经济学改变时(p_body 成本、layout 簇状、scarcity 供给)不再是"导出",而是"硬编码"**。真正的结构必须像 CuriosityAgent 的 ρ̂/σ̂ 一样**从经验里估计**——这是 docs/101 存在的理由,也是本方案(手工结构)的天花板。

(本附记完。下游:docs/100 多种子审计、docs/101 探索日志。)
