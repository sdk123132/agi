# Episodic Action Engagement Probe Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 测量无几何危险反射的消融控制器中，真实损伤经历经情景记忆召回后能否减少后续损伤。

**Architecture:** 新探针复用现有双臂 runner 与统计函数，以探针内控制器子类同时关闭两臂几何 veto；A1 唯一增加动作记忆。独立 pilot 先检查参与度，只有 A0 有损伤且 A1 有否决才允许正式功效运行。

**Tech Stack:** Python、pytest、既有 ViabilityEnv／JsonlEventLog／EpisodicActionMemory。

## Global Constraints

- 不修改生产 `candidate.py`、冻结 checkpoint、记忆配置或 `docs/13`。
- pilot 种子 `630000—630019`；formal 从 `631000` 起；horizon 300；最大 240 对。
- 不初始化 Git、不提交、不使用子代理；所有结论必须来自实际运行输出。

---

### Task 1: 可参与双臂探针

**Files:**
- Create: `scripts/episodic_action_engagement_probe.py`
- Create: `tests/test_episodic_action_engagement_probe.py`
- Create: `docs/superpowers/specs/2026-10-30-episodic-action-engagement-preregistration.md`

**Interfaces:**
- Consumes: `scripts.episodic_action_probe.run_arm()` 的依赖与 `summarise()` 统计口径。
- Produces: `WithoutGeometricHazardVeto`、`run_arm(checkpoint, arm, seed, horizon, out)`、`main()`。

- [ ] **Step 1: 写失败测试**

```python
def test_geometric_veto_is_disabled_only_by_the_probe_controller():
    agent = WithoutGeometricHazardVeto()
    assert agent._lands_in_danger(observation_with_hazard, 0) is False

def test_a0_has_no_action_adapter_and_a1_does(...):
    # 检查双臂除 episodic_action_memory 外 checkpoint、冻结状态和世界一致
    ...
```

- [ ] **Step 2: 验证测试失败**

Run: `.venv\Scripts\python.exe -m pytest tests/test_episodic_action_engagement_probe.py -q`
Expected: FAIL，探针模块或控制器尚不存在。

- [ ] **Step 3: 最小实现**

```python
class WithoutGeometricHazardVeto(Candidate):
    def _lands_in_danger(self, observation, index):
        return False
```

runner 复用既有记忆与回放接口，输出 `summary.json`，协议显式写入 `geometric_hazard_veto=False` 和 `condition="p_hazard_without_geometric_veto"`。

- [ ] **Step 4: 验证测试通过并冻结预注册**

Run: `.venv\Scripts\python.exe -m pytest tests/test_episodic_action_engagement_probe.py tests/test_episodic_action_probe.py -q`
Expected: PASS。预注册写入种子、终点、阈值、CI、功效和停止规则。

### Task 2: 独立 pilot 与正式裁决

**Files:**
- Create: `results/episodic_action_engagement_pilot_v1/summary.json`
- Create: `docs/superpowers/evidence/2026-10-30-episodic-action-engagement.md`

**Interfaces:**
- Consumes: Task 1 的 CLI。
- Produces: 参与度摘要、是否允许 formal 的机器判定。

- [ ] **Step 1: 运行 pilot**

Run: `.venv\Scripts\python.exe scripts/episodic_action_engagement_probe.py --mode pilot --seed-start 630000 --n 20 --out results/episodic_action_engagement_pilot_v1`
Expected: 20 对完整产物；若命令超时，仅用不重叠的新子目录续跑并合并，不混入不完整目录。

- [ ] **Step 2: 执行参与门**

只有 `A0_total_damage_events > 0` 且 `A1_total_vetoes > 0` 才计算 formal 数量并运行；否则明确停止，不给收益标签。

- [ ] **Step 3: 如获准则运行 formal**

数量由 `required_worlds(pilot_paired_sd, 0.05, 240)` 计算，从 631000 连续运行；保存精确参数和 `verdict`。若未获准，证据文件记录停止及所有原始数字。

### Task 3: 最终复核

**Files:**
- Modify: `docs/superpowers/evidence/2026-10-30-episodic-action-engagement.md`
- Modify: `registered_artifacts.json`

- [ ] **Step 1: 运行相关测试与既有变异检查**

Run: `.venv\Scripts\python.exe -m pytest -q`
Run: `.venv\Scripts\python.exe scripts/episodic_action_mutation_check.py`
Run: `.venv\Scripts\python.exe scripts/episodic_mutation_check.py`
Expected: 全部通过。

- [ ] **Step 2: 登记并跑五道门**

Run: `.venv\Scripts\python.exe scripts/check_registered.py --write`
Run: `.venv\Scripts\python.exe scripts/run_all_gates.py --replay-extra results/phase1_candidate`
Expected: `ALL GATES GREEN (5 checks)`，以实际输出为准。

- [ ] **Step 3: 证据收尾**

记录测试数、pilot／formal 实测结果、审计状态、停止或裁决理由，以及“仅适用于无几何反射消融控制器”的边界。
