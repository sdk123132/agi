# 850 预注册（轴 A）：把 `steps` 还回来——死亡时刻本来就算过，只是在 return 处被丢了

- 日期：2026-11-20
- 类型：**预注册（schema 补齐 + 契约，零新命）**
- 线：**axisA**
- 上游：849（判 `ipw_probe_broken`：量不了"20 步前死亡率"）

symbols: k=条带数, m=每条带块数

## 0 登记要素

```
theory_id: none
theory_id_note: 记账/装置修补，不是关于世界的预测；记 none。
gaps_considered: none
```

## 1 849 的诊断要更正一处

849 写的是"**装置不记死亡时刻**"。读完代码后要更准确地说：

`scripts/causal_scm_v2_run.py` 的存活循环里**一直在数 `steps`**（`while steps < HORIZON and obs.alive:`
每步 `steps += 1`），返回时只用它算 `alive = int(steps >= HORIZON and obs.alive)`，
**`steps` 本身没有写进返回字典**。

所以：**信息不是没测，是在 return 处被丢掉了。** 这条更正对 849 的结论影响很大——
"要重新设计装置"变成"在 return 里多带一个整数"。

## 2 本轮要做什么

1. 给每条命的返回字典加两个字段：`steps`（实际走了几步）与 `death_step`
   （死了就是 `steps`，活到终点是 `null`）；
2. **不改任何既有统计量**：所有消费者读的都是 `alive` / `last` / `spawn`，新键只增不改；
3. 出契约 `scripts/death_step_contract.py`（校验器）+ `tests/test_death_step_contract.py`；
4. **零漂移验证**：重跑 `sparse_short5 @ 2150000` 的 200 命（与 849 同一批 seed），
   要求 `alive` 计数与 849 存的 **36/200 完全一致**，同时给出 `mortality_20`。

MDE 不适用（零命级比较；验的是字段与零漂移）。

## 3 判据

| 编号 | 判据 | 通过条件 |
|---|---|---|
| D1 | 字段在 | 新一批 200 命的每条记录都有 `steps`（int）与 `death_step`（int 或 null） |
| D2 | 语义自洽 | `death_step is None` ⇔ `alive == 1`；且 `0 <= death_step <= steps <= HORIZON` |
| D3 | 零漂移 | 200 命的 `alive` 计数 == 849 存的 **36**；`spawn` 均值逐位相同 |
| D4 | 只增不改 | `design_arrays` 等消费者用到的键（`alive`/`last`/`spawn`）值不变 |
| D5 | 门禁 | 8 项全绿；`design_check` 对 850/851 均 0 issue |

判决词：
- `death_step_online`：D1–D5 全过；
- `death_step_drift`：D3 不过（说明我动了不止一个键）；
- `death_step_schema_broken`：D1 或 D2 不过。

## 4 预期（跑前写）

- D3 应过：只加键不改逻辑，同一批 seed 必须给出同样的 36 死；
- `mortality_20` 我猜 **接近 0**——849 里 40 命的样本全在 20 步后死；若真如此，
  848 那条"选早期死亡率 ≥5% 的族"在这三个族上**依然落空**，那时要换候选族（另一个问题，另开预注册）。

## 5 不许做的事

- 不许顺手改 `HORIZON` 或存活逻辑（那会让 849 的 600 命与今后不可比）；
- 不许把 `death_step` 写进既有结果文件（append-only，旧结果靠 820 的 legacy 记法处理）；
- 不许用"反正没人看这个字段"省掉契约测试。

## 6 产物

- `src/viability_agi/causal/scm_v2.py` 或 `scripts/causal_scm_v2_run.py`（return 处加两个键）
- `scripts/death_step_contract.py`、`tests/test_death_step_contract.py`
- `docs/851_结果_轴A_death_step上线.md`
