# Episodic Action Recall Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不覆盖实际动作、不破坏既有候选状态的前提下，让可追溯的历史损伤原子能够否决重复危险动作，并以独立消融验证机制因果。

**Architecture:** 新增单世界 `EpisodicActionMemory` 适配器，在候选 `_allowed_actions()` 内、几何 veto 之后过滤动作。`EpisodicMemory.recall()` 增加显式动作读取标记，重建器重放同一事件语义；默认不安装适配器，既有路径逐行为不变。

**Tech Stack:** Python 3、dataclasses、既有 EpisodicMemory／JsonlEventLog、pytest；不新增依赖。

## Global Constraints

- 工作目录固定为 `C:\Users\MR\Desktop\论文\11_具身自学习AGI`；项目非 Git 仓库，不初始化 Git、不 commit、不使用 Agent。
- 严格 Read→Edit；每项生产改动先写失败测试并实际观察失败。
- 不保存绝对坐标，不读世界真值，不修改模型接受／回滚、RNG、训练预算或 `docs/13`。
- 首轮只交付 F1—F8 与工程门；不运行七条件、Step B、pilot 或主实验。
- `candidate.py` 属注册文件，合法改动完成后重新登记，并披露该既有文件变化。

---

### Task 1: 动作读取语义与可重建性

**Files:**
- Modify: `src/viability_agi/episodic_memory.py`
- Modify: `src/viability_agi/episodic_rebuild.py`
- Test: `tests/test_episodic_memory.py`, `tests/test_episodic_rebuild.py`

**Interfaces:**
- `recall(..., used_for_action: bool = False)` 保持既有调用兼容。
- 动作读取写 `action_recalled` 且 `used_for_action=True`；重建器必须重放并核对来源引用。

- [ ] 写失败测试：动作读取事件为 `action_recalled`，载荷含真实原子引用与 `used_for_action=True`；影子读取仍写 `shadow_recalled`。
- [ ] 运行目标测试，确认因缺少参数／事件类型失败。
- [ ] 最小修改 `recall()`，只增加布尔参数、事件类型和标记；强化与排序不变。
- [ ] 写重建失败测试：含动作读取的账本删除派生物后逐字段重建；将动作读取改标为影子读取必须失败。
- [ ] 在重建器增加 `action_recalled` 分支并要求标记为 True，调用同一 `recall()`。
- [ ] 运行 `pytest tests/test_episodic_memory.py tests/test_episodic_rebuild.py -q`，必须全绿。

### Task 2: 精确损伤查询与最小适配器

**Files:**
- Create: `src/viability_agi/episodic_action.py`
- Test: `tests/test_episodic_action.py`

**Interfaces:**
- `damage_query(previous, action, hazard, body, config) -> EpisodeKey` 复用投影器的距离带和扇区函数，结果固定 `DAMAGE／DAMAGED`。
- `EpisodicActionMemory(memory, world_seed, body_key).filter_actions(observation, actions, allowed, current_step_in_life) -> list[int]`。
- 无可见危险、无召回或无安全替代时不减少允许集合。

- [ ] 写失败测试：既往合法损伤使危险动作被否决并保留安全替代；无记忆时集合不变。
- [ ] 参数化写隔离测试：跨世界、未来、过期、非 ACTIVE、不同 BodyKey、不同距离带／扇区均不影响集合。
- [ ] 写全危险回退测试：所有允许动作均召回损伤时返回原集合。
- [ ] 运行测试，确认模块不存在而失败。
- [ ] 实现纯查询与适配器；只传当前 observation、action、最近可见 hazard 和固定 BodyKey，不读取环境。
- [ ] 运行 `pytest tests/test_episodic_action.py -q`，必须全绿。

### Task 3: 候选内集成与默认行为等价

**Files:**
- Modify: `src/viability_agi/candidate.py`
- Test: `tests/test_episodic_action.py`, `tests/test_episodic_shadow.py`, `tests/test_candidate.py`

**Interfaces:**
- `ViabilityCandidate(..., episodic_action_memory=None)`；`build_candidate` 通过 `**overrides` 传递。
- checkpoint loader 对旧正式 checkpoint 设置 `candidate.episodic_action_memory = None`。

- [ ] 写失败集成测试：候选在合法损伤经验下改选安全动作，去适配器对照保持原动作。
- [ ] 确认失败原因是构造器不接受 `episodic_action_memory`。
- [ ] 构造器只保存可选适配器；在 `_allowed_actions()` 几何 safe 过滤后、饱腹与旅费规则前调用适配器。
- [ ] loader 显式设置 None，避免旧 checkpoint 缺属性。
- [ ] 运行新集成测试及既有候选、影子测试，必须全绿。
- [ ] 用同种子独立候选比较无适配器 episode 记录、RNG、模型版本、接受与回滚，保持既有 E12 断言不变。

### Task 4: 决策来源与动作一致性

**Files:**
- Modify: `src/viability_agi/episodic_action.py`
- Test: `tests/test_episodic_action.py`, `tests/test_episodic_rebuild.py`

**Interfaces:**
- 适配器 `decision_events` 提供只读元组，每项含查询键、动作索引、来源原子 ID、是否否决和输入允许集合。
- 实际动作仍只由候选 `_select()` 产生；适配器没有 `act()`。

- [ ] 写失败测试：一次改变动作的过滤能解析到唯一来源原子，事件引用与 `action_recalled` 一致。
- [ ] 写失败测试：适配器无 `act()`；候选执行动作、`_pending[1]` 与 episode 日志动作一致。
- [ ] 实现不可变决策记录；不得在适配器中设置候选 `_pending` 或调用 RNG／模型。
- [ ] 重跑动作、候选、重建测试，必须全绿。

### Task 5: 受控变异、全门与证据

**Files:**
- Create: `scripts/episodic_action_mutation_check.py`
- Create: `docs/superpowers/evidence/2026-10-30-episodic-action-recall.md`

**Interfaces:**
- 变异分别破坏精确键过滤、安全替代回退、动作读取标记；每项目标测试失败后恢复通过。

- [ ] 写变异脚本，使用 `try/finally` 恢复源码；目标为机制本体而非测试调用形式。
- [ ] 运行变异脚本，三项均须 `test fails=True, restored passes=True`。
- [ ] 运行完整 `pytest -q`、既有 `episodic_mutation_check.py` 和五道门。
- [ ] 仅在全绿后执行 `check_registered.py --write`，再跑五道门与独立 `check_registered.py`。
- [ ] 证据包记录 F1—F8 映射、原始输出、变更文件、重登记范围；明确未测行为收益、未启动 Step B／pilot／主实验。
