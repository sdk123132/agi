# LivingMemory Deterministic Episodic Memory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不改变任何动作与模型更新的前提下，交付一个来源完整、跨世界结构性隔离、可逐字段重建的 `EpisodicMemory` 只读影子层。

**Architecture:** 原始 episode 日志与独立记忆操作账本是权威输入；封闭类型投影出无绝对坐标的原子，生命周期、访问强化和召回均为确定性派生。影子观察器只接收已完成事件，独立保存快照与索引，并能删除全部派生物后从事件重建。

**Tech Stack:** Python 3、标准库 dataclasses／enum／json／hashlib／pathlib、既有 `JsonlEventLog`、pytest；不新增第三方依赖。

## Global Constraints

- 工作目录固定为 `C:\Users\MR\Desktop\论文\11_具身自学习AGI`；命令均从该目录执行。
- 项目不是 Git 仓库：不得初始化 Git、不得执行 commit；每个任务以目标测试、既有注册物零漂移和变更文件清单作为检查点。
- 不使用 Agent 子代理；由当前执行者按任务顺序完成并逐任务审查。
- M011 未收口或既有测试为红时，停止在 Task 0，不写 `EpisodicMemory` 代码。
- 既有 `EVENT_SCHEMA_VERSION = 1` 不变；记忆事件只写独立账本，不塞入 episode 日志。
- 不修改 `candidate.py` 的动作、学习、`reset()`、`freeze()`、RNG 或正式 checkpoint 结构。
- 第一版只启用 `WORLD／LIFE`；不实现 `GLOBAL`、跨生命或跨臂记忆。
- `world_seed` 只作来源与 scope 过滤，不作相似度、泛化或排序特征。
- 所有容量、TTL、衰减率、强化上界、召回数量与分桶阈值均为【待标定】；生产构造函数不得给它们默认值，测试值只算合成夹具。
- 首版同步写入；不使用异步队列、LLM、Embedding、FAISS、SQLite 或随机 UUID。
- 不跑七条件评测、Step B、pilot、主实验，不生成 `fixN`，不宣称智能收益。
- 配套设计：`docs/superpowers/specs/2026-10-29-livingmemory-episodic-memory-design.md`。

## File Structure

| 文件 | 责任 |
|---|---|
| `src/viability_agi/episodic_types.py` | 封闭键、来源、原子、配置、规范化摘要；不读文件 |
| `src/viability_agi/episodic_journal.py` | 同步操作账本、身份隔离、原始来源解析 |
| `src/viability_agi/episodic_projector.py` | 从可见观测与已发生结果构造原子；纯函数 |
| `src/viability_agi/episodic_memory.py` | 修订、生命周期、有界强化、scope 过滤、召回、快照 |
| `src/viability_agi/episodic_rebuild.py` | 只从权威日志重建状态与索引 |
| `src/viability_agi/episodic_shadow.py` | 只读观察器；把 episode 事件投影到独立存储 |
| `src/viability_agi/episode.py` | 仅增加可选观察器钩子；默认路径逐行为不变 |
| `tests/episodic_fixtures.py` | 合成观测、来源与测试配置 |
| `tests/test_episodic_types.py` | 类型封闭性、坐标拒绝、序列化 |
| `tests/test_episodic_journal.py` | 末次写入可读回、哈希链、双臂隔离 |
| `tests/test_episodic_projector.py` | 平移不变性、传感器边界、确定性原子 |
| `tests/test_episodic_memory.py` | 因果、生命周期、强化、召回与 checkpoint |
| `tests/test_episodic_rebuild.py` | 删除派生物后的逐字段重建 |
| `tests/test_episodic_shadow.py` | 真实候选上的行为等价与故障显式传播 |
| `scripts/episodic_mutation_check.py` | 受控破坏关键机制并证明测试能抓住 |
| `docs/superpowers/evidence/2026-10-29-episodic-memory-shadow.md` | 最终命令、原始输出、变更文件与未授权事项 |

---

### Task 0: 前置基线与边界确认

**Files:**
- Read: `docs/21_主脑与DeepSeek对话.md`
- Read: `results/phase2_checkpoint_v1/`
- Test: existing suite only

**Interfaces:**
- Consumes: 已验收的 M011 与可用测试基线。
- Produces: 允许开始 Task 1 的明确基线；不产生新代码或实验结果。

- [ ] **Step 1: 确认 M011 与正式 checkpoint 状态**

Read the final M011 entry and inspect `results/phase2_checkpoint_v1/`. The directory must contain the checkpoint and its independent manifest; the reported lineage tests must be green. If M011 is absent or says the suite is red, stop here.

- [ ] **Step 2: 跑既有完整测试**

Run:

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Expected: exit code 0 and all tests pass. Any red test returns work to M011; do not rename, skip or `xfail` it.

- [ ] **Step 3: 跑既有全门并记录基线**

Run:

```powershell
.venv\Scripts\python.exe scripts\run_all_gates.py --replay-extra results/phase1_candidate
```

Expected: `ALL GATES GREEN`; replay counts are read from actual output, not copied from an earlier report.

- [ ] **Step 4: 建立任务检查点**

Record the exact test summary, gate summary and current M011 checkpoint SHA-256 in the eventual evidence document. No source file is changed in this task.

---

### Task 1: 封闭类型、来源与规范化摘要

**Files:**
- Create: `src/viability_agi/episodic_types.py`
- Create: `tests/episodic_fixtures.py`
- Create: `tests/test_episodic_types.py`

**Interfaces:**
- Consumes: only Python standard library.
- Produces（接口声明，方法体由本任务的实现步骤给出）:

```text
class Scope(str, Enum): WORLD = "world"; LIFE = "life"
class LifecycleState(str, Enum):
    ACTIVE = "active"; DORMANT = "dormant"; SUPERSEDED = "superseded"
    EXPIRED = "expired"; FORGOTTEN = "forgotten"
class RelationType(str, Enum): MOVE = "move"; FORAGE = "forage"; DAMAGE = "damage"
class OutcomeType(str, Enum):
    MOVED = "moved"; BLOCKED = "blocked"; ATE = "ate"
    DAMAGED = "damaged"; NO_EFFECT = "no_effect"

@dataclass(frozen=True)
class BodyKey:
    stride_class: int
    move_cost_band: int
    passive_cost_band: int
    interaction_radius_band: int

@dataclass(frozen=True)
class EpisodeKey:
    relation: RelationType
    distance_band: int | None
    sector_delta: int | None
    body: BodyKey
    outcome: OutcomeType
    def to_dict(self) -> dict[str, object]
    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "EpisodeKey"

@dataclass(frozen=True)
class SourceRef:
    arm_id: str
    life_id: str
    segment_index: int
    step: int
    step_in_life: int
    world_seed: int
    source_log_id: str
    source_event_id: int
    source_record_hash: str

@dataclass(frozen=True)
class EpisodicAtom:
    atom_id: str
    source: SourceRef
    scope: Scope
    key: EpisodeKey
    valid_from: int
    valid_to: int | None
    memory_revision: int
    projector_version: str
    lifecycle: LifecycleState
    base_importance: float

@dataclass(frozen=True)
class EpisodicConfig:
    distance_band_edges: tuple[float, ...]
    ttl_steps: dict[RelationType, int | None]
    importance_decay_per_step: float
    access_decay_per_step: float
    access_credit_cap: float
    dormant_below: float
    top_k: int

def config_to_dict(config: EpisodicConfig) -> dict[str, object]
def config_from_dict(payload: dict[str, object]) -> EpisodicConfig
def canonical_digest(payload: dict[str, object]) -> str
def deterministic_atom_id(source: SourceRef, key: EpisodeKey) -> str
```

- [ ] **Step 1: 写坐标注入与未声明字段的失败测试**

```python
import pytest
from viability_agi.episodic_types import EpisodeKey
from episodic_fixtures import key_payload

def test_episode_key_rejects_absolute_coordinates_and_extra_fields():
    payload = key_payload()
    payload["x"] = 12.5
    with pytest.raises(ValueError, match="unknown fields"):
        EpisodeKey.from_dict(payload)

def test_episode_key_rejects_free_form_feature_smuggling():
    payload = key_payload()
    payload["features"] = {"relative_position": [1.0, 2.0]}
    with pytest.raises(ValueError, match="unknown fields"):
        EpisodeKey.from_dict(payload)
```

- [ ] **Step 2: 运行测试并确认因模块不存在而失败**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_types.py -q
```

Expected: FAIL during collection with `ModuleNotFoundError` for `viability_agi.episodic_types`.

- [ ] **Step 3: 实现严格反序列化与确定性 ID**

Implement every interface exactly. The core validation must be equivalent to:

```python
@classmethod
def from_dict(cls, payload: dict[str, object]) -> "EpisodeKey":
    allowed = {"relation", "distance_band", "sector_delta", "body", "outcome"}
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValueError(f"unknown fields in EpisodeKey: {unknown}")
    body_payload = payload["body"]
    if not isinstance(body_payload, dict):
        raise TypeError("body must be a dict")
    body_allowed = {
        "stride_class", "move_cost_band", "passive_cost_band", "interaction_radius_band"
    }
    body_unknown = sorted(set(body_payload) - body_allowed)
    if body_unknown:
        raise ValueError(f"unknown fields in BodyKey: {body_unknown}")
    return cls(
        relation=RelationType(payload["relation"]),
        distance_band=payload["distance_band"],
        sector_delta=payload["sector_delta"],
        body=BodyKey(**{name: int(body_payload[name]) for name in sorted(body_allowed)}),
        outcome=OutcomeType(payload["outcome"]),
    )
```

Use canonical JSON with `sort_keys=True`, `separators=(",", ":")` and `ensure_ascii=False` for `canonical_digest`. Build `deterministic_atom_id` from the complete `SourceRef` and `EpisodeKey` dictionaries with SHA-256. `config_to_dict` must encode `ttl_steps` with relation string values as keys; `config_from_dict` must reject unknown fields and rebuild the enum-keyed dictionary. These two functions are the only supported configuration serialization path.

Add this fixture:

```python
def key_payload():
    return {
        "relation": "forage",
        "distance_band": 1,
        "sector_delta": 0,
        "body": {
            "stride_class": 0,
            "move_cost_band": 1,
            "passive_cost_band": 1,
            "interaction_radius_band": 1,
        },
        "outcome": "ate",
    }
```

- [ ] **Step 4: 运行类型测试并确认通过**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_types.py -q
```

Expected: `2 passed`.

- [ ] **Step 5: 任务检查点**

Run:

```powershell
.venv\Scripts\python.exe scripts\check_registered.py
```

Expected: registered artifacts intact. Record only these created files: `episodic_types.py`, `episodic_fixtures.py`, `test_episodic_types.py`.

---

### Task 2: 同步操作账本与来源解析

**Files:**
- Create: `src/viability_agi/episodic_journal.py`
- Create: `tests/test_episodic_journal.py`
- Modify: `tests/episodic_fixtures.py`

**Interfaces:**
- Consumes: `JsonlEventLog`, `SourceRef`, `canonical_digest`.
- Produces（接口声明，方法体由本任务的实现步骤给出）:

```text
class EpisodicJournal:
    def __init__(self, path: Path, *, arm_id: str, life_id: str, projector_version: str)
    def append(self, event_type: str, step_in_life: int, payload: dict[str, object],
               revision_before: int, revision_after: int) -> EventRecord
    def read(self) -> list[dict[str, object]]
    def verify(self) -> bool

class SourceResolver:
    def __init__(self, log_paths: dict[str, Path])
    def resolve(self, source: SourceRef) -> dict[str, object]
```

- [ ] **Step 1: 写末次写入与双臂隔离测试**

```python
import json
import pytest
from viability_agi.episodic_journal import EpisodicJournal

def test_last_synchronous_append_is_readable_and_chained(tmp_path):
    journal = EpisodicJournal(tmp_path / "arm-a.jsonl", arm_id="a", life_id="life", projector_version="p1")
    first = journal.append("world_started", 0, {"world_seed": 7}, 0, 1)
    second = journal.append("shadow_recalled", 1, {"used_for_action": False}, 1, 2)
    records = journal.read()
    assert records[-1]["record_hash"] == second.record_hash
    assert records[-1]["previous_hash"] == first.record_hash
    assert journal.verify()

def test_reopening_a_journal_under_another_arm_is_refused(tmp_path):
    path = tmp_path / "shared.jsonl"
    EpisodicJournal(path, arm_id="a", life_id="life", projector_version="p1")
    with pytest.raises(ValueError, match="identity mismatch"):
        EpisodicJournal(path, arm_id="b", life_id="life", projector_version="p1")
```

- [ ] **Step 2: 确认失败**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_journal.py -q
```

Expected: collection FAIL with `ModuleNotFoundError` for `episodic_journal`.

- [ ] **Step 3: 实现同步追加与身份校验**

Construct the underlying log as:

```python
self._log = JsonlEventLog(
    path,
    agent_id=f"episodic-{arm_id}",
    environment_id=life_id,
    environment_version=projector_version,
)
existing = self._log.read()
if any(
    record["agent_id"] != f"episodic-{arm_id}"
    or record["environment_id"] != life_id
    or record["environment_version"] != projector_version
    for record in existing
):
    raise ValueError("journal identity mismatch")
if existing and not self._log.verify():
    raise ValueError("journal hash chain is invalid")
```

`append` must add `revision_before／revision_after` to the payload, call the existing synchronous `JsonlEventLog.append`, then read the final record back and require its `record_hash` to equal the returned record. Raise `OSError` on mismatch. `SourceResolver` must verify every input log before building an index keyed by `(log_id, event_id)`. Its terminal source check is:

```python
record = self._records.get((source.source_log_id, source.source_event_id))
if record is None:
    raise ValueError("source event is missing")
if record["record_hash"] != source.source_record_hash:
    raise ValueError("source_record_hash mismatch")
return record
```

- [ ] **Step 4: 确认测试通过**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_journal.py -q
```

Expected: `2 passed`.

- [ ] **Step 5: 任务检查点**

Run both new test files and `scripts/check_registered.py`. Expected: all new tests pass and registered artifacts remain intact.

---

### Task 3: 确定性投影与传感器边界

**Files:**
- Create: `src/viability_agi/episodic_projector.py`
- Create: `tests/test_episodic_projector.py`
- Modify: `tests/episodic_fixtures.py`

**Interfaces:**
- Consumes: `Observation`, `Action`, `SourceRef`, `BodyKey`, `EpisodicConfig`.
- Produces（接口声明，方法体由本任务的实现步骤给出）:

```text
PROJECTOR_VERSION = "episodic-projector-v1"

def project_transition(
    previous: Observation,
    action: Action,
    current: Observation,
    info: dict[str, object],
    source: SourceRef,
    scope: Scope,
    body: BodyKey,
    config: EpisodicConfig,
) -> EpisodicAtom | None
```

- [ ] **Step 1: 写平移不变性与传感器外引用测试**

Add fixtures that build `Observation` with explicit `position／energy／integrity／step／alive／visible_resources／visible_hazards`, then write:

```python
import pytest
from viability_agi.environment import Action, ObservedEntity
from viability_agi.episodic_projector import project_transition
from viability_agi.episodic_types import Scope
from episodic_fixtures import body, config, observation, source

def test_absolute_translation_does_not_change_the_episode_key():
    before = observation(
        position=(2.0, 2.0),
        resources=(ObservedEntity("food", "resource", 3.0, 2.0, 25.0),),
    )
    after = observation(position=(3.0, 2.0), step=1)
    shifted_before = observation(
        position=(12.0, 22.0),
        resources=(ObservedEntity("food", "resource", 13.0, 22.0, 25.0),),
    )
    shifted_after = observation(position=(13.0, 22.0), step=1)
    first = project_transition(
        before, Action.move(1.0, 0.0), after, {}, source(), Scope.WORLD, body(), config()
    )
    second = project_transition(
        shifted_before,
        Action.move(1.0, 0.0),
        shifted_after,
        {},
        source(),
        Scope.WORLD,
        body(),
        config(),
    )
    assert first.key == second.key

def test_consumed_entity_must_have_been_visible_before_the_action():
    before = observation(position=(2.0, 2.0), resources=())
    after = observation(position=(2.0, 2.0), step=1, energy=75.0)
    with pytest.raises(ValueError, match="not visible"):
        project_transition(
            before,
            Action.forage(),
            after,
            {"consumed_resource_id": "hidden", "energy_gained": 25.0},
            source(),
            Scope.WORLD,
            body(),
            config(),
        )
```

- [ ] **Step 2: 确认失败**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_projector.py -q
```

Expected: collection FAIL with `ModuleNotFoundError` for `episodic_projector`.

- [ ] **Step 3: 实现纯投影器**

Use only `previous.visible_resources／visible_hazards` to select the nearest relevant entity. Compute relative `dx／dy`, convert distance to `distance_band` using caller-supplied edges, and compute `sector_delta` from action bearing versus entity bearing without retaining `x／y`. The visibility guard must appear in the mechanism body exactly as:

```python
entity_id = info.get("consumed_resource_id")
visible_ids = {entity.entity_id for entity in previous.visible_resources}
if entity_id is not None and entity_id not in visible_ids:
    raise ValueError(f"consumed entity {entity_id!r} was not visible")
```

Set `valid_from=source.step_in_life`; derive `valid_to` from `config.ttl_steps[relation]`; set `memory_revision=0`, `projector_version=PROJECTOR_VERSION`, `lifecycle=ACTIVE`, and `base_importance=1.0`. Generate the ID with `deterministic_atom_id`. Return `None` only when the transition has no visible, registered episodic relation; never read environment truth to fill it.

- [ ] **Step 4: 确认测试通过**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_projector.py -q
```

Expected: `2 passed`.

- [ ] **Step 5: 任务检查点**

Run all three new test files. Expected: `6 passed`. Confirm no existing file except the shared test fixture changed.

---

### Task 4: 因果、生命周期、强化与召回

**Files:**
- Create: `src/viability_agi/episodic_memory.py`
- Create: `tests/test_episodic_memory.py`

**Interfaces:**
- Consumes: all prior types, `SourceResolver`, `EpisodicJournal`.
- Produces（接口声明，方法体由本任务的实现步骤给出）:

```text
class EpisodicMemory:
    def __init__(self, *, arm_id: str, life_id: str, config: EpisodicConfig,
                 resolver: SourceResolver, journal: EpisodicJournal)
    @property
    def episodic_revision(self) -> int
    def ingest(self, atom: EpisodicAtom, current_step_in_life: int) -> str
    def recall(self, query: EpisodeKey, *, world_seed: int, scope: Scope,
               current_step_in_life: int, include_dormant: bool = False) -> list[EpisodicAtom]
    def transition(self, atom_id: str, state: LifecycleState,
                   current_step_in_life: int) -> None
    def canonical_state(self) -> dict[str, object]
    def canonical_index(self) -> dict[str, object]
    def access_credit(self, atom_id: str) -> float
```

- [ ] **Step 1: 写未来、scope、TTL 与强化上界测试**

```python
import pytest
from viability_agi.episodic_types import LifecycleState, Scope

def test_future_atom_is_rejected(memory, atom):
    with pytest.raises(ValueError, match="future"):
        memory.ingest(atom, current_step_in_life=atom.source.step_in_life - 1)

def test_world_scope_is_filtered_before_recall(memory, atom):
    memory.ingest(atom, current_step_in_life=atom.source.step_in_life)
    assert memory.recall(atom.key, world_seed=atom.source.world_seed, scope=Scope.WORLD, current_step_in_life=atom.source.step_in_life)
    assert not memory.recall(atom.key, world_seed=atom.source.world_seed + 1, scope=Scope.WORLD, current_step_in_life=atom.source.step_in_life)

def test_access_cannot_extend_ttl_or_revive_forgotten(memory, atom, config):
    memory.ingest(atom, current_step_in_life=atom.source.step_in_life)
    for _ in range(20):
        memory.recall(atom.key, world_seed=atom.source.world_seed, scope=atom.scope, current_step_in_life=atom.source.step_in_life)
    assert memory.access_credit(atom.atom_id) <= config.access_credit_cap
    memory.transition(atom.atom_id, LifecycleState.FORGOTTEN, atom.source.step_in_life)
    assert not memory.recall(atom.key, world_seed=atom.source.world_seed, scope=atom.scope, current_step_in_life=atom.source.step_in_life)

def test_access_never_extends_the_registered_validity(memory, atom):
    memory.ingest(atom, current_step_in_life=atom.valid_from)
    memory.recall(atom.key, world_seed=atom.source.world_seed, scope=atom.scope, current_step_in_life=atom.valid_from)
    assert not memory.recall(
        atom.key,
        world_seed=atom.source.world_seed,
        scope=atom.scope,
        current_step_in_life=atom.valid_to + 1,
    )
```

Build the atom fixture with `valid_from = source.step_in_life` and `valid_to = valid_from + 5`. These values are synthetic test settings, not calibrated production defaults.

- [ ] **Step 2: 确认失败**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_memory.py -q
```

Expected: collection FAIL with `ModuleNotFoundError` for `episodic_memory`.

- [ ] **Step 3: 实现确定性状态变更**

`ingest` must resolve the source, reject future atoms, reject mismatched arm／life, and append the operation before publishing the new revision. `recall` must filter in this order: arm／life, scope／world, time, lifecycle; then score and stable-sort; then truncate to `config.top_k`.

Use bounded incremental access state:

```python
elapsed = current_step_in_life - last_access_step
decayed = old_credit * (self.config.access_decay_per_step ** elapsed)
new_credit = min(self.config.access_credit_cap, decayed + 1.0)
```

One recall that changes access state increments `episodic_revision` once, not once per returned atom. Access must not alter `valid_to` or lifecycle. `canonical_state` must include every atom, access credit, last-access step, lifecycle, revision and identity; `canonical_index` must use sorted lists, never set iteration order.

- [ ] **Step 4: 确认测试通过**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_memory.py -q
```

Expected: all tests in the file pass, including TTL expiry and exact revision assertions.

- [ ] **Step 5: 任务检查点**

Run all new tests and existing `tests/test_event_log.py`. Expected: all pass; no existing event-log behavior changed.

---

### Task 5: 独立快照、manifest 与双臂 checkpoint

**Files:**
- Modify: `src/viability_agi/episodic_memory.py`
- Extend: `tests/test_episodic_memory.py`

**Interfaces:**
- Consumes: `canonical_digest`, memory state and index.
- Produces（接口声明，方法体由本任务的实现步骤给出）:

```text
def save_checkpoint(self, directory: Path, *, parent_checkpoint_sha256: str | None = None) -> Path
@classmethod
def load_checkpoint(cls, directory: Path, *, resolver: SourceResolver,
                    journal: EpisodicJournal, config: EpisodicConfig) -> "EpisodicMemory"
```

- [ ] **Step 1: 写逐字段往返与真实重算摘要后的篡改测试**

```python
import json
import pytest
from viability_agi.episodic_types import canonical_digest

def test_checkpoint_round_trip_is_field_identical(memory, tmp_path):
    directory = tmp_path / "checkpoint"
    memory.save_checkpoint(directory, parent_checkpoint_sha256="a" * 64)
    restored = memory.load_checkpoint(directory, resolver=memory.resolver, journal=memory.journal, config=memory.config)
    assert restored.canonical_state() == memory.canonical_state()
    assert restored.canonical_index() == memory.canonical_index()

def test_recomputed_embedded_digest_still_fails_manifest(memory, tmp_path):
    directory = tmp_path / "checkpoint"
    target = memory.save_checkpoint(directory)
    payload = json.loads(target.read_text(encoding="utf-8"))
    payload["lineage"]["life_id"] = "tampered"
    protected = {key: value for key, value in payload.items() if key != "integrity"}
    payload["integrity"]["protected_digest"] = canonical_digest(protected)
    target.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest"):
        memory.load_checkpoint(directory, resolver=memory.resolver, journal=memory.journal, config=memory.config)
```

Also parameterize tampering over `life_id／arm_id／parent_checkpoint_sha256`; each must fail even when the attacker recomputes the embedded digest.

- [ ] **Step 2: 确认新测试失败**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_memory.py -q
```

Expected: FAIL because `save_checkpoint／load_checkpoint` do not exist.

- [ ] **Step 3: 实现受保护 lineage 与独立 manifest**

Write `episodic_checkpoint.json` with top-level `lineage` and an `integrity` block. Compute `protected_digest` over every key except `integrity`, after placing lineage at top level. Write the final bytes once, then create `episodic_checkpoint.json.manifest.json` containing the checkpoint file SHA-256 and protected digest.

Loading must require both digests, expected arm／life identity, projector version, journal chain head and a recomputed `canonical_index`. A missing manifest is a failure, not an optional compatibility path. Do not import or modify candidate checkpoint code.

- [ ] **Step 4: 确认测试通过**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_memory.py -q
```

Expected: all round-trip, lineage mutation and manifest tests pass.

- [ ] **Step 5: 任务检查点**

Run the complete new test set plus `scripts/check_registered.py`. Expected: all pass and candidate registered artifacts remain unchanged.

---

### Task 6: 从权威事件完整重建

**Files:**
- Create: `src/viability_agi/episodic_rebuild.py`
- Create: `tests/test_episodic_rebuild.py`

**Interfaces:**
- Consumes: episode JSONL paths, one independent memory journal path, projector and memory interfaces.
- Produces（接口声明，方法体由本任务的实现步骤给出）:

```text
@dataclass(frozen=True)
class RebuildResult:
    canonical_state: dict[str, object]
    canonical_index: dict[str, object]
    source_coverage: float
    journal_heads: dict[str, str]
    projector_version: str

def rebuild_from_events(log_paths: dict[str, Path]) -> RebuildResult
```

The mapping key `memory` identifies the operation journal; every other key is the stable `source_log_id` of an episode log.

- [ ] **Step 1: 写删除派生物后的逐字段重建测试**

```python
import json
import shutil
import pytest
from viability_agi.event_log import JsonlEventLog
from viability_agi.episodic_rebuild import rebuild_from_events

def test_rebuild_after_deleting_every_derived_artifact_is_field_identical(built_shadow):
    paths = built_shadow.log_paths
    before_state = built_shadow.memory.canonical_state()
    before_index = built_shadow.memory.canonical_index()
    before_heads = built_shadow.journal_heads
    shutil.rmtree(built_shadow.derived_directory)
    result = rebuild_from_events(paths)
    assert result.canonical_state == before_state
    assert result.canonical_index == before_index
    assert result.source_coverage == 1.0
    assert result.journal_heads == before_heads

def test_rebuild_does_not_depend_on_mapping_order(built_shadow):
    paths = built_shadow.log_paths
    first = rebuild_from_events(paths)
    second = rebuild_from_events(dict(reversed(tuple(paths.items()))))
    assert first == second

def test_rebuild_rejects_a_rehashed_but_unmatched_source(built_shadow):
    paths = built_shadow.log_paths
    source_id = next(key for key in paths if key != "memory")
    target = paths[source_id]
    records = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
    records[-1]["payload"]["reward"] += 1.0
    previous_hash = "0" * 64
    for event_id, record in enumerate(records, start=1):
        record["event_id"] = event_id
        record["previous_hash"] = previous_hash
        record.pop("record_hash", None)
        record["record_hash"] = JsonlEventLog._hash(record)
        previous_hash = record["record_hash"]
    target.write_text(
        "".join(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in records),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="source_record_hash"):
        rebuild_from_events(paths)
```

`built_shadow` must construct real episode and memory JSONL files in `tmp_path`, beginning with one `memory_started` configuration event and including a visible forage transition, one shadow recall and one world boundary. The deleted directory may contain only derived atoms, snapshots and indexes; the logs must be outside it and their hashes must remain unchanged.

- [ ] **Step 2: 确认失败**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_rebuild.py -q
```

Expected: collection FAIL with `ModuleNotFoundError` for `episodic_rebuild`.

- [ ] **Step 3: 实现只读重建**

Verify every input hash chain before projection. Require the first memory-journal event to be `memory_started`; read `arm_id／life_id／projector_version` and its `config` payload through `config_from_dict`. Missing, duplicate or contradictory configuration is a failure; reconstruction must never invent production defaults.

Index episode records by `(source_log_id, event_id)`. Replay memory operations in journal order; for each `transition_observed`, resolve its `SourceRef`, reload the exact raw action／observation／info, and rerun `project_transition` instead of trusting a serialized atom. For each `shadow_recalled`, rerun the query and compare the recomputed references with the recorded references before applying access reinforcement.

Reject missing sources, hash mismatches, projector-version mismatches, future references and cross-arm／life references. Never open a path under the derived directory. Rebuild must not append new operations or increment an extra revision merely because reconstruction occurred.

- [ ] **Step 4: 确认重建与篡改测试通过**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_rebuild.py -q
```

Expected: exact state and index equality, input-order independence, and nonzero test failure for each tampered source fixture.

- [ ] **Step 5: 任务检查点**

Run all episodic tests. Expected: all pass. Verify that `built_shadow` leaves authoritative logs byte-identical after both deletion and reversed-order reconstruction.

---

### Task 7: 影子观察器与真实行为等价

**Files:**
- Create: `src/viability_agi/episodic_shadow.py`
- Modify: `src/viability_agi/episode.py:161-231`
- Create: `tests/test_episodic_shadow.py`

**Interfaces:**
- Consumes: `EventRecord` returned by `JsonlEventLog.append`, projector, memory and journal.
- Produces（接口声明，方法体由本任务的实现步骤给出）:

```text
class EpisodicShadowObserver:
    def __init__(self, *, memory: EpisodicMemory, journal: EpisodicJournal,
                 source_log_id: str, body_key_for: Callable[[object], BodyKey])
    def on_reset(self, *, controller: object, observation: Observation,
                 world_seed: int, segment_index: int, step_in_life: int,
                 source_record: EventRecord) -> None
    def on_step(self, *, controller: object, previous: Observation, action: Action,
                current: Observation, info: dict[str, object], source_record: EventRecord,
                segment_index: int, step_in_life: int) -> None
```

`run_episode(env, controller, horizon, log=None, perturbation=None, transition_observer=None)` 只新增最后一个可选关键字；其默认值保持 `None`，类型为 `EpisodicShadowObserver | None`。

- [ ] **Step 1: 写两个独立候选的行为等价测试**

```python
from viability_agi.candidate import build_candidate
from viability_agi.episode import make_world, run_episode
from viability_agi.environment import ViabilityEnv

def normalized_records(log):
    return [
        {key: value for key, value in record.items()
         if key not in {"created_utc", "previous_hash", "record_hash"}}
        for record in log.read()
    ]

def test_shadow_observer_does_not_change_candidate_behavior(tmp_path):
    config = make_world(41)
    baseline = build_candidate(config, seed=9, use_online_update=True)
    shadowed = build_candidate(config, seed=9, use_online_update=True)
    baseline_log = JsonlEventLog(tmp_path / "baseline.jsonl")
    shadow_log = JsonlEventLog(tmp_path / "shadow.jsonl")
    observer = make_shadow_observer(tmp_path, source_log_id="shadow")
    run_episode(ViabilityEnv(config), baseline, 24, log=baseline_log)
    run_episode(ViabilityEnv(config), shadowed, 24, log=shadow_log, transition_observer=observer)
    assert normalized_records(shadow_log) == normalized_records(baseline_log)
    assert shadowed._rng.getstate() == baseline._rng.getstate()
    assert shadowed.model.version == baseline.model.version
    assert shadowed.model.accepted == baseline.model.accepted
    assert shadowed.model.rolled_back == baseline.model.rolled_back
```

The fixture must not copy actions from the baseline into the shadowed controller. Each controller calls its own `act()` against its own environment. Add a failing-journal variant whose exception must propagate out of `run_episode`.

- [ ] **Step 2: 确认失败**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_shadow.py -q
```

Expected: FAIL because `transition_observer` and `EpisodicShadowObserver` do not exist.

- [ ] **Step 3: 实现观察器与最小钩子**

At function entry, require `log is not None` whenever `transition_observer` is supplied; otherwise raise `ValueError("shadow observation requires an episode source log")` before calling the controller. Capture the return value of the existing reset and step `log.append` calls. Only when `transition_observer is not None`, call `on_reset` immediately after the reset record and `on_step` immediately after the step record. Do not change the order of `act()`, `env.step()`, `learn()`, reward calculation or existing log append.

Before the first `on_reset`, write exactly one `memory_started` event containing `arm_id／life_id／projector_version` and `config_to_dict(memory.config)`; a second start attempt must fail. `on_reset` records world／segment／source identity. `on_step` writes `transition_observed` with the exact source reference and body key, projects and ingests the transition, then performs a shadow query whose journal payload contains `used_for_action=False`. The observer has no `act()` method and never calls controller RNG, `learn()`, `reset()` or model methods.

- [ ] **Step 4: 确认行为等价与既有回放通过**

Run:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_episodic_shadow.py tests\test_replay.py -q
```

Expected: all pass; normalized baseline and shadow episode records are identical, and observer failure is not swallowed.

- [ ] **Step 5: 任务检查点**

Run the complete suite:

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Expected: exit code 0. Any changed existing result or replay behavior is a stop condition, not a reason to relax the comparison.

---

### Task 8: 受控变异、全门与证据包

**Files:**
- Create: `scripts/episodic_mutation_check.py`
- Create: `docs/superpowers/evidence/2026-10-29-episodic-memory-shadow.md`

**Interfaces:**
- Consumes: all prior tests and implementation files.
- Produces: auditable failure→restored-pass evidence and final handoff; no behavior evaluation.

- [ ] **Step 1: 写五个机制变异**

Adapt the restore-in-`finally` pattern from `scripts/mutation_check.py`, but allow one target file per mutation. Use these exact mechanisms and target tests:

```python
MUTATIONS = [
    ("EpisodeKey accepts absolute coordinate again", "episodic_types.py",
     'unknown = sorted(set(payload) - allowed)', 'unknown = []',
     "tests/test_episodic_types.py::test_episode_key_rejects_absolute_coordinates_and_extra_fields"),
    ("future causal bound removed", "episodic_memory.py",
     "if atom.source.step_in_life > current_step_in_life:", "if False:",
     "tests/test_episodic_memory.py::test_future_atom_is_rejected"),
    ("invisible consumed entity accepted", "episodic_projector.py",
     "if entity_id is not None and entity_id not in visible_ids:", "if False:",
     "tests/test_episodic_projector.py::test_consumed_entity_must_have_been_visible_before_the_action"),
    ("access cap removed", "episodic_memory.py",
     "new_credit = min(self.config.access_credit_cap, decayed + 1.0)", "new_credit = decayed + 1.0",
     "tests/test_episodic_memory.py::test_access_cannot_extend_ttl_or_revive_forgotten"),
    ("source hash mismatch accepted", "episodic_journal.py",
     'if record["record_hash"] != source.source_record_hash:', "if False:",
     "tests/test_episodic_rebuild.py::test_rebuild_rejects_a_rehashed_but_unmatched_source"),
]
```

If an implementation anchor differs, stop and update the mutation to break the mechanism body rather than a test call site. Each mutation must make its target test fail and the restored source must pass.

- [ ] **Step 2: 运行受控变异**

Run:

```powershell
.venv\Scripts\python.exe scripts\episodic_mutation_check.py
```

Expected: five rows with `test fails=True` and `restored passes=True`, ending in `EPISODIC MUTATION CHECK PASSED`.

- [ ] **Step 3: 运行全部新旧门**

Run:

```powershell
.venv\Scripts\python.exe scripts\run_all_gates.py --replay-extra results/phase1_candidate
```

Expected: `ALL GATES GREEN`, including the expanded pytest suite and zero registered-artifact drift.

- [ ] **Step 4: 写证据包**

Create the evidence document with these exact sections:

```markdown
# EpisodicMemory 影子层证据包

## 基线
## 改动文件与职责
## E1—E12 验收映射
## 受控变异原始输出
## 全门原始输出
## 可重建性与权威日志哈希
## 未完成与未授权事项
```

Paste actual command outputs from Tasks 0—8. State explicitly that shadow admission is engineering evidence only, no behavior benefit was measured, Step B／pilot／main experiment remain paused, and no `EpisodicMemory` code was connected to action selection.

- [ ] **Step 5: 最终范围核查**

Run:

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe scripts\check_registered.py
```

Expected: all tests pass and registered artifacts are intact. Confirm by file list that the only existing production file modified by this plan is `episode.py`; any change to `candidate.py`, frozen worlds, registered results or `docs/13` invalidates the delivery and must be reverted through the project’s non-Git restoration procedure, not hidden.

---

## Completion Criteria

The plan is complete only when:

1. E1—E12 in the design each map to at least one passing test;
2. deleting all derived artifacts still yields field-identical state and index;
3. all five controlled mutations fail their target tests and pass after restoration;
4. the real candidate baseline and shadow runs have identical normalized episode records and RNG／model trajectories;
5. all existing gates are green and registered artifacts have not drifted;
6. the evidence package contains actual outputs and preserves the pause on Step B and all behavior evaluation.
