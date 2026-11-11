# 766 结果（轴 A）：question_id 成了受控词表——键对不上也算违约

- 日期：2026-11-20
- 类型：**结果**（执行 765；规则层，零命）
- 线：**axisA**
- 登记：`theory_id: none`（规则层）
- 产物：`configs/axisA_question_vocabulary.json`、`scripts/axisA_identity_check.py`、
  `tests/test_axisA_identity_check.py`（11 例）、`results/axisA_identity_check_20261120_b.json`

## 1 判决

| 判据（765 写死） | 实测 | 判 |
|---|---|---|
| V1 历史零误伤 | 63 文件（52 `grandfathered`、11 `no_deltas`）、447 节点、violations **0**、exit **0** | pass |
| V2 自造命名必拦 | `question_id = Q9_invented` → **1 条违约**，且 `unknown_question = 1` | pass |
| V3 合法命名放行 | `Q1_adopted_rule_s8` → **0 条** | pass |
| V4 门仍绿 | `run_all_gates.py` → **ALL GATES GREEN (5 checks)** | pass |
| V5 词表来源可核 | 与 `comparison_registry` 的 id 集合**完全相等**（`only_in_vocab` / `only_in_registry` 皆空） | pass |

判决词：**`question_vocabulary_enforced`**。MDE 不适用（零命、布尔判定）。

## 2 词表（5 条，脚本从 registry 抄，不手写）

| id | 问的是什么 |
|---|---|
| `Q1_adopted_rule_s8` | 采纳规则（nearest 0.20 + h1.5）对 `cells`，`sparse_8` 六条历史带 |
| `Q2_neighbours` | 同一规则在五个邻族，各一条带 |
| `Q3_tier_4x` | 同一规则在 4× 间距档 |
| `Q4_mild_pose` | 温和姿态（nearest 0.10 + h1.0）在三族 |
| `Q5_far_band` | 宽带远端（farthest 0.30 + h1.5），两族 |

新增 id 的规矩（写在文件里）：**必须连同登记它的文档一起加，并同时进 `comparison_registry`**；
本文件 append-only。

## 3 门在做什么、不做什么

- **做**：新文件的 `comparison` 必须四键齐全 **且** `question_id` 在词表内；不在册的名字与
  "没写"同样计违约。词表缺失或读不动 → 检查器 **exit 2**，门直接红——不能静默放行。
- **不做**：不校验 `arm`/`control` 是否写对，也不校验"这个名字配的是不是这组结果"。
  把 Q3 的结果写成 Q1 的 id 照样过门。
- 祖父条款不变：截止时刻之前的 52 个文件仍豁免，447 个节点仍 0 身份。

## 4 这不能证明什么

- 词表拦的是"名字不在册"，拦不住"名字在册但内容错"。**声明正确 ≠ 声明为真**，P6 那类
  "数对因错"仍可能发生。
- 不改变任何历史 delta 的可合并性。
- 词表被人随手追加就能绕过；`add_rule` 靠约定与评审，不靠代码强制。
- 本轮零命、零效应量，不改任何已有数字。

## 5 下一轮

- **RSI 767**（先跑）：第三对带（拟合 `2225000–2245000`、测试 `2250000–2270000`），只报
  **L24** 的 Δ 与区间。下界 > 0 → `third_pair_clears`（748/752/756 的"无稳定优势"须收窄为
  "在 2090–2145k 那对带上不成立"）；门内 → `third_pair_inside_gate`（三对 2:1，样本不足以
  定论，下一步改五对带扫描）。同时记录每对带臂差作描述性协变量（N=3 不做回归）。
- **轴 A 768**：给 `comparison` 加 `blocks` 与 `anchor` 的取值校验（当前 `anchor` 也是自由
  数字，写了 30 也能过），把"四键齐全"升级成"四键可核"。
