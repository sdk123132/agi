# FEMA 五因素拆解判决

登记时间：2026-11-01。预注册：`docs/superpowers/specs/2026-11-01-episodic-fema-factor-decomposition-preregistration.md`。产物：`results/factor_decomp_merged/`（6 臂×1000 对）、`results/fema_factor_decomp_comparisons.json`（双侧 verify passed，24000 episode 重放）。

## 1. 判决（每臂 vs FEMA-akoff 基座，n=1000 配对）

BASE vs A0 复核：+3.44 [2.71, 4.19] / 存活 +49.28——BENEFIT（第四次独立确认）。

| 因素（加回 v4.1 语义） | benefit_diff | 95% CI | 存活差 | 归因 |
|---|---:|---|---:|---|
| counterevidence（严格大于） | −0.255 | [−0.522, **+0.005**] | −1.24 | 不可判定（归因边界） |
| **min_damage_support=2** | **−1.509** | [−2.060, −0.955] | −18.11 | **有害** |
| **连续生命时钟** | **−0.237** | [−0.469, −0.013] | −8.66 | **有害** |
| **v4.1 相对几何召回** | **−0.327** | [−0.632, −0.041] | −4.33 | **有害** |
| **v4.1 allowed-set 决策** | **−1.509** | [−2.060, −0.955] | −18.11 | **有害**（与 MDS 在 k=3 下可证等价） |

**登记结论**：FEMA-akoff 基座的损伤收益主要由 **k=3 原始坐标 k-NN 投票本身**贡献；v4.1 的四个决策侧收紧因素**逐个单方向削减收益**（MDS=2 与 allowed-set 决策各 −1.51/−18 步为最大杀手）。docs/51 §7-1 要求的因素级归因完成。

## 2. 方法论印记

F_DECISION 与 F_MDS 数字完全相同 = k=3 下的可证等价（票数 ≤3 时 d==s ⟹ d==1 < 2）——实现正确性的交叉印证。

## 3. 下一步（登记顺序）

1. **登记 FEMA-akoff 为跨世界记忆的现行最优配置**（BASE 收益第四次独立确认；v4.1 配置正式让位）。
2. F_CE 归因边界（CI 上界 +0.0054）：如需判定须追加样本（新预注册）。
3. H1c/H1-v2 的记忆臂配置 = FEMA-akoff；神经线（table_reflex 快层 + FEMA 式激进否决的跨移植）为新候选方向。
4. 未尽拆分（TTL 与未来原子子机制、F_RECALL 的 importance 截断）如实保留为范围外（实现代理披露）。

## §外部审查裁决（2026-11-01，P1 级混杂拦截；全部采信）

1. **坐标混杂拦截**：FEMA-akoff 的 k-NN 用跨世界**原始坐标**做近邻排序（episodic_fema.py `_record_distance(record.position, position)`）——违反原登记设计（episodic-action-recall-design："不保存或恢复绝对坐标，不引入跨世界位置记忆"）。当前证据只支持：**FEMA-akoff 在共享坐标系的 p_hazard 跨世界任务中有效**；不能晋升为"通用关系记忆最优"或 H1-v2 记忆器官。
2. **处置（不推倒）**：FEMA-akoff 保留为**坐标 enabled 诊断上界**；**F_RECALL 更名 FEMA-rel**（精确 EpisodeKey 匹配 + 激进否决，坐标无关）为合规候选——其相对 A0 收益已在拆解中测得：+3.110 [2.408, 3.814] 损伤、+44.944 步。
3. **归因收窄**：F_RECALL 同时改变坐标表示/近邻数量/聚合方式——只说明"整套召回算子较差"，不单独归罪相对几何；F_CLOCK = "当前 TTL 配置下有害"；"第四次独立确认" → "同协议第四个新种子批复现"。
4. **晋升前置**：FEMA-rel 的坐标不变性测试（平移/旋转下召回决策不变）+ TTL/生命周期语义澄清与补验 → 通过才进 H1c（docs/55）。
