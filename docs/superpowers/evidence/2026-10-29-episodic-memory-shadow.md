# EpisodicMemory 影子层证据包

## 基线

本轮只实现设计文档规定的确定性情景记忆影子层，不改变候选控制器、动作选择、模型更新或正式阶段门槛。

- 正式起点：`results/phase2_checkpoint_v1/phase2_start.json`。
- checkpoint SHA-256：`ccfef8030fcc4913bb3e07356d50d7618da1ece5b0817275b95074432271da0e`。
- 独立 manifest SHA-256：`ec80eb383c464959b0c6535321bf5a21f3ffd6a97f93f332239547e42049aed3`。
- 上述哈希与 `results/phase2_checkpoint_v1/generation_report.json` 一致。
- 当前完整测试收集：259 项，收集退出码 0。
- 当前注册清单：8296 个文件。

## 改动文件与职责

新增生产模块：

| 文件 | 职责 |
|---|---|
| `src/viability_agi/episodic_types.py` | 封闭键、来源引用、配置、确定性原子 ID 与规范化摘要 |
| `src/viability_agi/episodic_journal.py` | 同步操作账本、身份校验、可刷新来源解析 |
| `src/viability_agi/episodic_projector.py` | 仅从可见观测与已发生结果生成无绝对坐标的原子 |
| `src/viability_agi/episodic_memory.py` | 因果时间、生命周期、有界强化、召回、checkpoint 与 manifest |
| `src/viability_agi/episodic_rebuild.py` | 仅从权威日志逐字段重建，不在重建中追加事件 |
| `src/viability_agi/episodic_shadow.py` | 只读观察器；生命步号与 segment 跨 episode 单调递增 |

新增测试与工具：

- `tests/episodic_fixtures.py`
- `tests/test_episodic_types.py`
- `tests/test_episodic_journal.py`
- `tests/test_episodic_projector.py`
- `tests/test_episodic_memory.py`
- `tests/test_episodic_rebuild.py`
- `tests/test_episodic_shadow.py`
- `scripts/episodic_mutation_check.py`

既有文件的最小改动：

- `src/viability_agi/episode.py`：只增加可选 `transition_observer` 钩子；默认路径不变，提供观察器时强制要求 episode 来源日志，并在 reset／step 记录落盘后通知观察器。
- `scripts/run_all_gates.py`：子进程输出显式按 UTF-8 解码，避免 Windows 默认 GBK 在摘要中的 Unicode 字符上崩溃。
- `tests/test_gate_scripts.py`：新增真实子进程 UTF-8 回归测试；该测试修复前因 GBK 解码失败而出现 `TypeError`，修复后通过。
- `registered_artifacts.json`：重新登记当前 8296 个文件哈希。此次合法重登记对应的既有生产文件变化只有 `episode.py`；未改写任何冻结结果内容。

未修改 `candidate.py`、冻结世界、正式模型 checkpoint 或 `docs/13`。

## E1—E12 验收映射

| ID | 通过的可执行证据 |
|---|---|
| E1 | `test_episode_key_rejects_absolute_coordinates_and_extra_fields`、`test_episode_key_rejects_free_form_feature_smuggling`；额外坐标或自由字段构造失败 |
| E2 | `test_absolute_translation_does_not_change_the_episode_key`；整体平移后相对键完全一致 |
| E3 | `test_world_scope_is_filtered_before_recall`、`test_life_scope_crosses_worlds_but_not_life_identity` |
| E4 | `test_future_atom_is_rejected`；未来来源被拒绝且修订不前进 |
| E5 | `test_consumed_entity_must_have_been_visible_before_the_action`；不可见实体引用失败 |
| E6 | `test_source_resolver_returns_the_exact_source_record`、`test_canonical_state_and_index_are_stable_and_fully_sourced`；来源哈希可解析到唯一记录，状态与索引保留来源 |
| E7 | `test_one_recall_reinforces_all_returned_atoms_in_one_revision`、`test_access_cannot_extend_ttl_or_revive_forgotten`、`test_access_never_extends_the_registered_validity` |
| E8 | `test_checkpoint_round_trip_is_field_identical`、`test_recomputed_embedded_digest_still_fails_manifest`、`test_checkpoint_requires_manifest_and_matching_journal_head` |
| E9 | `test_reopening_a_journal_under_another_arm_is_refused`、`test_life_scope_crosses_worlds_but_not_life_identity` |
| E10 | `test_rebuild_after_deleting_every_derived_artifact_is_field_identical`、`test_rebuild_does_not_depend_on_mapping_order`、`test_rebuild_leaves_authoritative_logs_byte_identical` |
| E11 | 下节五项受控变异均使目标测试失败，恢复源码后目标测试通过 |
| E12 | `test_shadow_observer_does_not_change_candidate_behavior`；规范化 episode 记录、RNG、模型版本、接受与回滚计数一致；`test_shadow_failures_are_not_swallowed` 证明故障显式传播；`test_life_time_and_segment_index_remain_monotonic_across_episodes` 证明跨 episode 时间边界 |

E1—E12 只构成影子层工程准入证据，不构成智能、行为或持续学习收益证据。

## 受控变异原始输出

命令：

```powershell
.venv\Scripts\python.exe scripts\episodic_mutation_check.py
```

输出：

```text
mutation                                              test fails  restored passes
EpisodeKey accepts absolute coordinate again                True             True
future causal bound removed                                 True             True
invisible consumed entity accepted                          True             True
access cap removed                                          True             True
source hash mismatch accepted                               True             True

EPISODIC MUTATION CHECK PASSED
```

## 全门原始输出

完整测试命令：

```powershell
.venv\Scripts\python.exe -m pytest -q
```

输出末尾：

```text
........................................................................ [ 27%]
........................................................................ [ 55%]
........................................................................ [ 83%]
...........................................                              [100%]
```

退出码为 0；独立收集统计为 259 项。

重登记及全门命令：

```powershell
.venv\Scripts\python.exe scripts\check_registered.py --write
.venv\Scripts\python.exe scripts\run_all_gates.py --replay-extra results/phase1_candidate
```

输出：

```text
froze 8296 files into registered_artifacts.json
[PASS] tests: ........................................................................ [ 83%] | ...........................................                              [100%]
[PASS] replay: rest-seed9.jsonl                 51   True   True     50     0    30.00   | 400/400 episode logs verified and replayed cleanly
[PASS] doc numbers: C+         steps/food ['116.0', '50.8'] -> OK | ALL CONSISTENT
[PASS] registered artifacts: 8296 registered files checked: 0 changed, 0 deleted, 0 new | REGISTERED ARTIFACTS INTACT
[PASS] replay results/phase1_candidate (81 logs): 80/80 episode logs verified and replayed cleanly (1 non-episode files skipped)

ALL GATES GREEN (5 checks)
```

最终独立注册物复核：

```text
8296 registered files checked: 0 changed, 0 deleted, 0 new
REGISTERED ARTIFACTS INTACT
```

## 可重建性与权威日志哈希

重建测试先保存完整 `canonical_state()`、`canonical_index()` 以及 episode／memory 两个权威日志的 SHA-256，再删除包含 checkpoint、manifest 与索引的整个派生目录。`rebuild_from_events(log_paths)` 只读权威日志，验收结果为：

- 重建状态与删除前逐字段相同；
- 重建索引与删除前逐字段相同；
- `source_coverage == 1.0`；
- 重建报告的日志 SHA-256 与删除前一致；
- 颠倒日志映射输入顺序，重建结果不变；
- 重建前后权威日志逐字节相同；
- 即使攻击者重算 episode 哈希链，只要记录哈希与记忆来源引用不匹配，重建仍拒绝。

这些是临时测试夹具上的可执行验收，不是新生成的正式记忆 checkpoint；本轮没有生成正式 `EpisodicMemory` checkpoint。

## 未完成与未授权事项

- 影子召回全部标记 `used_for_action=False`，没有接入动作选择。
- 未测量任何行为收益、在线更新收益、泛化收益或持续自学习收益。
- Step B、pilot、主实验与七条件评测均未启动。
- 未生成新的 `fixN`，未改变 `docs/13` 的预注册门槛。
- 容量、TTL、衰减率、强化上界与召回参数仍属【待标定】；合成测试配置不是生产定值。
- 下一阶段若要让召回影响动作，必须另起预注册与独立消融，不能由本次全门通过推导功能收益。
