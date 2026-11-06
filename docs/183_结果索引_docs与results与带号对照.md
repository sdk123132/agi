# 183 结果索引：docs ↔ results JSON ↔ 带号 的可查表

- 日期：2026-11-07
- 类型：P3 基础设施（不产生实验结论，不判任何结果）
- 脚本：`scripts/results_index.py`
- 产物：`results/results_index_20261107.json`
- 上游：docs/181 映射了带号空间，本文件映射结果空间

## 1 为什么做

docs/181 解决了"这个带号用过没有"，但没有解决反向问题："这个数在哪个 JSON 里"、"这份 JSON 是哪篇文档的产物"、"文档引用的路径还在不在"。此前后者全靠每轮现 grep，既慢又容易漏。

本轮的判据不是"索引好不好看"，而是三条可核对的事实：能解析多少文件、多少文件被文档引用、文档引用的路径有多少已经指不到东西。

## 2 扫描面与总量

| 项 | 值 |
|---|---|
| results 下 `.json` 文件 | 3,132 |
| 读取字节 | 2,822,697,456（2.82 GB） |
| JSON 解析成功 | 3,118 |
| 解析失败（回退为无键记录） | 14 |
| 脚本用时 | 63.7 s |
| 含 band 类键的文件 | 62 |
| 含 verdict/conclusion/result 类字段的文件 | 336 |
| 被 docs 明确引用（`results/xxx.json` 字面）的文件 | 123 |
| 引用过 results 路径的文档 | 120 |

带号维度：索引里出现 **134** 个不同带号（值域 700000–999999，只取 band 类键下的值）。完整映射在 JSON 的 `band_to_files`。

## 3 两类完整性缺陷

### 3.1 孤儿产物：3,009 个

没被任何 docs/*.md 以 `results/xxx.json` 字面提到的 `results` JSON 有 **3,009** 个，占 3,132 的绝大多数。样例（JSON `orphans_sample`，前 10）：

- `results/ac922_verify/curiosity_v012_room_walk.json`
- `results/ac922_verify/curiosity_v013_marginal.json`
- `results/ac922_verify/curiosity_v013_robustness.json`
- `results/areflect_cross_world/summary.json`
- `results/areflect_p2250/summary.json`
- `results/curiosity_drift_clean_12_d1_gentle.json`
- `results/curiosity_drift_clean_3.json`
- `results/curiosity_drift_clean_8_v1.json`
- `results/curiosity_drift_p_hazard_12_d1_gentle.json`
- `results/curiosity_drift_p_hazard_8_v1.json`

这个数大不代表 3,009 个结论都丢了。历史轮的中间产物、分片、日志式 JSON 从来不进文档；真正的问题是**当前无法区分"中间产物"和"未被引用的正式结果"**。索引只把这个区别暴露出来，不做裁决。

### 3.2 失效引用：7 条

文档里写了 `results/xxx.json`、但该路径不存在的有 **7** 条（JSON `dangling`）。逐条查了同名的近似文件：

| 文档 | 引用路径 | 实际情况 |
|---|---|---|
| docs/57_* | `results/xplant_pilot_comparisons.json` | 实际在 `results/xplant_pilot/xplant_pilot_comparisons.json`（子目录漂移） |
| docs/75_* | `results/h1v2genfloor_diagnosis.json` | 全仓无同名或近似文件 |
| docs/91_* | `results/pvision_structure.json` | 实际为 `pvision_structure_dev.json` / `_formal.json`（后缀漂移） |
| docs/93_* | `results/pvision_selflearn.json` | 实际为 `pvision_selflearn_dev.json` / `_formal.json` 等 4 个 |
| docs/95_* | `results/pvision_selflearn_optimistic.json` | 无同名；存在 `pvision_selflearn_dev_optimistic.json` 与 `_formal_optimistic.json` |
| docs/97_* | `results/pvision_multiseed.json` | 实际为 `pvision_multiseed_dev.json` / `_formal.json` |
| docs/_scratch_136_jitter.md | `results/AL8_injection_results.json` | 全仓无对应；该文档本身是 scratch |

归纳：7 条里 4 条是**路径/后缀漂移**（数字还在，只是地址变了），2 条是**只有 dev/formal 变体、没有文档所写的那个聚合名**，1 条来自 scratch 文档、不算正式缺陷。

这不影响任何结论的正确性——被引用的数字所在的文件都还在，只是文档给错了地址。但它是"照着文档找不到数"的直接原因，值得记下来。

## 4 覆盖了什么、没覆盖什么

覆盖：`results/**/*.json` 全部 3,132 个的路径、大小、修改时间、顶层键、band 类键取值、首个 verdict 类字段；`docs/*.md` 全部 186 篇里对 `results/*.json` 的字面引用。

没覆盖：

- `.jsonl`（80,200 个 / 15.11 GB）与 `.csv`/`.log`/`.npz` 不在索引内，理由同 docs/181：逐个打开的开销吃掉单轮预算。
- 只识别 `results/xxx.json` 这一种字面写法。文档里写成"见 results 的 xxx 结果"、或省略 `results/` 前缀的引用不会被算作"被引用"，会误进孤儿集合。
- 只取 band 类**键**下的值，非键位置的带号不计（同 docs/181 的口径）。
- 不做内容判定：不判断 JSON 是否过期、是否被后续文档推翻、是否属于已封板的线。

因此 3,009 这个孤儿数应读作"**未被字面引用**"的产物数，而不是"未被使用"的产物数。

## 5 这不能证明什么

- **不能证明孤儿产物无价值**。没被 docs 字面引用，可能因为文档用自然语言指代，也可能因为它是中间分片。
- **不能证明失效引用对应的结论有问题**。数字在同类文件里活着，坏的只是地址。
- **不是实验结果**，不产生任何关于 L2 迁移、载体、参数效应的数字或结论，也不改动 docs/180 的判据。
- **不能替代开跑前的人工核对**。要找某个具体数字，仍应打开 JSON 确认字段含义，索引只负责带路。
- **不能说明索引本身长期有效**。results/ 只增不改，但每新增文件都要重跑脚本才能保持准确；本文件是 2026-11-07 01:2x 的快照。

## 6 复现

```
.\.venv\Scripts\python.exe scripts\results_index.py
```

脚本拒绝覆盖已有输出（存在即 exit 2），重跑需换输出名。
