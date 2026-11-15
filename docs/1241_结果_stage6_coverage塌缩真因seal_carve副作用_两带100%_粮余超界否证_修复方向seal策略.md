# docs/1241 — 结果：stage6 coverage 塌缩真因 = seal carve 副作用（两带 100%），粮余超界假设否证

gaps_considered: none

- 日期：2026-11-14（本机时钟实测 17:4x；预注册 docs/1240 先落盘，判据一字未改）
- 线：chain（因果认证线）
- 判决词：**`V3_seal_carve_dominant`**（两带一致，C2_frac=1.000）
- 产物：`results/stage6_coverage_diag_20261114.json`；脚本 `scripts/stage6_coverage_diag.py`
- 授权：owner 本会话直接确认放权后推进；scripts 层纯离线诊断（import 复用 1237 装置，src/ 未改），零新带。

## 1. 主结果（lost forage transition 机制分类，两带）

| 带 | coarse forage_err（自检） | n_lost | C1 粮余超界 | C2 seal carve | C3 其他条件缺失 | C4 异常 | verdict |
|---|---|---|---|---|---|---|---|
| **stage6** | 2164（=1237，偏差 0） | **1068** | 0（0.0%） | **1068（100%）** | 0 | 0 | V3 |
| **stage6b** | 1203（=1237，偏差 0） | **14** | 0（0.0%） | **14（100%）** | 0 | 0 | V3 |

- **when_sat_dist**：两带全部 lost 转移 when_satisfied=0（无 claim 的 when 全真）。
- **carve_blocked_gt0**：stage6=1068/1068、stage6b=14/14（每个 lost 转移都有 claim when 全真但被 exception carve 掉）。stage6 样本 carve_blocked=5–9（多个父边被 carve）。
- **粮余分位数**（stage6）：p10=5.5 / p25=34 / p50=50 / p75=65.5 / p90=75；liang_none=0；liang_pred_sat=5（粮余全落 fine bin 内）。

## 2. 核心发现：coverage 塌缩 100% 是 seal carve 副作用

**1237 的 coverage 塌（stage6 forage_cov 3364→2368）不是「粮余 bin 边界外」，也不是「其他条件缺失」，而是 seal carve 机制副作用**：

1. 细化粮余 bin ⇒ 分裂出更多 more-specific 粮余子边（1237 粮余 claims 7→13）。
2. `CausalChain.seal()`（chain.py:96）对每对同动作活边 (A,B)：若 B 区间不含 A 且区域重叠，把 A 的区域 carve 出 B（`b.exceptions |= {a.when}`）。
3. 子边 A（specific 粮余区间）carve 父边 B（宽区间）⇒ 父边在子边区域不适用。
4. **但子边 when 更 specific（多其他条件），不覆盖父边被 carve 的全部区域** ⇒ 留下「父边被 carve、子边 when 不满足」的洞 ⇒ predict=None ⇒ coverage 塌。

**证据**：所有 lost 转移 when_sat=0（子边不覆盖）且 carve_blocked>0（父边被 carve）；粮余全在 bin 内（C1=0）⇒ 洞不是粮余维度，是 seal carve 后子边覆盖不全。

## 3. 预注册先验验证（核心可证伪点）

预注册 §5.3 先验：fine 粮余谓词覆盖完整（任意粮余≥0 必落某 bin），**C1 理论预期≈0**。**实测 C1=0（两带）⇒ 先验证实，「粮余超界」假设否证**。这指向 C2/C3，实测 C2=100% ⇒ seal carve 是唯一机制。诊断的可证伪设计生效。

## 4. 跨带对照（硬规则 3）

**两带机制一致（100% seal carve）**，但规模带依赖：stage6 有 1068 个洞（coverage 塌 30%），stage6b 仅 14 个（几乎不塌）。**机制稳健（seal carve），规模带依赖**（stage6 带子边覆盖缺口大）。这解释 1237 的「coverage 塌带依赖」——不是机制不同，是同一机制在不同带的洞数量不同。

## 5. 与 1233/1237 的闭环深化

- 1233：粮余 bin 粗 ⇒ 97% 反例无候选丢弃（链固化）。
- 1237：细化 bin ⇒ errors 大降 79%/57%（对症），但 coverage 带依赖塌。
- **1241：coverage 塌真因 = seal carve 副作用（子边覆盖不全），非 bin 边界** ⇒ 修复方向不是补 bin，而是 **seal 策略**。

**因果框架可读性优势再次实证**：coverage 塌缩精确追溯到具体机制（seal carve 的 exception 区域 + 子边 when 覆盖缺口），可读码定位（chain.py:96 seal / types.py:142 applies），神经黑箱做不到。论文素材。

## 6. 判词树执行核对（制度补丁①）

预注册 V1–V5。coarse 自检两带偏差 0 ⇒ 非 V5。C2_frac=1.0≥0.5 ⇒ V3（两带）。C1=0 否证 V1，C3=0 否证 V2。确认分支可达且达到。

## 7. 局限（headline 不超证据）

1. **n_lost=1068 vs 1237 cov 差 996**：本轮按「coarse predict≠None 且 fine predict=None」逐转移计 1068，1237 的 forage_coverage 差 996（3364−2368）口径略异（可能含 coarse/fine 预测对错差异），**两者均指 coverage 塌，机制分类不受影响**（1068 全 C2）。如实记口径差异，不强行对齐。
2. **stage6b 小样本**：n_lost=14，机制方向一致但规模结论须标小样本。
3. **本装置内**：Stage6/6b 两带日志，sparse_8/sparse_short6；seal carve 机制是 CausalChain 通用逻辑，但洞规模带依赖，不推广「seal 必然塌 coverage」。
4. **诊断非修复**：本轮只定位机制，未改 seal；修复有效性须另实验验证。

## 8. 下一步（修复方向）

1. **seal 策略改进实验**（最高价值，对症）：seal 时保证子边覆盖父边被 carve 区域——选项 A「子边 when 不满足处不 carve 父边」（保留父边 fallback）；选项 B「carve 时同步放宽子边 when 覆盖被 carve 区域」。新预注册 + 两带复现，测 coverage 恢复且 errors 保持低。
2. **细化 bin + max_width 交互**（次价值）：放宽 max_width 让子边 when 更宽，可能自然覆盖被 carve 区域（与 seal 修复互补）。
3. **细化 bin 采纳评估**：若 seal 修复使两带一致 V1（errors 大降 + coverage 不塌），细化 bin 可纳入 chain 过拟合对症改进。
4. **forage 增益建模（1095 方向 B）**：链预测增益≈资源剩余，比 bin 更根本（备选）。

## 9. 边界与纪律自查

- **不改 src/**（import 复用 1237 运行时注入，ChainLearner 自定义 vocabulary）、不改基线、不改默认值。
- **不改** docs/1237/1240 原文（硬规则 4）；本轮深化另记。
- **零新带**：复用 Stage6/6b 日志；results/ 只追加诊断产物。
- 资源：内存 7.64GB（workers=2）、affinity=0xFFFF、BelowNormal、56.7s；外部进程未碰。
- [x] 预注册先于执行；判词树冻结；两带机制一致如实记（规模带依赖）
- [x] 先验可证伪点验证：C1=0 否证粮余超界
- [x] headline 不超证据：seal carve 机制两带稳健，洞规模带依赖；诊断非修复
- [x] 日期真实；编号 1241 接续；gaps_considered 行首 none