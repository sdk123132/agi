# Episodic Counterevidence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让新世界安全经验抵消旧世界危险迁移，并用独立种子重新裁决跨世界收益。

**Architecture:** 投影器增加 DAMAGE/NO_EFFECT 原子；适配器以显式 counterevidence 开关召回双侧证据并执行净支持度门控。默认 WORLD 行为不变，跨世界探针显式开启新机制。

**Tech Stack:** Python、pytest、既有情景记忆、配对 bootstrap。

## Global Constraints

- 不改冻结 checkpoint、既有统计阈值或 `docs/13`。
- 不复用上一轮 formal 种子作为修复确认；新 pilot 与 formal 相互隔离。
- 不初始化 Git、不提交、不使用子代理；所有结果来自实际运行。

### Task 1: 安全反例投影

- [ ] 在 `tests/test_episodic_projector.py` 写失败测试：危险可见且未受伤生成 DAMAGE/NO_EFFECT，危险不可见不生成伪反例，受伤仍生成 DAMAGED。
- [ ] 运行确认失败，再修改 `episodic_projector.py` 并升版本 v2。
- [ ] 跑投影、影子与重建测试。

### Task 2: 净支持度动作门控

- [ ] 在 `tests/test_episodic_action.py` 写失败测试：一条损伤不否决、两条损伤否决、等量安全取消、损伤多于安全才否决、默认 WORLD 不变。
- [ ] 确认失败后给 `EpisodicActionMemory` 增加显式参数与双侧审计字段。
- [ ] 跑动作、候选接入和既有探针测试；增加针对忽略反例的变异检查。

### Task 3: 独立跨世界确认

- [ ] 跨世界探针显式开启反例与两条损伤门槛；预注册 pilot 训练/目标种子 644000/645000，formal 646000/647000。
- [ ] 运行 20 对 pilot；参与门通过后按原公式冻结最多 240 对 formal。
- [ ] 合并时验证训练动作等价、种子连续、全部回放与哈希链；输出正式裁决。
- [ ] 跑完整测试、变异和五道门，证据明确机制边界与任何失败。
