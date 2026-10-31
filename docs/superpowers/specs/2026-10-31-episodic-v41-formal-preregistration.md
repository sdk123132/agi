# v4.1 跨世界情景记忆（去动作感知键）正式确证：预注册

登记时间：2026-10-31。状态：**已登记（主会话起草并登记）；正式实验在本文件写入后、哈希核对通过后才开始运行。**

## 1. 性质声明与已知信息披露

- 本实验预注册 **v4.1 = v4 冻结机制去掉 `action_aware_stationary_key`**（其余逐字不动）的独立正式确证。
- **登记时已知信息（诚实披露）**：组件消融实验（`docs/superpowers/specs/2026-10-31-episodic-v4-ablation-preregistration.md`，已登记、已执行、3000 对）测得 action_key 消融臂效应 1.5657 CI [1.2056, 1.9233]、存活 +21.90 [19.23, 24.52]，组件裁决 DISPENSABLE（且点估计优于完整 v4 的 0.8930）。本预注册把同一机制配置在新独立种子段上以固定样本量升级为第一类确证实验；消融数字是 pilot 级信号，不并入本实验样本。
- v5 判决（`docs/33`）与 v4 判决（`docs/29`）永久保留，不受本实验影响。

## 2. 冻结机制

- 与 v4（`docs/superpowers/specs/2026-10-30-episodic-v4-formal-preregistration.md` §2）逐字相同，**唯一差异**：`action_aware_stationary_key=False`（静止 DAMAGE 键的 sector_delta 恢复 v3 语义；移动键与距离带不动）。
- 执行载体 = `scripts/episodic_cross_world_v4_ablation.py --ablate action_key --mode formal`（消融变体脚本即该机制的实现，SHA-256 `748cf590631a22d0c189f481678de5a03cf187945307414c07ec53d0827b5e63`）；其依赖的冻结模块与 checkpoint 同 v4（哈希核对清单见 §5）。
- 两臂 p_hazard、horizon 300、在线学习冻结、无几何 veto、`counterevidence=True`、`min_damage_support=2`。

## 3. 独立正式种子与样本量

- 训练：`962000—964999`；目标：`967000—969999`（缓冲 2000）。
- 与全部已登记段、消融段（932000—959999）、dev 冒烟段（902000+）零交叠。
- **固定样本量 5000 配对生命**，50 片 × 100 对，不中途查看后增减。
- 功效（消融实测配对 SD ≈ 3.17 外推）：n=5000 半宽 ≈ 0.28；若真实效应 ≥0.6，CI 下界 ≥0.05 的功效 >99%；效应缩到 0.3 时功效 ≈60%——诚实底线：小效应可能仍不可判定。

## 4. 终点与裁决（与 docs/30 §4 逐字相同）

- 主终点：目标段损伤事件/步数×100 配对差 `A0−A1` 的 95% CI；保护终点：存活配对差 `A1−A0` 的 95% CI。
- `BENEFIT`：损伤 CI 下界 ≥0.05 且存活 CI 下界 ≥−5 且来源参与门通过；损伤 CI 上界 <0.05 → `BELOW_REGISTERED_BENEFIT`；其余 `INDETERMINATE`。
- 参与门三条件与 docs/30 §5 相同（A1 的 `transfer_vetoes > 0`）。
- 次要（描述性）：v4.1 vs v4/v5 的效应与存活比较、CUPED 调整；不进裁决。

## 5. 可审计要求与哈希核对

正式运行前双侧核对：四个 v4 冻结文件（58113054…/ce4872d5…/ba04dac2…/fec488a3…）、checkpoint ccfef803…71da0e、变体脚本 748cf590…e5b63；合并用 `scripts/episodic_v4_ablation_merge.py`（818d90a3…f6e88）、验证用 `scripts/episodic_v4_ablation_verify_local.py`（e188c6e5…fedb），均以 `--source results/episodic_v41_formal_shards --out results/episodic_v41_formal_merged --shards 50 --pairs-per-shard 100 --train0 962000 --target0 969999`（verify 同参数加 `--target0 967000`）。全部 episode/memory 链 + 回放 + 种子覆盖断言同 v5 口径；双侧独立验证。

## 6. 无偷看与禁止事项

- 运行期间只监控片完成数与 Traceback；效应量在合并时首次计算。
- 不混合消融/pilot/开发样本；不因结果换种子或机制；不外推为持续学习/世界模型/AGI 已实现。
- 若 BENEFIT：v4.1 成为跨世界记忆的登记最优配置，后续机制工作以它为基线（另行预注册）；若 BELOW/INDETERMINATE：消融信号降级为"单一种子块的正信号"，不重复加样。

## 7. 追加修订一：种子段文本勘误（2026-10-31，合并前写入）

§3 的种子段范围文本有误：n=5000（50 片 × 100 对）但训练段写成 `962000—964999`（3000 宽）、目标段写成 `967000—969999`（3000 宽）。实际发射按每片 +100 推进，消耗训练 `962000—966999`、目标 `967000—971999`。核对：两段各自连续无重复；与全部已登记段（消融段 932000—959999、dev 冒烟 902000+、900000/901000 补测、v5 目标段 701000—720999 等）零交叠，970000—971999 此前未占用。判据、样本量、机制、冻结哈希不变。本修订在合并产生任何统计输出之前写入——首次合并因种子断言不一致被机械拒绝，未产生任何效应量。
