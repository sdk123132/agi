# 1107 建议：replay 漂移世界支持 —— 静态世界假设缺口诊断与设计选项（待 owner，blocking⑭）

- 真实日期：2026-11-13（本机时钟 19:4x 落盘）
- 线：**chain**（因果认证 / RSI 合流）
- 类型：**建议文档**（只写建议不执行；src/replay.py 改动须 owner 指定单一 owner，blocking⑭ 未决）
- 上游：docs/1081（Stage4 C1 红 hash_chain_anchor_broken 根因=replay 不支持漂移）+ docs/1106 §7.3（边界）
- 定位：本文诊断 replay.py 的静态世界假设缺口，给出设计选项与契约测试建议，**不修改 src/**。供 owner 拍板后由指定单一 owner 实施。

gaps_considered: none

本文是建议文档（非实验预注册），不引用 forward claims registry 的 claim ID（用 none）。十项空隙自查：①缺口依据——replay.py 源码逐行核实（单一 world_seed 重建+逐步 env.step 无换世界机制）；②漂移机制——switch_phase 用新 phase_seed 重建 config+remaining（multitrig1039_device.py:163 核实）；③设计选项——phase_switch 事件/多 seed 列表/世界快照三案；④判别力——契约测试静态逐位不变+漂移重放通过；⑤不执行 src 改动；⑥不跑实验；⑦可重放语义辨析（链 rejudge vs 世界 re-simulation）；⑧不动 src/；⑨无新带；⑩编号 1107 接续 docs_cursor=1106 已核唯一。

---

## 0. 一句话结论

replay.py 假设**静态世界**（从 reset payload 的单一 world_seed 重建世界，逐步重模拟），**不支持漂移世界**（换世界步用新 phase_seed 重建 config+remaining）。这是 Stage4 C1 红（docs/1081 hash_chain_anchor_broken）的根因。本文给出三个设计选项与契约测试建议，**src 改动留 owner 拍板（blocking⑭）**，不执行。

---

## 1. 缺口诊断（源码逐行核实）

**replay.py 现状**（src/viability_agi/replay.py，203 行）：
- `replay(path)`（:26）读日志，验哈希链（log.verify），从 `records[0]` reset payload 取 `world_seed`（:66）。
- 世界重建（:84–114）：有 `family_json` 走 `family_from_json(verify_digest)+generate_world(family, world_seed)`；否则 `make_world(world_seed)` 或 `perturb(perturbation, make_world(world_seed))`。**单一 world_seed，一次重建**。
- `env = ViabilityEnv(config); env.reset()`（:115–116）。
- 重放循环（:122–155）：对每条 step 记录 `env.step(action_from_payload(...))`，比对 observation/done/reward/info。**循环中无任何换世界机制**——世界自始至终是 reset 时重建的静态世界。

**漂移装置机制**（scripts/multitrig1039_device.py:163 switch_phase）：
- 在 step 100/200（SP_PHASE=100，TOTAL=300，3 相位）调 `switch_phase(env, family, pseed)`。
- `cfg = transfer_world(family, pseed)`（pseed 是该相位的新种子），`env.config = cfg`，`env._remaining = {r.entity_id: r.energy for r in cfg.resources}`（:177–178）——**整个世界配置与资源剩余被新种子重建替换**。
- 装置日志的 reset payload 只记相位 0 的 world_seed；相位 1/2 的换世界由 switch_phase 在步内执行，**日志未记录换世界事件**（run_world 只在 step 0 append reset，换世界步无独立事件）。

**缺口后果**：
- replay.py 用相位 0 的 world_seed 重建静态世界，重放到 step 100/200 时，记录中的 observation 来自相位 1/2 的新世界，而重模拟仍在相位 0 世界⇒observation differs⇒C1 红。
- **哈希链本身可验**（log.verify 通过，文件未被篡改），但**重模拟失败**——这正是 replay.py 文档头强调的「哈希链只证文件未编辑，不证交互真能发生」。漂移世界的交互真能发生，但 replay.py 无法复现，因为它不知道换世界。

---

## 2. 两种「可重放」的语义辨析（重要，避免混淆）

| 语义 | 含义 | 现状 |
|---|---|---|
| **链可重放**（C3/C6） | 因果链 when 纯 obs，离线 rejudge 与在线逐位一致；序列化往返无损 | **已确立**（方向 b，docs/1089/1103/1105，cert_in_when=[]+离线=在线） |
| **世界日志可重放**（replay.py） | 从日志重建世界并逐步重模拟，复现每条 observation | **静态世界已支持**（400/400 门禁绿）；**漂移世界不支持**（本文缺口） |

**关键**：方向 b 的「可重放因果链」（C3）≠ replay.py 的「世界日志可重放」。前者是链归纳层的可重放（已确立），后者是世界模拟层的可重放（漂移缺口）。本文只针对后者。两者互补：链可重放保证因果推断可审计，世界可重放保证交互可复现。

---

## 3. 设计选项（供 owner 拍板，不执行）

### 选项 A：日志记录 phase_switch 事件（推荐）

**思路**：漂移装置在换世界步 append 一条 `phase_switch` 事件（记 family、phase_seed、step、world_digest）；replay.py 重放循环遇到 phase_switch 事件时调 switch_phase 重建世界。

**改动面**：
- 装置侧（scripts 层）：run_world 在 switch_phase 后 append phase_switch 事件（含新 phase_seed）。
- replay.py（src 层，须 owner）：重放循环识别 phase_switch 事件，调 `transfer_world(family, phase_seed)` 重建 config+remaining（复用 switch_phase 逻辑或等价重建）。
- 契约：phase_switch 事件的 world_digest 须与重建世界一致（防篡改）；静态世界日志无 phase_switch 事件，走原路径逐位不变。

**优点**：换世界显式记录、可审计、防篡改（digest 校验）；与现有哈希链自然衔接。
**缺点**：装置日志格式新增事件类型（须 schema_version  bump 或向后兼容）；replay.py 须识别新事件。

### 选项 B：reset payload 记多相位 seed 列表

**思路**：reset payload 记 `phase_seeds: [seed0, seed1, seed2]` + `steps_per_phase`；replay.py 重建时按步数切换世界。

**改动面**：
- 装置侧：reset payload 加 phase_seeds 列表。
- replay.py（src 层）：重放循环按 `step // steps_per_phase` 索引 phase_seeds，在相位边界重建世界。

**优点**：不改事件类型，只扩 reset payload；replay 逻辑集中。
**缺点**：换世界隐式（按步数推算），不如显式事件可审计；须假设固定 steps_per_phase（装置 currently 固定 100，但未来可变相位长度则不适用）。

### 选项 C：世界快照入日志

**思路**：换世界步把完整 config（resources/hazards/参数）序列化入日志；replay.py 直接反序列化重建，不依赖 seed 重算。

**优点**：不依赖 transfer_world 确定性，任意世界可重放。
**缺点**：日志体积大（每相位完整 config）；须防篡改（config digest）；与「从 seed 重建」的现有哲学不一致（replay.py 文档头强调重建而非信任记录）。**不推荐**（违背重建哲学）。

**推荐选项 A**：显式 phase_switch 事件 + digest 校验，最契合 replay.py「重建而非信任」哲学与哈希链审计。

---

## 4. 契约测试建议（实施时必附）

1. **静态世界逐位不变**：现有 400/400 重放门禁须逐位不变（无 phase_switch 事件的日志走原路径）。这是硬规则1（不静默改基线）的体现——replay.py 改动默认分支须复现上一版正式结果。
2. **漂移世界重放通过**：新装置日志（含 phase_switch 事件）replay 须 replayed=True、mismatches=[]。
3. **防篡改**：篡改 phase_switch 事件的 phase_seed 或 world_digest⇒replay 拒绝（mismatch），不静默重解释。
4. **零漂移**：同种子漂移日志重跑逐位一致。
5. **向后兼容**：旧静态日志（无 phase_seeds/phase_switch）仍走原路径，schema_version 处理。

---

## 5. 边界与纪律

1. **本文只写建议，不执行 src 改动**：replay.py 属 src/，改动须 owner 指定单一 owner（blocking⑭ 未决）。本文不修改任何 src 文件。
2. **不跑实验、不占新带**：纯建议文档。
3. **链可重放已确立，不依赖本文**：方向 b 的 C3/C6（链 rejudge）已跨带确立，本文缺口（世界 re-simulation）不影响链可重放结论。
4. **实施优先级**：owner 拍板后，选项 A 改动面小（装置 append 事件 + replay 识别事件），契约测试明确，可一轮实施+复验。
5. **与论文素材衔接**：docs/1106 §7.3 已记此缺口为 limitation；本文是其展开设计。实施后可补「漂移世界可重放」贡献。

---

## 6. 纪律自查

- [x] 只写建议不执行 src 改动（blocking⑭ 留 owner）
- [x] 源码逐行核实（replay.py:26–170 + switch_phase:163–186），缺口诊断有据
- [x] 两种可重放语义辨析（链 rejudge vs 世界 re-simulation），避免混淆
- [x] 三设计选项 + 契约测试建议（静态逐位不变/漂移通过/防篡改/零漂移/向后兼容）
- [x] 不跑实验、不占新带、不动 src/、不改 registered_*
- [x] 日期真实；编号 1107 接续 docs_cursor=1106 已核唯一；gaps_considered 行首 none 合规