# docs/1222 — 预注册：S 协议相位切换零火测试（v0.16 相位边界 transient，补全静态零火证据链）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 15:1x；落盘前已验 `docs/1222_*` 唯一，游标 1221）
- 线：主线（算法存活线）
- 性质：**scripts 层验证实验**。KBTriggerAgent 既有 scripts 类，src/ 不改；不改基线、不改默认值、**零新带**（复用已消耗带 5400000 种子）。
- 授权：owner 本会话直接确认放权生效；本验证 scripts 层本就在既有授权内。
- 前置：docs/1219（T 协议固定单世界 v0.16 零火≡v0.15，120 命逐位）、1212（注册带扰动伤带）、1077 §6（静态零火声明）。
- 装置：`scripts/v016_s_protocol_verify.py`（新建）；产物 `results/v016_s_protocol_verify_20261114.json`。

## 1. 问题（补全静态零火证据链）

**读码厘清 S/T 协议（命名反直觉，不假设）**：
- **T 协议**：`pseed_for = lambda p: phase_seed(seed, 0, ...)` ⇒ 全程同一世界（phase 0），**不切换** ⇒ 真静态。1219 已测：v0.16 零火≡v0.15。
- **S 协议**：`pseed_for = lambda p: phase_seed(seed, p, ...)` ⇒ 每相位（步 100/200）**换新布局** ⇒ 世界内静态（资源不移动）但**跨相位资源位置变**。

**1219 测的是 T 协议（真静态），S 协议（相位切换）尚未测 v0.16 零火**。相位边界资源位置突变 ⇒ agent 旧锚点（旧布局）与新观测不符 ⇒ 可能产生 transient miss/contra ⇒ 触发器 firing。**本轮测 S 协议相位边界是否有火**，补全静态零火证据链。

## 2. 装置（事前写死）

- **S 协议**：复用 kb1052_device.run_life 的 S 协议逻辑（每相位 switch_phase 到新布局），fam ∈ {source, same_density}，band=5400000（已消耗），stride=200（STATIC_STRIDE），N=60 种子。
- **两臂**：v015（CuriosityAgent **V015）/ v016（KBTriggerAgent miss3w100|multi2, k_b=3, **V015）。
- 每命记：alive/steps/meals/energy_end + **n_fire**（len(_trig_ledger)）+ **fire_steps**（firing 发生的步号，用于判断是否集中在相位边界 100/200 附近）+ per-step 轨迹。
- workers ≤ 4（内存 9.56GB）；按 `(arm, fam, seed)` 排序归约；affinity=0xFFFF、BelowNormal。

## 3. 判据（先写死，执行前落盘；完全划分）

### 3.1 装置自检（硬门）

- **A1（S 协议切换确认）**：每命 switches 数 = 2（步 100/200 各切换一次），且相位 1/2 世界布局 ≠ 相位 0（资源位置变）。若未切换 ⇒ 装置错误（退化成 T 协议），停手。
- **A2（非全零）**：v015 有死亡命（alive<60/族）。

### 3.2 相位边界零火判据（每族各自算）

令 `fires` = v016 总 firing；`boundary_fires` = firing 步号在 [95,105]∪[195,205]（相位边界±5）的数量；`equiv` = v016 vs v015 逐位一致命数。

- **V1「S 协议零火不伤」**：fires == 0 **且** equiv == 全部 ⇒ S 协议相位切换也无火，v0.16≡v0.15，静态零火证据链补全（T+S 均零火）。
- **V2「相位边界有火」**：fires > 0 **且** boundary_fires / fires ≥ 0.5 ⇒ firing 集中在相位边界 ⇒ 相位切换 transient miss 触发，v0.16 在 S 协议不≡v0.15。**静态零火须限定为 T 协议（真静态），S 协议相位边界有火**。
- **V3「非边界有火」**：fires > 0 **且** boundary_fires / fires < 0.5 ⇒ firing 不在相位边界（世界内 miss，如觅食耗尽）⇒ 须查 firing 类型。
- **V4「地板/装置失败」**：A1/A2 不过 ⇒ 不出结论。

**完全划分**：A 门过 ⇒ 按 fires/boundary_fires 落 V1/V2/V3；A 门不过 ⇒ V4。确认分支可达。

## 4. 可行性三件套 + 制度补丁六条自查

- **效应量与分辨率**：等价性 + firing 计数验证，分辨率=精确判定。n=60×2 族×2 臂。
- **地板效应**：A2（v015 有死亡）硬门 + V4。S 协议相位切换 v015 存活非饱和。
- **先验与真值距离**：零拟合；触发器既有规则；逐位比对同种子同世界。

**制度补丁六条**：
1. **确认分支可达**：V1/V2/V3 按 firing 分布可达，V4 兜底。✓
2. **分母非零**：boundary_fires/fires 分母 fires>0（V2/V3 分支）；equiv 分母 60>0。✓
3. **变异集无恒保守扰动**：v016 vs v015 真实配置差异。✓
4. **口径无自加约束**：逐位比对同口径。✓
5. **oracle 天花板先核被支配**：无 oracle 判据，不适用。✓
6. **headline 不超证据**：S 协议有火 ≠ v0.16 无用（漂移收益三带独立）；静态零火若仅 T 协议须明确限定；本轮不采纳。✓

## 5. 边界

- **不改 src/**、不改基线、不改默认值、不动 v0.11/v0.14/v0.15。
- **不改** docs/1219/1212/1077 原文（硬规则 4）。
- **零新带**：复用已消耗带 5400000 种子。
- **本轮不执行采纳**：只验 S 协议零火。
- 资源：内存 9.56GB（workers=4）、affinity=0xFFFF、BelowNormal；外部进程未碰。