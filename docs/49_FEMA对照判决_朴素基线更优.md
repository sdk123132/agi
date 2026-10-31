# FEMA 正式对照判决：朴素 k-NN 基线显著优于 v4.1

登记时间：2026-11-01。预注册：`docs/superpowers/specs/2026-11-01-episodic-fema-preregistration.md`。产物：`results/episodic_femacomp_{v41,fema}_merged/`（3000 配对×2 run，30 片×2，双侧 verify passed，合并 SHA v41=`44aa4465…`/fema=`9b73fa41…`）。

## 1. 三比较（n=3000，paired_bootstrap_ci）

| 比较 | 损伤差（每100步） | 95% CI | 存活差 | 三态 |
|---|---:|---|---:|---|
| ① V41 vs A0 | +1.697 | [+1.356, +2.032] | +21.89 [19.19, 24.60] | **pass（BENEFIT）** |
| ② FEMA vs A0 | **+3.194** | [+2.811, +3.578] | **+44.77 [41.26, 48.33]** | **pass（BENEFIT）** |
| ③ V41 vs FEMA | −1.497 | [−1.838, −1.161] | −22.88 [−26.09, −19.72] | **confirmed_failure** |

- ① 是 v4.1 收益的**第三次独立种子段复现**（v5→消融→本次）。
- ② 首次给出：**朴素基线自身收益成立且效应近两倍于 v4.1**。
- ③ 按预注册判据序 = BELOW_REGISTERED_BENEFIT / 确证失败：v4.1 的机制复杂度是**净负资产**。

## 2. 机制解释（参与度数据 + docs/44/47 证据链汇合）

FEMA transfer_vetoes = **156,944** vs V41 = **37,522**（4.2×）。v4.1 的 counterevidence（损伤支持须严格大于安全支持）+ min_damage_support=2 + 生命周期窗口把大部分救命否决过滤掉了；朴素"损伤票 ≥ 安全票即否决"（含平局否决）更激进也更有效。这与神经线的三连负结果（EMA 门控/账本门控/中性否决）指向同一主题：**在当前证据下，更保守的否决过滤是错的，更激进的否决是对的**。

## 3. 登记处置

1. **登记最优情景记忆配置更替：FEMA（k=3, damage_ge_safe）** 取代 v4.1——后续一切记忆线工作以它为基线。
2. v4.1 的 BENEFIT 判决（docs/33/41）永久保留（历史有效），新增"被朴素基线显著超越"的登记事实。
3. **下一步 pilot 队列**（另行预注册）：k ∈ {1,2,3,5} 扫描；veto_rule（ge vs gt）；counterevidence 拆除消融（FEMA+生命周期窗口的组合）；FEMA×table_reflex 快层跨配（当前 FEMA 臂用神经反射提议源——与表格反射快层的组合未测）。
4. 表述边界：本判决在"跨 p_hazard 世界、无几何 veto、horizon 300"设置内成立；FEMA 的裸坐标 k-NN 对世界布局错位的脆弱性未测（其转移 veto 中 target_only 占 61,261——跨世界原子参与 156,944 次的构成待拆分分析）。

## 4. 外部审查裁决（2026-11-01，全部采信）

1. **机制归因撤回**：本对照非单变量实验——FEMA 臂 action_aware_stationary_key=True 而 V41 臂 =False，且同时更换了 k-NN 否决器、counterevidence、min_damage_support、生命时钟。156,944 vs 37,522 的参与度差异只证明参与不同，不证明"counterevidence/min_damage_support 滤掉救命否决"。以下三句降级为待检验假设："机制复杂度是净负资产"、"更保守的否决过滤是错的"、"跨线共同证明否决要激进不要保守"。
2. **可验收部分**： FEMA 配置优势本身（三比较三态）登记有效；命题裁决 = 确认失败（该完整配置显著优于 v4.1 完整配置）。
3. **v4.1 臂的 action_aware_stationary_key=False 来源**：V41 臂即 v4.1 定义（docs/41），非本实验引入的偏差——但 FEMA 臂未对齐该键，归因仍不成立。

## 5. 修正后的执行顺序（用户/审查裁定）

1. **FEMA action_key 对齐确认**：FEMA 臂同样关闭 action_key（探针扩展 `--fema-ablate-action-key`），与既有 V41 femacomp 产物（同种子段 990000/995000）配对比较——确认优势在对齐后是否成立（预注册 docs/50 §A）。
2. 单因素消融：action_key / counterevidence / min_damage_support / 生命时钟（逐项，FEMA 配置为基座）。
3. **暂停 k 扫描**（在原因定位前不优化配置）。
4. 寻食线：walk_cost_per_unit 再标定 pilot（新 dev 种子，记录实际步长/单位移动成本/能量净收益；docs/50 §B）。
5. 两线产出对齐验证的配置后再推进 H1c。
