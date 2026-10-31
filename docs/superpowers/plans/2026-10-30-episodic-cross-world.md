# Episodic Cross-World Transfer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 验证旧世界真实损伤经 LIFE 情景记忆改善新世界目标段行为的因果收益。

**Architecture:** 为观察器和动作适配器增加默认 WORLD 的 scope 参数；新探针以 LIFE 连续记录两段世界。训练段双臂均无动作适配器，目标段只有 A1 开启召回，统计只取目标段。

**Tech Stack:** Python、pytest、既有情景记忆与配对 bootstrap。

## Global Constraints

- 不改冻结 checkpoint、记忆配置、生产几何 veto 或 `docs/13`。
- pilot 种子 640000/641000 起 20 对；formal 种子 642000/643000 起，最大 240 对。
- 不初始化 Git、不提交、不使用子代理；数值与裁决只采用实际输出。

### Task 1: LIFE 作用域接口

**Files:** `src/viability_agi/episodic_shadow.py`、`src/viability_agi/episodic_action.py`、`tests/test_episodic_shadow.py`、`tests/test_episodic_action.py`

- [ ] 写失败测试：LIFE 观察器写入 LIFE 原子；LIFE 适配器在不同 world_seed 召回同键旧原子；默认 WORLD 行为不变。
- [ ] 运行两文件测试并确认因缺少 scope 参数失败。
- [ ] 增加 `scope: Scope = Scope.WORLD`，保存为实例字段并在 ingest/recall 使用。
- [ ] 重跑两文件与完整情景记忆测试，确认通过。

### Task 2: 连续生命迁移探针

**Files:** `scripts/episodic_cross_world_probe.py`、`tests/test_episodic_cross_world_probe.py`、`docs/superpowers/specs/2026-10-30-episodic-cross-world-preregistration.md`

- [ ] 写失败测试：训练段无适配器、目标段仅 A1 有 LIFE 适配器；目标统计排除训练段；训练轨迹等价；非空目录拒绝覆盖。
- [ ] 确认模块不存在导致失败。
- [ ] 实现 `run_life()`、参与门和 CLI；每段独立日志，同一 journal/resolver/memory 连续，输出训练与目标审计。
- [ ] 专项测试通过后冻结预注册。

### Task 3: pilot、formal 与证据

**Files:** `results/episodic_cross_world_*`、`docs/superpowers/evidence/2026-10-30-episodic-cross-world.md`

- [ ] 运行 20 对 pilot；训练损伤、目标 A0 损伤、目标 A1 LIFE 否决三门均通过才运行 formal。
- [ ] 用 `required_worlds()` 计算 formal 对数，冻结种子区间后连续运行；不完整分片不得合并。
- [ ] 合并时用断言检查种子、全部回放和哈希链；按阈值输出 BENEFIT／BELOW_REGISTERED_BENEFIT／INDETERMINATE。
- [ ] 跑变异、完整测试、登记与五道门；证据明确“仅限无几何反射消融”。
