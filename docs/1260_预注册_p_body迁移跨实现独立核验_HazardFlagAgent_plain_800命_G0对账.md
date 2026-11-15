# docs/1260 — 预注册：p_body 迁移跨实现独立核验（HazardFlagAgent plain，800 命，G0 对账）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:0x）
- 线：主线（算法存活线）
- 上游：inbox/glm_verify_v10_r5（GLM 迁移 R5c 净 −90 六带全负）；docs/1247（HazardFlagAgent 跨实现 A1，主装置）
- 性质：scripts 层独立核验（HazardFlagAgent plain 配置重放 p_body 800 命），零新带（p_body 官方种子）。
- 授权：owner 本会话直接确认放权（D-2026-11-14-01）后推进；inbox 先核验再采纳（docs/1204 范式）。

## 1. 科学问题

GLM 迁移主张 R5c 在 p_body 六带 800 命净 −90（base 533→443）、六带全负、hz_snap=0（EZ3）。1247 已证主装置跨实现 A1，但**迁移装置（plain CuriosityAgent，无 TTL/无相位）未独立核验**。本轮用本循环 HazardFlagAgent（certify_constraint=False plain 配置）独立重放，核验 GLM 迁移主张。

## 2. 装置（跨实现）

- **本循环实现**：HazardFlagAgent（scripts/hazard_flag_agent.py），加 certify_constraint 参数（默认 True 保持主装置；迁移传 False ⇒ 纯 CuriosityAgent 路径）+ V015_PLAIN（plan/marginal_pricing/frontier_pick=cells/sweep_cutoff=0.95/deep_sweep=False/harvest_first=True）。
- **装置**：perturbed_world("p_body", seed) + ViabilityEnv，HORIZON 步静态世界（无相位切换）。
- **种子**：800（confirm0 900–979 / confirm3700000 3700900–3700979 / confirm3800000 3800900–3800979 / enum1026_s2 4300700–4300779 / ds1030_4400000 4400900–4401139 / ds1030_5000000 5000900–5001139）。
- **两臂**：base（全关）/ R5c（六旗 rest）。
- **对账**：
  - base G0：本循环 base vs 官方产物行（product_row，FIELDS 11 字段逐位）。
  - R5c 聚合：本循环 R5c dead/net/六带 net vs GLM migration_pbody_v10 聚合（dead 443/net −90/六带 −9/−8/−5/−16/−30/−22）。

## 3. 判词树（冻结）

- **M1_migration_replicates**：base G0 drift=0 且 R5c 聚合 dead/net 与 GLM 一致（dead 443/net −90）且六带全负 ⇒ GLM 迁移可复现，采纳迁移证据。
- **M2_partial_drift**：base G0 过但 R5c 聚合偏差（dead/net 不一致）⇒ 跨实现迁移差异，须诊断。
- **M3_g0_fail**：base G0 drift>0 ⇒ plain 实现与官方产物不符，迁移核验无效。
- **M4_device_error**：import/装置失败。

## 4. 可行性三件套

1. **效应量与分辨率**：800 命，base G0 逐字段（11×800）；R5c 聚合 dead/net 精确到个位。
2. **地板效应**：base dead 533/800（66.6%），非地板；R5c dead 443。
3. **先验与真值距离**：1247 主装置跨实现 A1（HazardFlagAgent≡GLM V10Agent）；迁移 plain 配置应亦等价（六旗逻辑同，仅基类路径异）。核心可证伪点：plain 配置（certify_constraint=False）是否逐位等价 GLM V10PlainAgent。

## 5. 制度补丁六条核对

- ①判词树确认分支可达：M1–M4 非空设。
- ②分母非零：800 命。
- ③无恒保守扰动：核验非扰动。
- ④口径无自加约束：复用 GLM 同装置同种子同 V015_PLAIN。
- ⑤oracle 天花板：base 是官方产物锚点。
- ⑥headline 不超证据：只报迁移可复现与否；p_body 静态世界 hz_snap=0 须验。

## 6. 预期产物

- HazardFlagAgent 加 certify_constraint 参数（默认 True，主装置行为不变）。
- `scripts/pbody_migration_verify.py`（跨实现重放 + G0 + 聚合对账）。
- `results/pbody_migration_verify_20261114.json`。
- 结果文档 docs/1261。

## 7. 边界

- HazardFlagAgent 加参数默认 True（主装置行为不变，1247 A1/1251 契约保持）；不改 curiosity_exploration 默认值、不改 src/、不改 registered_*。
- 零新带（p_body 官方种子）；results/ 只追加。
- 资源：内存 16.61GB ⇒ workers=4；affinity=0xFFFF、BelowNormal；外部进程未碰。
- 硬边界（删除/外发/不可逆/超仓库）不触及。