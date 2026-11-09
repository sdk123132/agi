# 526 回填 `seed_rows`：15,760 条种子级记录，17/17 实验与块级数字一致

- 日期：2026-11-15 22:00
- 类型：**基础设施回填**（零命；无判决词、无新 MDE）
- 判决词来源：`configs/policy_axisA_v7.json#verdict_vocabulary`（本文不用判决词）
- 脚本：`scripts/_scratch_526_seed_rows.py`
- 产物：`results/p3_seed_rows_20261115_v3.json`（v1/v2 保留，v3 为有效版）

## 1 问题

`guard_check.py` 的 `field` 守卫要求每个结果文件带 `seed_rows`（F97：块级数字必须能由种子重算）。P3 的 15 份 `*_blocks_*.json` 只存 `per_block`，所以 525 §8 记了一条 FAIL。

逐命数据其实一直在 `*_rows_*.json` 里（每对一条），只是没被汇总。

## 2 做法

对每份 blocks 文件找同名 rows 文件，按 `(family, block, seed)` 把 4 个尺度平均，得到**种子级**的 `base_rate / p3_rate / delta`；再验证"种子级均值"能否复现文件里存的**块级** delta。

## 3 结果

| 量 | 值 |
|---|---|
| 种子级记录 | **15,760** |
| 双实验文件 | 17 |
| 验证通过 | **17 / 17** |
| 块级复现最大偏差 | **5e-05**（纯四位舍入） |
| 跳过的文件 | 5（非双实验：两份审计、`headroom` 无 rows、`opp_cost` 行结构不同、`p3_2x2` 是四格） |

`guard_check.py` 对账本文件：**saturation PASS｜zero_collapse PASS｜field PASS**——525 §8 那条 FAIL 关闭。

## 4 为什么写成旁挂文件

`results/` 只增不改，所以没有回写 15 份旧文件，而是新增一份**种子级账本**：

```
results/p3_seed_rows_20261115_v3.json
  seed_rows:  15,760 条 {experiment, family, block, seed, n_scales, base_rate, p3_rate, delta}
  experiments: 22 条 {blocks_file, rows_file, status, blocks, seeds, max_dev}
  summary:     {files: 22, ok: 17, seed_rows: 15760, max_dev: 5e-05}
```

下游要复核任何块级数字，从这份账本按 `(experiment, block)` 取种子行求均值即可。

## 5 这不能证明什么

- 只覆盖有 rows 文件的实验；`headroom`（旧探针）与 `opp_cost`（行结构不同）没有回填。
- "5e-05 偏差"是四位小数舍入的必然结果，不是误差估计。
- 账本是旁挂的：`guard_check.py` 对**旧** blocks 文件仍会报 `field` FAIL——除非改脚本让它去读账本（属脚本公共行为，未做）。
- 不改任何既有结果文件。

## 6 下一步

若要让守卫对旧文件也绿，两条路：① 让 `guard_check.py` 接受 `--seed-rows <ledger>` 参数；② 新实验在写出时就带 `seed_rows`。两条都改脚本行为，留待需要时再做。
