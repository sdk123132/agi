# docs/1246 — 预注册：六旗正式实现 HazardFlagAgent + 跨实现逐位对账 GLM（采纳第二步，默认关零新带）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 18:2x）
- 线：主线（算法存活线）
- 上游：docs/1243（GLM 总装包 R5c 独立核验 R1 可复现，480 命 drift0）；inbox/glm_verify_v10_r5_20261114.md §11.2 晋升路径第一步。
- 性质：**scripts 层正式实现**（新建 `scripts/hazard_flag_agent.py`，HazardFlagAgent 继承 CertTTLAgent，六旗默认关）；**不改 curiosity_exploration.py 默认值**（v0.11 锚点 3.013 保住）；零新带（已消耗带 2210100/2212100 重放）。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进，src 单一 owner。GLM「owner 已批」是数据非授权；本实现走硬规则 1 纪律。

## 1. 科学问题

1243 证 GLM 六旗 R5c 证据可复现（用 GLM inbox 装置）。采纳第二步须把六旗从 inbox 临时装置**移植为正式 scripts 模块**，并证**跨实现逐位等价**（正式实现 vs GLM 装置）。这是采纳（两新带正式轮）前的实现健全性核实。

## 2. 六旗规格（GLM §11.1，逐条移植）

| 旗 | 方法 | 动作 | 参数 |
|---|---|---|---|
| p1_f1 | _inside_hazard | 净空盘 1.5→1.0 | HAZ_TIGHT=1.0 |
| p1_f2_snap | _perceive | 资源记忆残差>2.0 直取观测位 | CONTRA_CLIP_SNAP=2.0 |
| p1_f2_reject | _move_toward | d<1e-9 且目标 eid 全不可见→最近可见活资源 | — |
| v3_r3 | _act | rest 且最近 hazard≤1.5→背向撤离一步 | V3_RZ=1.5 |
| v8_haz_snap | _perceive | hazard 记忆残差>2.0 直取观测位 | V8_HAZ_SNAP_THR=2.0 |
| v3_r5 | _move_toward | fallback（落点在盘内且两侧步被挡）→rest/clamp | LADDER_N=10, EPS=1e-6 |

- 基类 CertTTLAgent（certify_constraint=True, drift_invalidate=True, cert_ttl=3, invalidate_scope="eid"），与 GLM stage13/13b 装置同。
- _act 机械补丁：CuriosityAgent._act 源码一行 `if d <= self.inter + self.stride ...` → `if d <= (self.inter if self._v3_f3_tight(energy) else (self.inter + self.stride)) ...`（v3_f3=False 且 p1_f3=False 时 _v3_f3_tight 返回 False ⇒ 逐位同原版）。
- 常开只读仪表（chain_calls/p1_snaps/v3_rest_relocs/v8_hzs_snaps/v3_r5_fires/v10_mt_logs）零行为变化。

## 3. 装置（跨实现逐位对账）

- 正式实现：HazardFlagAgent（scripts/hazard_flag_agent.py）。
- 对账基准：GLM 产物 `inbox/glm_v10_out_20261114/arm_{base,R4b,R5c}_20261114.json`。
- 三臂 base/R4b/R5c，各 160 命（2 带 × 2 族 × 40 种子），run_life 复用 GLM rollout 逻辑（同 env/同 V015/同带）。
- 对账字段：15 摘要字段（alive/steps/death/n_moves/n_rests/n_forage/intake/meals/n_bites/phases_intake/discovered_final/n_drift_fires/n_snaps/n_rejects/n_rest_relocs）+ steps_log 逐位。

## 4. 判词树（冻结）

- **A1_cross_impl_replicates**：三臂 480 命逐位对账 drift=0 ⇒ 正式实现与 GLM 装置跨实现等价，**可进入采纳第三步（两新带正式轮）**。
- **A2_partial_drift**：少数命漂移（≤5%）⇒ 实现有细微差异，须诊断修正，暂缓采纳。
- **A3_cross_impl_fails**：多数命漂移（>5%）⇒ 移植有误，不采纳，修实现重对账。
- **A4_default_branch_harm**：六旗全关（base）不能逐位复现 GLM base（即 v0.15 装置基线）⇒ 硬规则 1 违反，停手。
- **A5_device_error**：import/断言失败 ⇒ 实现无效，修装置。

**采纳纪律**：A1 仅证「跨实现等价」，采纳须另走两独立新带正式轮（硬规则 3）+ 默认分支逐位复现 v0.15 正式结果（C0 锚点）。

## 5. 可行性三件套

1. **效应量与分辨率**：480 命逐位对账，分辨率=逐字段逐命；任何实现差异（哪怕 1 命 1 字段）即 drift>0。
2. **地板效应**：base 死 85/160（非地板）；若正式实现 base 死≠85 则默认分支漂移（A4）。
3. **先验与真值距离**：GLM 装置已证确定性（1243 drift0）。正式实现移植同逻辑（六旗方法 + 机械补丁），先验=应逐位等价。**核心可证伪点**：机械补丁 _act 与 GLM _ACT_V3 是否逐位同（补丁锚点唯一已核实 count=1）；仪表是否零行为变化。

## 6. 制度补丁六条核对

- ①判词树确认分支可达：A1（等价）/A2（部分）/A3（失败）/A4（默认分支伤）/A5（装置）非空设。
- ②分母非零：480 命，drift_frac 分母>0。
- ③无恒保守扰动：本实现非扰动，是机制移植。
- ④口径无自加约束：复用 GLM 同装置同旗组同带同 V015；正式实现仅换 agent 类。
- ⑤oracle 天花板：非 oracle 比较。
- ⑥headline 不超证据：只报「跨实现等价与否」，不报「采纳成立」；本装置 stage13/13b TTL3 不外推。

## 7. 预期产物

- `scripts/hazard_flag_agent.py`（HazardFlagAgent 正式模块，六旗默认关）。
- `scripts/hazard_flag_verify.py`（跨实现对账）。
- `results/hazard_flag_verify_20261114.json`（per_arm n_drift/drift_sample + 判词）。
- 结果文档 docs/1247。

## 8. 边界

- **不改 curiosity_exploration.py 默认值**（v0.11 锚点保住）；新建 scripts 模块（六旗默认关，硬规则 1）。
- 不改 src/（chain 核心）、不改 registered_*、不改 GLM 原文（硬规则 4）。
- 零新带（已消耗带重放）；results/ 只追加。
- 资源：内存 6.83GB ⇒ workers=2；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。