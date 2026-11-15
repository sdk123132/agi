# docs/1261 — 结果：p_body 迁移跨实现 M1 可复现（800 命 G0 drift=0，净 −90 六带全负），采纳证据齐备待 owner regs_Z 门

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:1x；预注册 docs/1260 先落盘，判据一字未改）
- 线：主线（算法存活线）
- 判决词：**`M1_migration_replicates`**（base G0 drift=0 + R5c 聚合与六带逐带命中 GLM）
- 产物：`results/pbody_migration_verify_20261114.json`；脚本 `scripts/pbody_migration_verify.py`
- 授权：owner 本会话直接确认放权后推进；inbox 先核验再采纳（docs/1204 范式）；零新带。

## 1. 主结果（HazardFlagAgent plain 配置 vs GLM 迁移）

### base G0（vs 官方产物行，800 命 × 11 字段）
- **drift=0**（800/800 逐字段相等）⇒ plain 配置（certify_constraint=False）与官方产物逐位一致。

### R5c 聚合与六带

| 带 | base_dead | arm_dead | net（本循环） | net（GLM） | 命中 |
|---|---|---|---|---|---|
| confirm0 | 57 | 48 | −9 | −9 | ✓ |
| confirm3700000 | 54 | 46 | −8 | −8 | ✓ |
| confirm3800000 | 51 | 46 | −5 | −5 | ✓ |
| enum1026_s2 | 61 | 45 | −16 | −16 | ✓ |
| ds1030_4400000 | 166 | 136 | −30 | −30 | ✓ |
| ds1030_5000000 | 144 | 122 | −22 | −22 | ✓ |
| **合计** | **533** | **443** | **−90** | **−90** | ✓ |

- **hz_snap=0**（EZ3 兑现：静态世界无相位切换 ⇒ snap 无操作面）；guard fires=58（p_body 有 hazard，guard 有操作面）。
- aggregate_match=True，all_bands_negative=True ⇒ **M1**。

## 2. 核心结论：GLM 迁移主张完全可复现（跨实现）

**本循环 HazardFlagAgent（plain 配置）独立重放 p_body 800 命，base G0 drift=0、R5c 净 −90 六带全负与 GLM 逐带全同** ⇒ GLM 迁移证据可信，跨实现等价（主装置 1247 A1 + 迁移装置本轮 M1）。

**六旗 R5c 采纳证据链齐备**：
- 1243：GLM 本装置 R1 可复现（480 命 drift0）。
- 1247：正式实现跨实现 A1（主装置 480 命 drift0）。
- 1251：C0 三锚点 + 契约 C1（硬规则 1 前提）。
- 1253：两新带增益真实（净 −30/−24 CI 排 0）但 regs_Z=1 硬门 A4 VETOED。
- 1257：regs_Z 混沌固有 D1（非新 Z 通道，owner 放宽硬门有据）。
- **1261：p_body 迁移 M1 可复现（净 −90 六带全负，跨实现）**。

**唯一阻塞仍是 regs_Z=0 硬门**（1253）；1257 证 regs_Z 混沌固有 ⇒ owner 放宽硬门（≤R4x 混沌 regs_z）后 R5c 可采纳。**本循环不自主改判据**。

## 3. 判词树执行核对（制度补丁①）

预注册 M1–M4。g0_pass=True（drift0）+ agg_match=True + all_neg=True ⇒ M1。M2/M3/M4 分支非空设但未达到。确认分支可达且达到。

## 4. 局限（headline 不超证据）

1. **M1 是迁移可复现 ≠ 采纳成立**：采纳仍待 owner regs_Z 硬门决策（1253 A4）。
2. **p_body 静态世界**：hz_snap=0 是 EZ3 预期（无相位切换），不证 snap 在动态世界无效（主装置 1253 R4a Z5→0 证 snap 封 Z 通道）。
3. **迁移不检验 Z 控管**：p_body base Z=0（GLM §8），Z 控管检验只在主装置有效。
4. **跨实现等价是聚合 + G0**：base 逐命 G0，R5c 聚合逐带（未逐命对账 R5c，但聚合六带全同强证据）。

## 5. 下一步

1. **owner 决策 regs_Z 硬门**（最高价值，待 owner）：证据链齐备（1243/1247/1251/1253/1257/1261），放宽 regs_Z 门后 R5c 可采纳为推荐旗组。
2. **若维持 regs_Z=0 硬门**：R5c 不采纳；六旗方向证据完整但硬门阻塞，可考虑其他采纳路径或接受现状。
3. **chain 线补推进**：max_width 中间值扫描（1259）/细化 bin 采纳权衡。
4. **信息失败预算路由**（1215 的 461/533）/funnel 价值上界。

## 6. 边界与纪律自查

- HazardFlagAgent 加 certify_constraint 参数默认 True（主装置行为不变，1247/1251 保持）；不改 curiosity_exploration 默认值、不改 src/、不改 registered_*。
- 零新带（p_body 官方种子）；results/ 只追加。
- 资源：内存 16.61GB（workers=4）、affinity=0xFFFF、BelowNormal、34.4s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；smoke 先行后全量
- [x] inbox 先核验再采纳；跨实现独立重放
- [x] headline 不超证据：M1 迁移可复现 ≠ 采纳成立；待 owner regs_Z 门
- [x] 日期真实；编号 1261 接续；gaps_considered 行首 none