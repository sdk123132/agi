# FEMA 最近邻基线正式对照：预注册
登记时间：2026-11-01。状态：已登记（主会话逐字指定，代理物化）；正式实验在哈希核对通过后开始运行。
## 1. 命题
v4.1 的机制复杂度（相对几何召回 + counterevidence + 生命周期窗口）相对最朴素最近邻基线（FEMA：同带同扇区过滤内按欧氏距离取 k=3 的损伤投票，损伤票 ≥ 安全票即否决）是否产生登记意义上的额外收益。
## 2. 三臂
A0：无记忆对照（两 run 各自带）。V41：v4.1 记忆（--ablate action_key）。FEMA：--fema-baseline（k=3、veto_rule=damage_ge_safe）。实现 = scripts/episodic_cross_world_v4_ablation.py；两次正式运行共享种子块。
## 3. 种子与样本量
训练 990000—992999；目标 995000—997999（3000 对，30 片 × 100 对；缓冲 2000）。与全部已登记/已消费段零交叠。固定样本量，无偷看。
## 4. 终点与判据
主终点 = 目标段损伤率（每 100 步）配对差 + paired_bootstrap_ci 95% CI；保护终点 = 存活配对差。三个登记比较：① V41 vs A0（CI 下界 ≥0.05 = v4.1 收益复现）；② FEMA vs A0（同判据）；③ V41 vs FEMA（机制复杂度增益，逐种子配对）。判据沿用 0.05/−5 线与参与门（FEMA 臂 transfer_vetoes > 0 同样要求）；三态输出。
## 5. 可审计
片级断言：种子精确覆盖；V41 run protocol ablated_component=action_key 且 action_aware_stationary_key=False；FEMA run protocol fema_baseline=true + fema_k=3；episode/memory 链 + 回放全过。合并：新建 scripts/episodic_v4_fema_merge.py（镜像 episodic_v4_ablation_merge.py，fema 断言替换 ablate 断言，三比较统计 + 参与门一次算全）。双侧验证。
## 6. 禁止事项
不混 pilot/dev 样本；不改 k、投票规则、种子、n；三比较三态独立登记；不可判定 ≠ 无差异。
