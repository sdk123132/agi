# 765 预注册（轴 A）：question_id 变受控词表

- 日期：2026-11-20
- 类型：**预注册（规则层，零新测量）**
- 线：**axisA**
- 上游：757/761（IDENTITY 门）、762 §5（遗留：`question_id` 仍是自由文本）

## 0 登记要素

```
theory_id: none
theory_id_note: 规则层，无理论预测；受 749 的 THEORY-ID 闸约束，显式写 none。
```

## 1 问题

762 的门只检查 `comparison{arm,control,anchor,question_id}` 四键**在不在**。`question_id`
写什么都行——`Q1_adopted_rule_s8`、`Q1`、`myfirstquestion` 都能过门。于是：

- 字段有了，但**键对不上**：两个脚本各写各的命名，聚合时仍然合不起来；
- 这正是 735 病灶的轻量版：身份从"缺失"变成"对不上"，问题没解决，只是更隐蔽。

受控词表的来源是现成的：`results/comparison_registry_20261120.json` 里已有 5 个 id。

## 2 规则（写死）

1. 新建 `configs/axisA_question_vocabulary.json`：
   - `questions`：5 个既有 id（`Q1_adopted_rule_s8`、`Q2_neighbours`、`Q3_tier_4x`、
     `Q4_mild_pose`、`Q5_far_band`），逐条带一句"问的是什么"；
   - `add_rule`：新 id 只能**连同登记它的文档**一起加，且必须同时写进
     `comparison_registry`；本文件 append-only。
2. `scripts/axisA_identity_check.py` 增加取值检查：
   - `comparison` 四键齐全 **且** `question_id ∈ vocabulary` 才算合格；
   - 四键齐但 id 不在词表 → 记为 **`unknown_question`**，**同样计入 violations**；
   - 词表文件缺失或解析失败 → **exit 2**（这是门依赖的装置，不能静默放行）。
3. 祖父条款不变：截止时刻之前的文件仍 `grandfathered`，一个字节不改。

## 3 判据（写死）

**MDE 不适用**：零命、零新效应量，判的是布尔型"这个词表拦不拦得住自造命名"。

- **V1（历史零误伤）**：当前 `results/` 在 `--strict --no-write` 下 **exit 0**、violations 0。
- **V2（自造命名必拦）**：临时目录放一个 `question_id = "Q9_invented"` 的新文件 →
  **恰 1 条违约**，且被归到 `unknown_question`。
- **V3（合法命名放行）**：同一文件换成 `Q1_adopted_rule_s8` → **0 条**。
- **V4（门仍绿）**：`run_all_gates.py` **5 项**全绿。
- **V5（词表来源可核）**：词表的 5 个 id 与 `comparison_registry` 的 `question_id` 集合
  **完全相等**（脚本报告，不在测试里硬依赖 `results/`，因为它是 gitignore 的）。
- 全过 → `question_vocabulary_enforced`；任一不过 → `vocab_gate_broken`。

## 4 这不能证明什么

- 词表拦的是"名字不在册"，拦不住"名字在册但内容错"——把 Q3 的结果写成 Q1 的 id 照样过门。
- 不改变任何历史 delta 的可合并性（272 条仍 0 身份）。
- 词表本身仍可能被后人随手追加；`add_rule` 靠约定与评审，不靠代码强制。

## 5 产物

- `configs/axisA_question_vocabulary.json`
- `scripts/axisA_identity_check.py`（取值检查 + `unknown_question`）
- `tests/test_axisA_identity_check.py`（新增两例）
- `docs/766_结果_轴A_question词表.md`
