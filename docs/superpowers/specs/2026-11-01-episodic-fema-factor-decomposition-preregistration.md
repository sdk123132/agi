# FEMA 五因素拆解：预注册
登记时间：2026-11-01。状态：已登记（主会话逐字指定）；正式实验在哈希核对与冒烟通过后开始。
## 1. 目的
docs/51 §7-1：FEMAvsV41 的优势未定位因素。本实验以 FEMA-akoff（k=3、damage_ge_safe、action_key=False、life_step_offset=0、无 counterevidence、min_damage_support=0）为基座，逐个加回 v4.1 的五个因素，测量每个因素对收益的边际贡献（加回后收益下降 = 该因素有害；上升 = 有益）。
## 2. 六臂（同一套种子，配对）
- BASE：FEMA-akoff（既有实现，--fema-baseline --fema-ablate-action-key）。
- F_CE：基座 + counterevidence=True（损伤支持须严格大于安全支持才否决）。
- F_MDS：基座 + min_damage_support=2（损伤支持 ≥2 才可否决）。
- F_CLOCK：基座 + 连续生命时钟（life_step_offset = training.steps）。
- F_RECALL：基座 + v4.1 相对几何召回（EpisodeKey 精确键替代原始坐标 k-NN，否决规则仍 damage_ge_safe）。
- F_DECISION：基座 + v4.1 否决决策（v4.1 allowed-set 语义替代 FEMA 投票，召回仍 FEMA k-NN）。
## 3. 种子与样本量
训练 998000—998999；目标 999000—999999（1000 对/臂，10 片×100 对；全臂共享同一种子块，跨臂按种子配对）。与全部已登记/已消费段零交叠（含 990000-997999）。固定样本量，无偷看。
## 4. 判据
每臂 vs BASE 的损伤率配对差 + paired_bootstrap_ci（导入既有实现）95% CI 三态；存活配对差同报。因素归因口径：加回后损伤收益下降且 CI 排除 0 = 该因素有害；收益上升且 CI 下界 >0 = 有益；其余 = 该因素在该样本量下不可判定。BASE vs A0 复核（A0 从各 run 自带）。
## 5. 可审计与禁止
片级断言（各臂 protocol 因素字段精确）；链+回放全过；五因素一次全部跑完再看数；不因结果改因素定义；不可判定 ≠ 无差异。
