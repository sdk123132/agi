# 对齐确认 + 行程再标定：双 pilot 预注册

登记时间：2026-11-01。状态：**已登记（诊断级 pilot）**。来源：docs/49 §5 修正后执行顺序（外部审查裁定）。

## §A. FEMA action_key 对齐确认（episodic 线）

- **问题**：FEMAvsV41 的优势在混杂配置下测得（FEMA 臂 action_key=True、V41 臂 =False）。对齐后优势是否成立？
- **臂**：复用既有 V41 femacomp 产物（seeds 990000/995000，3000 对，action_key=False——不重跑）；新跑 **FEMA-actionkey-off** 臂（`--fema-baseline` + 探针扩展 `--fema-ablate-action-key`：fema 臂的 action_aware_stationary_key=False，其余 FEMA 语义不变）。
- **判据**：FEMA-ak-off vs V41 配对差（损伤率/存活）三态 + FEMA-ak-off vs A0（从同 run 的 A0 臂）。若对齐后 FEMA 仍显著优于 V41 → 优势归因于召回/否决机制本身；若优势消失 → 归因于 action_key 状态差异。
- **实现**：`scripts/episodic_cross_world_v4_ablation.py` 加 `--fema-ablate-action-key`（与 --ablate 互斥逻辑相应放宽：--fema-baseline 可与之同用）；merge 脚本加 `--variant fema_akoff`（SOURCE=results/episodic_v41_femacomp_fema_akoff_shards，断言 fema_baseline=true + action_aware_stationary_key=False）。
- 种子同 femacomp（990000/995000，3000 对，30 片）——V41 与 A0 产物复用，FEMA-ak-off 新跑 30 片。

## §B. 行程经济学再标定 pilot（神经线）

- **假设**：记忆寻食失败源于 trip 经济学按表格世界标定（walk_cost_per_unit=2.5）；p_dynamics 移动减半 → 实际成本翻倍。
- **臂**：memory 提议源 × walk_cost_per_unit ∈ {5.0, 7.5, 10.0} × trip_gate ∈ {2.0, 4.0}（5 个组合）+ 新跑对照 A'（table_reflex+veto）与 B（table_reflex 无否决）——全部 **seed-offset 979000**（979600—979679，dev，新段）。
- **新增记录**（审查要求）：每生命实际平均步长（move 动作的位移合计/次数）、单位移动能量成本、能量净收益（gained−spent）——从 episode 日志重算，写入比较 JSON。
- checkpoint：v0.5；n=80；horizon 300；τ=150。
- 判读：再标定后 memory 源 vs A'/B 的配对三态；若任一组合追平或超过 A'（CI 下界 >0 或点估计为正且不确证失败）→ 寻食制导复活候选进 H1c；全部仍确证失败 → 记忆器官在非平稳世界的价值收缩到危险规避（v4.1/FEMA 已确证），寻食制导路线登记负结果。

## 禁止事项

pilot 数字不进结论；判据登记后不改；dev 种子不消费登记带；两 pilot 相互独立、可并行。
