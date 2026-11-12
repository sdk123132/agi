# 预注册：clean / p_hazard 独立 band 复现（检验存活优势是否稳健）

登记：2026-11-02T14:55+08:00。性质：**确认性复现（fresh bands，三臂齐跑）**。**已完成**（2026-11-02T02:19，六臂 RC=0）：步数稳健、存活优势仍未复现为显著，见 **docs/81**。上游：docs/74、docs/79。

## 1. 目的

docs/79 显示"存活反超反射"在 p_dynamics 未复现。本实验对 **clean 与 p_hazard** 做独立 band 复现，专门检验**唯一稳健的存活主张**：clean 上 (path − A′) 存活是否 > 0。

## 2. 臂与种子（均与已用段零重叠）

- clean：offset 996000 → seeds **996000–997099**（band base 0）。
- p_hazard：offset 998000 → seeds **998800–999899**（band base 800）。
- 已用段（排除）：docs/62 clean 300000–301099、p_hazard 340800–341899；开发 992600–992899；p_dynamics 复现 994600–995699；烟测 990600–990603。
- 臂：C-TR / A′ / AG-path；n=1100，horizon=300，参数同 docs/64。

## 3. 判据（登记后不改）

1. **主（clean 存活主张）**：clean (path − A′) **存活配对差 95% CI 下界 > 0**。
2. **次**：clean 与 p_hazard 上 (path − C-TR) 步差 CI 下界 > 0（改善 C-TR）。
3. **维持**：p_hazard (path − A′) 步差 CI 下界 > 0（docs/74 的 +14.8 步优势复现）。
4. 存活率与机制（path 成功率）一并报告。
5. 不与原段合并。

## 4. 禁止

- 不改 path 参数；不在本段上调参。
- A′ 目录用 `rep2_aprime_<cond>`（非 `h1v2gen_aprime_` 前缀，避免触发注册目录断言）。
- 主判为负/不可判定则如实登记。

## 5. 产物

`results/rep2_{ctr,aprime,path}_{clean,p_hazard}/`、`results/rep2_comparisons.json`、结果写 docs/81。
