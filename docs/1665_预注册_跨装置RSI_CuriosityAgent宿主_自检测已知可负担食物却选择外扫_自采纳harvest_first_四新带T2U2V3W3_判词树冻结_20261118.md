gaps_considered: 考虑过的替代方案——(a)宿主用 v0.11 锚点、爬完 mp/cells/hf 三级：拒绝，mp 的缺陷签名（定价双重计数）无法用本体感量诚实定义（要重推内部定价公式＝把修复抄进检测器，循环）；单修复（hf）签名干净且认证证据最硬（五带全正）。(b)把 v0.16 的 KBTrigger 拉进库：拒绝，KBTriggerAgent 是另一 agent 类（包装器），本轮宿主限定 CuriosityAgent，KB 触发器留待后续件。(c)检测器直接读 census 计数器：拒绝，census 是内部仪表不是决策量，签名必须由本体感量（账本+所选动作+朝向）重构。(d)用 1646 的 AlgGoEat 式「低能量直奔」做修复：拒绝，1647 已否证（−19/−15 灾难），且那是对 v0.16 的替代不是对 v0.14 的增量。

> **编号**：1665（docs_cursor 现为 1664）。
> **授权**：D-2026-11-18-01②(a)（跨装置泛化）。
> **性质**：预注册＋实现（scripts 层，与宿主装置同层）。**先落盘再跑**。

# 1665 — 预注册：跨装置 RSI——CuriosityAgent 宿主自检测「已知可负担食物却外扫」自采纳 harvest_first（v0.14→v0.15 闭环），四新带 T2/U2/V3/W3

- 日期：2026-11-18（真实本机日期）
- 前序：1648–1657（MechAgent 装置 RSI 三件）、1655（p_body 剩余缺口＝信息获取效率）、1647（简单替代均负——本件不是替代，是对认证配置的增量自采纳）。

## 一、目的操作化

RSI 闭环结构（自检测→认证库→因果门→自采纳→存活改善）在 MechAgent 装置已三件成立；本件回答「结构能否跨装置」：宿主换 CuriosityAgent（p_body 装置主线 agent）。

- **宿主＝v0.14 认证配置**：`CuriosityAgent(cfg, plan=True, marginal_pricing=True, frontier_pick="cells", sweep_cutoff=0.95, deep_sweep=False, harvest_first=False)`。
- **认证库**：`CERTIFIED_FIXES_C = {"harvest_first"}`（v0.15 五带认证 docs/1022/1023：对 v0.14 五带差全正）。
- **缺陷签名 D-hf（本体感，冻结定义）**：**「我的账本里有可负担的已知未耗尽食物，而我却选择了朝别处移动」**——判定式：①存在已知未耗尽资源满足 `min(rem, meal) − ceil(d/stride_plan)×step_cost > 0`（d＝本位到资源距离，全部 agent 自有账本量）；②本步所选动作为 MOVE 且其方向与到最近此类食物向量的夹角余弦 ≤ 0.5（非采收朝向）。K=1（与 v0.15 修复语义一致：v0.15 就是「有链可选就不外扫」；签名客观无噪声，无需等待）。
- **因果门**：签名触发 ∧ 修复在库 ⇒ `self.harvest_first = True` ＋ journal（step/fix/reason）。**不读世界真值**。

## 二、闭环等价结构（预先声明）

oracle 臂＝宿主＋harvest_first=True 外部开启＝**v0.15 配置**（certified）。RSI-c 自采纳后行为＝v0.15-with-delayed-hf（采纳时点后逐位同 oracle）⇒ 门判「自采纳 ≥0.8×外部采纳」衡量的是**闭环时序代价**。另注（docs/1027 S2）：hf=True 下 plan 轴无行为出口 ⇒ 配置等价于 mp+cells+hf。

## 三、实验（两族 × 两带 × 三臂 × 80 命）

| 族 | 带 | 种子 |
|---|---|---|
| p_body | T2 / U2 | 8400000–8400079 / 8450000–8450079 |
| clean | V3 / W3 | 8500000–8500079 / 8550000–8550079 |

臂：base_v014（宿主）／**RSI-c**（rsi_c_enabled=True）／oracle_v015（外部 hf=True）。HORIZON=300。
**带分配三查**：auto-state 零命中／results 文件名零命中／results 内容 token 边界扫描（进行中，开跑前必须完成并记录）。

## 四、判据（冻结）

主判据（两族各自两带全部）：RSI-c 存活 ≥10/80 ∧ meals>0 ∧ RSI-c ≥ 0.8×oracle_v015 存活。
辅助读数（如实报）：自采纳时点分布（首触 step）；base_v014 地板；oracle-v015 对 base 的净增益（复核 v0.15 认证方向）。

## 五、判词树（冻结）

```
S1_prereg_violation   预注册未先落盘 / 带三查未过即跑
S1_no_self_trigger    自采纳 0 次 ⇒ 签名在本装置不出现，诊断
S1_cross_fail         触发但任一族不达门 ⇒ 闭环结构跨装置失败，如实分层
S1_cross_closed       两族达门 ⇒ RSI 闭环结构跨装置成立（MechAgent→CuriosityAgent）
```

## 六、可行性三件套
1. 效应量：oracle_v015 对 base_v014 的增益＝v0.15 认证增益本身（五带全正）；RSI-c 预期 ≈oracle（时序代价小）。
2. 地板：p_body 上 base_v014 存活低（1027 stage2 v0.15 p_body 19–29/80 量级）；若 RSI-c/base 全 0 先查装置。
3. 先验与真值距离：签名只用 agent 账本＋所选动作＋朝向；库不含真值读取（契约 grep 锁）。

## 七、诚实边界
实现为 scripts 层子类（宿主同层，1646 AlgExploit 先例），rsi_c_enabled 默认关 ⇒ 逐位＝宿主；不外推 MechAgent 族（反向迁移不在本件）；KBTrigger(v0.16) 不在库；若 S1_cross_closed，「跨装置」声明限定为 MechAgent＋CuriosityAgent 两装置。

## 八、冒烟披露（2026-11-18 08:3x，正式跑带之前）

- **默认关逐位**：4 种子 × 50 步动作流 SAME（rsi_c_enabled=False ≡ 宿主）。
- **检测器**：四种子全部早期触发（step 10–15），journal 结构完整。
- **臂读数**：clean 2 种子 base/RSI-c/oracle 全存活；p_body 2 种子三臂全 0——与 v0.15 p_body 存活率（1027 stage2 19–29/80）一致（2 种子全死概率 ~56%，非装置异常信号）。
