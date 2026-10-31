# 情景记忆动作召回证据包

## 范围与结论

本轮交付默认关闭的 `EpisodicActionMemory` 最小决策适配器。它只使用同世界、同生命、同身体键、同相对几何的既往 `DAMAGED` 原子，在存在替代动作时否决重复动作。

**当前结论仅为 F1—F8 机制因果与工程验收通过；没有测量外部行为收益。** 未运行 `p_hazard` 行为探针、七条件、Step B、pilot 或主实验。

## 改动文件

- 新增 `src/viability_agi/episodic_action.py`：精确损伤查询、动作过滤、安全回退与不可变决策记录。
- 修改 `src/viability_agi/episodic_memory.py`：`recall(..., used_for_action=False)`，动作读取写 `action_recalled` 和真实来源引用。
- 修改 `src/viability_agi/episodic_rebuild.py`：动作读取与影子读取分别重放，事件类型和动作标记不一致即拒绝。
- 修改 `src/viability_agi/candidate.py`：默认 None 的可选适配器，在几何 veto 后参与允许动作过滤；旧 checkpoint loader 显式设 None。
- 新增 `tests/test_episodic_action.py`，扩展记忆与重建测试。
- 新增 `scripts/episodic_action_mutation_check.py`。
- 新增本设计与实施计划，并重新登记 8296 个注册文件哈希；既有正式结果内容未改写。

## F1—F8 验收映射

| ID | 实测证据 |
|---|---|
| F1 | `test_prior_damage_vetoes_only_the_repeated_action`、`test_candidate_uses_the_adapter_inside_action_filtering` |
| F2 | `test_no_prior_damage_keeps_the_allowed_set` 及无适配器既有候选回归 |
| F3 | 世界、未来、过期、FORGOTTEN、BodyKey、相对几何参数化测试；生命／臂身份由记忆 ingest 既有测试拒绝 |
| F4 | `test_all_repeatedly_dangerous_actions_fall_back_to_the_original_set` |
| F5 | 完整候选与影子测试通过；既有 400/400 与 80/80 回放通过 |
| F6 | 集成测试断言 `adapted._actions[adapted._pending[1]] == adapted.act(current)`；适配器没有 `act()` |
| F7 | `test_action_veto_has_unique_source_and_does_not_replace_the_policy` 核对来源哈希、原子引用与 `action_recalled` |
| F8 | 三项受控变异均使目标测试失败，恢复后通过；动作读取可删除派生物后逐字段重建 |

## 受控变异原始输出

```text
mutation                                              test fails  restored passes
exact episode-key matching removed                          True             True
safe-alternative fallback removed                           True             True
action input marked as shadow only                          True             True

EPISODIC ACTION MUTATION CHECK PASSED
```

既有影子层五项变异也重新通过：

```text
EPISODIC MUTATION CHECK PASSED
```

## 完整测试与全门

当前收集测试 272 项，收集退出码 0。完整 `pytest -q` 退出码 0。

```text
froze 8296 files into registered_artifacts.json
[PASS] tests: ........................................................................ [ 79%] | ........................................................                 [100%]
[PASS] replay: rest-seed9.jsonl                 51   True   True     50     0    30.00   | 400/400 episode logs verified and replayed cleanly
[PASS] doc numbers: C+         steps/food ['116.0', '50.8'] -> OK | ALL CONSISTENT
[PASS] registered artifacts: 8296 registered files checked: 0 changed, 0 deleted, 0 new | REGISTERED ARTIFACTS INTACT
[PASS] replay results/phase1_candidate (81 logs): 80/80 episode logs verified and replayed cleanly (1 non-episode files skipped)

ALL GATES GREEN (5 checks)
```

## 后续冻结要求

行为探针前仍须单独冻结：正式种子段、独立 pilot、最小可辨效应、算力上限、存活非劣界与统计脚本。不得根据点估计方向加样本或改主终点。机制测试中的合成损伤不代表现实世界中的收益。
