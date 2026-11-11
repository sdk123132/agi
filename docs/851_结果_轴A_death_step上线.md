# 851 结果（轴 A）：`steps` 还回来了——死亡时刻原来一直在算，只是没写进返回

- 日期：2026-11-20
- 类型：**结果**（执行 850；零命级比较，1 次 200 命复跑 / 约 10 s）
- 线：**axisA**
- 登记：`theory_id: none`、`gaps_considered: none`
- 产物：`scripts/causal_scm_ablate_run.py`、`scripts/causal_scm_v2_run.py`（两处 return）、
  `scripts/death_step_contract.py`、`tests/test_death_step_contract.py`、本文

symbols: k=条带数, m=每条带块数

## 1 判决

MDE 不适用（零命级比较；验的是字段与零漂移）。

| 判据（850 写死） | 实测 | 判 |
|---|---|---|
| D1 字段在 | 200 条记录全部有 `steps`（int）与 `death_step`（int/null），`invalid 0` | pass |
| D2 语义自洽 | `death_step is None ⇔ alive`，且 `0 ≤ death_step ≤ steps` | pass |
| D3 零漂移 | 死亡数 **36/200**（与 849 相同）、`spawn` 均值 **7.2441**（逐位相同） | pass |
| D4 只增不改 | 消费者用的 `alive`/`last`/`spawn` 值不变（同上核） | pass |
| D5 门禁 | 8 项全绿；`design_check` 850/851 均 0 issue | pass |

判决词：**`death_step_online`**。

## 2 数字（来自 `results/death_step_verify_20261120.json`）

| 量 | 值 |
|---|---|
| 族 / 带 / 命 | `sparse_short5` / 2150000 / 200 |
| 死亡数 | **36**（与 849 逐位相同） |
| **20 步前死亡** | **0**（`mortality_20 = 0.0000`） |
| `death_step` 范围 | **23 – 271** |
| `spawn` 均值 | 7.2441（与 849 相同） |

所以：这一族在这个带上，**最早的一次死亡发生在第 23 步**——`< 20` 的死亡确实一个都没有。
849 里那个 `0.0000` **数值上是对的，但它来自坏代理**；现在这个 0 是**量出来的**。

## 3 中途发现：这套装置里有两个"生命循环"的副本

第一版校验脚本 `KeyError: 'death_step'`——因为我把字段加在了 `scripts/causal_scm_v2_run.py`，
而 `run_jobs` 实际用的是 `scripts/causal_scm_ablate_run.py` 里的**另一份**同名循环。
两份代码几乎逐行相同，各自 `while steps < HORIZON and obs.alive: ...`。

处置：**两处都加**（并各自注明"另一份副本也存在"，防 schema 分叉），
然后在真正被调用的那份上重跑验证——这才有 D3 的 36/200。

这条值得记：**改一个"引擎函数"之前，先确认调用链拿的是哪一份副本。**

## 4 更正 849 的一句话

849 写的是"**装置不记死亡时刻**"。更准确的说法是：
**装置一直在算 `steps`，只是在 `return` 处把它丢了**（只留下 `alive = int(steps >= HORIZON and …)`）。
性质完全不同——前者要重做装置，后者是加一个键。

## 5 对 848 的含义

848 的选址规则是"早期死亡率最高且 ≥5%"。`sparse_short5` 在这个带上是 **0**，
所以它**不合格**——不是因为量不到，而是因为**真的没有**早期死亡。
下一轮要用真字段把三族都量一遍（`sparse_short6`、`sense_long` 还没量 20 步前的部分）。

## 6 这不能证明什么

- 只量了**一个族、一条带**（`sparse_short5` @ 2150000）；`HORIZON` 明显远大于 20（最长死亡 271），
  "20 步"这个切点是 746 定的，不是数据定的；
- `mortality_20 = 0` 不等于"这一族没有早期风险"——只等于"这一批 200 命里没有"；
- 字段加了，**旧结果文件里仍然没有**（append-only，不回溯补）；
- 两份循环副本仍并存，只是现在字段一致；合并它们是另一件事。

## 7 门禁

`run_all_gates.py` → **8 项全绿**（未跳 replay）；`avoidable gaps` 20 份 0 违约；
`design_check` 850/851 均 0 issue。

## 8 下一轮

- **RSI 852**（先跑）：用真字段重跑 848 的三族探针（600 命，同带同 seed），
  这次量的是真 `mortality_20`，并按 ≥5% 规则选族；若三族都不合格，如实判"没有落点"。
- **轴 A 853**：把两份生命循环副本合并成一份（`scripts/` 内的重构，先预注册 + 零漂移验证
  200 命逐位相同），否则 schema 会持续分叉。
