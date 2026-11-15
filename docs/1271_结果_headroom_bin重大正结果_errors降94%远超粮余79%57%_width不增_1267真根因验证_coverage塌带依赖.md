# docs/1271 — 结果：headroom bin 重大正结果（errors 降 94% 远超粮余 79%/57%，width 不增，1267 真根因验证，coverage 塌带依赖）

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 20:5x；预注册 docs/1270 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**stage6 `H2_headroom_partial`（coverage 塌）/ stage6b `H1_headroom_effective`**；overall H4_mixed（coverage 带依赖）；**errors 大降两带稳健，headroom 真根因验证**
- 产物：`results/headroom_bin_20261114.json`；脚本 `scripts/headroom_bin_experiment.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层 REGISTRY 注入（src/ 未改），零新带。

## 1. 主结果（三臂，两带）

### stage6（baseline forage_err 2164）

| 臂 | forage_err | err_ratio | forage_cov | cov_ratio | width | claims | head_claims |
|---|---|---|---|---|---|---|---|
| baseline_full | 2164 | 1.0 | 3364 | 1.0 | 8807.5 | 19 | 0 |
| **headroom_bin** | **117** | **0.054** | 2352 | **0.699** | **7786.0** | 17 | 6 |
| fine_liang | 457 | 0.211 | 2368 | 0.704 | 5189.5 | 23 | 0 |

### stage6b（baseline forage_err 1203）

| 臂 | forage_err | err_ratio | forage_cov | cov_ratio | width | claims | head_claims |
|---|---|---|---|---|---|---|---|
| baseline_full | 1203 | 1.0 | 3087 | 1.0 | 7737.0 | 12 | 0 |
| **headroom_bin** | **74** | **0.062** | 3038 | **0.984** | 7844.5 | 11 | 5 |
| fine_liang | 523 | 0.435 | 3073 | 0.996 | 6287.0 | 18 | 0 |

## 2. 核心结论：headroom bin 是比细化粮余更对症的改进（重大正结果）

### 2.1 errors 大降两带稳健，远超粮余

- **headroom_bin errors 降 94.6%/93.9%**（2164→117 / 1203→74），两带一致。
- **fine_liang errors 降 78.9%/56.5%**（2164→457 / 1203→523）。
- **headroom bin 比细化粮余 errors 降更多**（94% vs 79%/57%）⇒ **headroom 是比粮余更根本的 forage 增益决定因素**，验证 1267 发现。

### 2.2 width 不增（避免 max_width 代价）

- headroom_bin width：stage6 8807→**7786（降）**、stage6b 7737→7844（持平）。
- **对比 1259 max_width 放宽 width 大增 6–7×**：headroom bin 用精确谓词（非宽区间）降 errors，**width 不增** ⇒ 避免精度/粗度权衡，是更根本的改进路径。

### 2.3 链真用 headroom 谓词

- head_claims 6/5（含「油不低于 9」的 claim）⇒ 链的 _separators 选了 headroom 谓词分裂，非冗余。

### 2.4 coverage 塌带依赖（同 seal 张力）

- stage6 headroom coverage 塌 30%（cov_ratio 0.699，同 fine_liang 0.704）；stage6b 保持（0.984）。
- **机制同 1237/1255**：headroom 子边更 specific ⇒ seal carve 父边 ⇒ coverage 洞（stage6 带）。这是 seal 张力，非 headroom bin 特有问题。

## 3. 与 1267/1237/1233 的闭环（真根因确认）

- 1233：诊断粮余 bin 粗是根因（97% 反例丢弃）。
- 1237：细化粮余 bin errors 降 79%/57%（对症但非最对症）。
- 1267：发现 forage 增益 headroom 主导 94%，粮余根因须重审。
- **1271：headroom bin errors 降 94%（远超粮余），width 不增 ⇒ headroom 是真根因，1233 粮余诊断须修正为「条件词汇缺 headroom bin」**。

**1233 粮余根因修正**：粮余 bin 粗是表象（细化粮余间接捕获部分 headroom 相关结构），真根因是条件词汇缺 headroom bin（agent 能量近满时增益由 headroom 决定，链无 headroom 谓词无法区分）。

## 4. 判词树执行核对（制度补丁①）

预注册 H1（err≤0.5 且 cov≥0.8）/H2（err≤0.8）/H3（err>0.8）/H4（混合）/H5（漂移）。baseline 自检两带偏差 0 ⇒ 非 H5。stage6 err 0.054≤0.5 但 cov 0.699<0.8 ⇒ H2；stage6b err 0.062≤0.5 且 cov 0.984≥0.8 ⇒ H1。两带不一致 ⇒ H4_mixed。**errors 大降两带稳健（H1/H2 均 err≤0.5），coverage 带依赖**。确认分支可达且达到。

## 5. 局限（headline 不超证据）

1. **coverage 塌带依赖**：stage6 塌 30%/stage6b 保持；不可写「headroom bin 完全有效」，须同引 coverage 代价。
2. **errors 大降稳健**：两带 94% 是强证据，headroom 真根因确认。
3. **width 不增是本装置**：headroom bin 精确谓词避免 width 代价，但其他装置须验。
4. **采纳须两带一致**：coverage 塌带依赖 ⇒ 采纳须解决 stage6 coverage（seal 修复或接受代价），须 owner 权衡。
5. **本装置两带**：不外推。

## 6. 下一步

1. **headroom bin + seal 修复联合**（最高价值）：headroom bin errors 降 94% + seal 修复 coverage（1255 三静态条件否证，须新机制或接受 no_seal 代价），目标两带一致 errors 降 + coverage 保持。
2. **headroom bin 采纳评估**：若接受 stage6 coverage 代价（errors 降 94% 主收益），headroom bin 可采纳（须两带 errors 稳健 + owner 权衡 coverage）。
3. **1233/1237 正式修正**：粮余根因修正为 headroom 根因（硬规则 4 另写更正文档）。
4. **headroom bin + max_width 交互**：headroom bin 已 width 不增，max_width 放宽是否进一步降 errors（须测）。
5. **主线 owner 决策 regs_Z 硬门**（六旗 R5c）/shadow 早期窗口重探（1269）。

## 7. 边界与纪律自查

- 不改 src/（REGISTRY 运行时注入）、不改基线、不改默认值、不改 1267/1237/1270 原文（硬规则 4）。
- 零新带（复用 Stage6/6b 日志）；results/ 只追加。
- 资源：内存 16.12GB（workers=4）、affinity=0xFFFF、BelowNormal、59.6s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；两带 coverage 不一致如实记
- [x] 重大正结果如实记：errors 降 94% 远超粮余，width 不增，1267 真根因验证
- [x] headline 不超证据：coverage 塌带依赖须同引；采纳须两带一致 + owner 权衡
- [x] 日期真实；编号 1271 接续；gaps_considered 行首 none