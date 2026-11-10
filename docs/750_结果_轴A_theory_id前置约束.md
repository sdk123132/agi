# 750 结果（轴 A）：theory_id 成了事前约束；P5 改判 `definitional`

- 日期：2026-11-20
- 类型：**结果**（执行 docs/749；规则层，本轮零命）
- 线：**axisA**
- 登记：`theory_id: none`（规则轮，没有任何理论预测；这一行本身也是新规则覆盖的样本）
- 产物：`scripts/design_check.py`、`tests/test_design_check.py`、`configs/theory_ledger_reclass.json`

## 1 改了什么

| 文件 | 改动 | 目的 |
|---|---|---|
| `scripts/design_check.py` | 新增 `THEORY-ID`（`THEORY_ID_CUTOFF = 749`），默认判定 `^(P[\w\-.]+|none)$` | 预注册缺行/空值/`TBD`/`None` 一律 FAIL，exit 2 |
| 同上（模块 docstring） | 失败模式清单加第五条 | 下一个人读脚本就知道这条闸为什么存在 |
| `tests/test_design_check.py` | 10 例契约测试（4 红 + 3 绿 + 2 豁免 + 1 混淆项） | 改闸必须带测试；防止以后放宽正则把闸变成橡皮章 |
| `configs/theory_ledger_reclass.json` | P5 → `definitional` 的登记 | 台账只增不改，改判另开登记 |
| `docs/749`、`docs/750` | 预注册 + 结果 | 规则层两件套 |

生效范围写死在代码里：文件名含「预注册」**且** 编号 ≥ 749。≤748 豁免——历史文档与
FROZEN 结论不回改，这是 748 之前那条红线的延续。

## 2 模板 v4 正文（新的预注册照抄这一段）

```markdown
## 0 登记要素（缺一项即不合格）

theory_id: P6                 # 或 `none`：本轮确实没有理论预测时写 none，别留空
theory_id_note: 可选，一句话说明为什么挂这个编号、或者为什么不挂
```

判定细则（与 `scripts/design_check.py` 一致）：

- 合格：`P6`、`P5_transport_consistency`、`none`；
- 不合格：缺行、`theory_id:`（空值）、`theory_id: TBD`、`theory_id: None`（大小写敏感）；
- `theory_id_note:` 是说明行，**不能**代替 `theory_id:` 本身。

报错信息实测（合成样例 `760_预注册_sample.md`）：

```
THEORY-ID | no `theory_id:` line; write `theory_id: P*` or `theory_id: none` before the run (template v4: docs/750 §2)
```

## 3 验收逐条（对照 749 §4 写死的六条）

| # | 判据 | 实测 | 判 |
|---|---|---|---|
| 1 | 744/745/747/748 各 0 issue | 连 749 共五份逐个跑，**五份全 0 issue** | pass |
| 2 | 749+ 预注册缺行 → 恰 1 条 `THEORY-ID` | `test_missing_line_fails` 断言 `len == 1` | pass |
| 3 | 空值 1 条；`none` 0 条；`P6` 0 条 | 三个测试分别覆盖 | pass |
| 4 | `750_结果_x.md` 缺行 → 0 条 | `test_result_document_is_not_checked` | pass |
| 5 | `pytest tests/test_design_check.py` 全过；`run_all_gates.py` exit 0 | 该文件 **10 passed**；全量门禁 **ALL GATES GREEN (4 checks)**，replay 400/400 | pass |
| 6 | 报错指向模板 v4 正文 | 见 §2 引用的实测字符串 | pass |

**没有跳 replay**：`run_all_gates.py` 未加 `--skip-replay`。

## 4 P5 改判（748 §3 的后果）

748 证明：模型 ATE 就等于拟合带的实测臂差，而 T1 偏差等于「拟合带臂差 − 测试带臂差」。
台账里 P5 那条判据比的是这两个量——**同一个量和自己比**，容差 0.002 写得再紧也不会红。

登记落在 `configs/theory_ledger_reclass.json`：

| 字段 | 值 |
|---|---|
| `status` | `definitional`（原 `prediction`） |
| 证据 | 748 §3；`results/causal_scm_ablation_20261120.json`；739 自己带上同样逐位复现 |
| 后果 | 今后计数改为「**4 条可判伪，4 条成立**」，而不是「5 条成立」 |

**台账脚本一行没改**：`theory_ledger.py` 的输出 JSON 拒绝覆盖，改它就等于重写历史；
下次以新文件名重建台账时按这份登记把 P5 标成 `definitional`。这不改变任何已存结果。

## 5 这不能证明什么

- 覆盖率没有变好：**0.33 还是 0.33**。这条规则改善的是数字的来源（跑之前 vs 知道结局
  之后），不是数字本身。任何拿"现在有规则了"当覆盖率提高的说法都是假的。
- 规则只拦"忘了写"，拦不住"故意写错"或"随手写 `none`"。
- 它不校验编号是否存在于台账、也不判编号与内容是否匹配。P6 就是反例：编号写了、数对了、
  理由被自己的数据否掉。
- 本轮零命、零新效应量，所以本文没有 MDE 可言，也没有任何存活率变化。

## 6 下一轮（轴 A 751）

**族表重做**：先核 `results/comparison_registry.json` 是否已覆盖 735 判过"不可合并"的全部
delta（735：`sparse_8` 的 k=102 是混自/对照的混集，合并后 τ=0.153；同臂六带 τ=0.000）。
覆盖不全就补登记，再谈合并；不先做这一步，族表只是把混样再算一遍。

RSI 侧排 752：按 748 §9 重造运输检验（同带内留一臂反事实），先写死「plain 与 inter 的差
≥ 装置 MDE」，否则改造本身也是空转。
