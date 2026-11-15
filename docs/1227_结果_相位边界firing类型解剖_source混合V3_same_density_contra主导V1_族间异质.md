# docs/1227 — 结果：相位边界 firing 类型解剖（source 混合 V3 / same_density contra 主导 V1，族间异质）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 15:4x；预注册 docs/1226 先落盘，判据一字未改）
- 线：主线（算法存活线）
- 判决词：**source `V3_mixed` / same_density `V1_contra_dominant_transient`**（族间异质，overall mixed_or_other）
- 产物：`results/v016_fire_dissect_20261114.json`；脚本 `scripts/v016_fire_dissect.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层离线诊断（src/ 未改），零新带（复用 5404500）。

## 1. 主结果（firing 类型分类）

| 族 | 总 firing | A-only（miss） | B-only（contra） | both | B_frac | 边界 B_frac | ev hard/chase/contra | verdict |
|---|---|---|---|---|---|---|---|---|
| **source** | 65 | 34 | 27 | 4 | **0.477** | 0.439 | 8/119/142 | **V3 混合** |
| **same_density** | 73 | 21 | 50 | 2 | **0.712** | **0.75** | 12/86/189 | **V1 contra 主导** |

（B_frac = (B-only+both)/总 firing = contra 参与占比；边界 B_frac = 步 100/200±5 firing 中 contra 参与占比。）

## 2. 核心发现：族间异质

- **same_density：contra 主导（V1）**——B_frac=0.712≥0.7、边界 B_frac=0.75≥0.7 ⇒ 相位边界 firing 主要由 **contra（重观测旧 eid 残差>CONTRA_CLIP，资源位置突变）** 驱动。**确认 transient 机制**：相位切换资源位置变 ⇒ 重观测发现残差 ⇒ signal B 累积 ⇒ firing。
- **source：混合（V3）**——B_frac=0.477（0.3–0.7 之间）⇒ miss 与 contra 混合。A-only=34（miss 主导的 firing）占多数，contra 参与 47.7%。**source 的相位边界 firing 不纯由 contra 驱动**，miss（chase_miss 119 事件）也贡献显著。

## 3. 机制解读

**事件流读数**：
- contra 事件：source 142 / same_density 189（same_density 更多 ⇒ 资源位置突变重观测更频繁）。
- chase_miss 事件：source 119 / same_density 86（source 更多 ⇒ source 布局移动时 agent 追旧资源 miss 更多）。
- hard_miss 事件：source 8 / same_density 12（都少 ⇒ 觅食耗尽不是主因）。

**族间差异根源**：source（3  patch 聚簇）与 same_density（5 patch 同密度）布局结构不同 ⇒ 相位切换时资源位置变化模式不同 ⇒ source 的 agent 更多 chase_miss（追旧资源），same_density 更多 contra（重观测残差）。**firing 机制族间异质，不可池化为单一结论**。

## 4. 对 1223 的深化

1223 证 S 协议相位边界有火（63–71%），本轮深化：
- **same_density 的边界 firing 确由 contra（transient）主导**（V1）——相位切换资源位置突变是主因。
- **source 的边界 firing 是混合**（V3）——contra + chase_miss 共同驱动，非纯 transient。
- **静态零火（1219 T 协议）与相位边界有火（1223 S 协议）的机制差异**：T 协议无资源位置变化 ⇒ 无 contra/chase_miss ⇒ 零火；S 协议相位切换 ⇒ contra（same_density 主导）+ chase_miss（source 显著）⇒ 有火。

## 5. 判词树执行核对（制度补丁①）

预注册 V1/V2/V3/V4。source B_frac=0.477 ⇒ V3；same_density B_frac=0.712 且边界 0.75 ⇒ V1。确认分支可达且达到。**overall mixed_or_other（族间异质）**——如实记，不池化掩盖（硬规则：族间异质须显式披露）。

## 6. 局限（headline 不超证据）

1. **族间异质**：source V3 / same_density V1，不可写「相位边界 firing 一律 contra 主导」。
2. **本装置内**：限 sparse_8/same_density S 协议 + 5404500 带。
3. **事件记录是 thin subclass**：RecordingAgent 复算 hard/chase/contra 事件流，与触发器原生逻辑一致（读码核对），但非触发器内部直接导出（_trig_events 在 firing 时清空，无法事后回溯每次 firing 的精确事件构成，故用 a_satisfied/b_satisfied 分类）。
4. **零新带**：复用已消耗带，机制诊断非统计确立。

## 7. 下一步

1. **v0.16 采纳预注册**：firing 机制已厘清（T 零火/S 相位边界 contra+chase/扰动带），采纳须事前定哪些 firing 可接受 + 两限定 + 硬规则 1。
2. **epoch 驱动作废对照**（chain T4 Ring1）：contra 主导的 transient（same_density）正是 epoch 切换信号 ⇒ epoch 驱动作废可能比 TTL 更及时处理（不依赖重观测残差累积）。
3. **source chase_miss 机制**：source 的 chase_miss 显著（119），可进一步解剖 agent 追旧资源行为。

## 8. 边界与纪律自查

- **不改 src/**（RecordingAgent 是 scripts 层 thin subclass，触发器逻辑未改）、不改基线、不改默认值。
- **不改** docs/1223/1219/1226 原文（硬规则 4）。
- **零新带**：复用 5404500。
- 资源：内存 10.15GB（workers=4）、affinity=0xFFFF、BelowNormal、1.5s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；族间异质如实记（不池化）
- [x] headline 不超证据：族间异质；本装置内；事件记录是复算非内部导出
- [x] 日期真实；编号 1227 接续；gaps_considered 行首 none