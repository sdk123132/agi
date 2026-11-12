# 预注册：p_dynamics 独立 band 复现（AG-path 泛化检验）

登记：2026-11-02T14:20+08:00。性质：**确认性复现（fresh band，三臂齐跑）**。**已完成**（2026-11-02T01:33，三臂 RC=0）：步数稳健、存活对反射优势未复现，见 **docs/79**。上游：docs/72/74（path 在 docs/62 段成立）。

## 1. 目的

docs/74 的 path 结论建立在 docs/62 验证段（320600–321699）上。本实验在**全新、不重叠**的种子段上复跑三臂，检验 AG-path 的泛化，而非只在原段成立。

## 2. 臂与种子

- 条件：p_dynamics。
- 种子：**994600–995699**（offset 994000 + band base 600；与 docs/62 的 320600–321699、开发集 992600–992899、烟测 990600–990603 均不重叠）。
- 臂：C-TR（`neural_eval`，无门）、A′（`areflect_h1v2gen_eval.py` 纯反射）、**AG-path**（`neural_eval --approach-gate --approach-gate-mode path`）。
- n=1100，horizon=300，参数同 docs/64。

## 3. 判据（登记后不改）

1. **主**：(path − A′) 步差 95% CI **下界 > 0**（path 胜过零学习反射）。
2. **次**：(path − C-TR) 步差 95% CI **下界 > 0**（path 改善 C-TR）。
3. **存活**：报告 path 与 A′ 的存活率及配对差 CI（描述性）。
4. **机制**：path 觅食成功率 ≥0.90。
5. 不与原 band 合并；独立报告。

## 4. 禁止

- 不改 path 参数；不在本段上调参。
- A′ 目录用 `rep_aprime_p_dynamics`（避免触发注册目录断言，断言仅对 `h1v2gen_aprime_` 前缀生效）。
- 主判为负/不可判定则如实登记。

## 5. 产物

`results/rep_ctr_p_dynamics/`、`results/rep_aprime_p_dynamics/`、`results/rep_path_p_dynamics/`、`results/rep_comparisons.json`、结果写 docs/79。
