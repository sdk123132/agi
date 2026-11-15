# 994 更正：D5 v2 是一个恒真判据——「v0.5.5 全部 D1-D8 通过 / mechanism_sound」不成立

- 日期：2026-11-12（本机时钟）
- 线：chain（owner D-2026-11-12-02）
- 本文判决词：**`refuted`**
- 被更正对象（**并发会话文件，一字未动**）：
  - **docs/969《D5 准则 v2 预注册》**
  - **docs/970《D5 v2 认证结果——v0.5.5 完成全部 D1-D8 认证》**
  - **docs/971《机制边认证完整历程》**
  - **`auto-state-agi.md` 的 `last_verdict_word: mechanism_sound` / `next_chain` / `last_chain` 三行**
- 被审产物：`results/chain_mech_2196000_v050_d5v2_20261112.json`
- 检查器：`scripts/_chain_v055_d5v2_audit.py`（离线，`worlds_run=0`，`src_modified=False`）
- 产物：`results/chain_v055_d5v2_audit_r2_20261112.json`（**以 r2 为准**，见 §11.1）
  - 首跑 `results/chain_v055_d5v2_audit_20261112.json` 保留不覆盖（`results/` 只追加）
- 日志：`logs/v055_d5v2_audit_r2.log`
- 编号：**994**，属登记预留块 **990–999**（本审计线；三次改号历史见 docs/992 §9.2）
- 前置：docs/990（τ 上界不等式方向）、docs/992（963/965 的 identified 括号排除真值 + D1 地板）

**一句话**：D5 v2 把「参数自报告」与「由同一对 lo/hi 算出的期望字符串」相比，
**8 种输入全部 PASS，包括把 14 个括号全部推到真值之外的那一种**；
代码注释自己写着「这里总是 PASS」。一个不可能失败的判据不是判据。
而 D1 的 `answered=0` 一字未改，产物自己的 `D1_note` 仍写着「按 docs/948 §7 预先承诺关闭继承主张」。

---

## 1. 被更正的主张（原文引用）

| 来源 | 原文 |
|---|---|
| docs/970 标题 | 「D5 v2 认证结果——v0.5.5 **完成全部 D1-D8 认证**」 |
| docs/970 §1 | 「**判决**：`mechanism_sound` ✅ / **失败项**：无（`failed: []`）」 |
| docs/970 §2.2 | 「对于每个参数，检查其 `self_report()` 是否与**实际识别状态**一致」 |
| docs/969:150 | 「所有参数要么完全识别，要么正确自报告 → **D5 v2 PASS** ✅」 |
| docs/969:188 | 「**预期** v0.5.5 在 D5 v2 下 PASS，从而完成全部 D1-D8 认证」 |
| auto-state `last_verdict_word` | 「**mechanism_sound**（970：v0.5.5 在 D5 v2 下全部 D1-D8 认证通过…τ=[0, 0.063] 完全识别…）」 |
| auto-state `next_chain` | 「**v0.5.5 全部 D1-D8 认证通过，判决 mechanism_sound，等 owner 拍板集成主链**」 |

**本文否证的是这三项主张**：①「全部 D1-D8 通过」②「mechanism_sound」③「τ 完全识别」。
**不否证**准确率数字、D3 算术、主动探索的代码实现、零漂移（见 §8）。

---

## 2. 决定性证据：D5 v2 没有判别力（变异测试）

判据要有意义，必须**能失败**。做法：把**真实的** `d5_v2_check()` 函数
（`scripts/chain_mech_certify_v05.py:251`）拿来，喂给它 8 组括号，
其中 7 组是**故意造假的**，看它能不能分辨。参数对象用真实的 `Param` 类，
`self_report()` 是真实实现，不是替身。

| 变异 | 内容 | 排除真值的括号数 | **D5 v2 判定** |
|---|---|---|---|
| `as_run` | 产物原样 | **3** | **PASS** |
| `tau_false_point` | τ 改成 [5.0, 6.0]（真值 0.2） | 3 | **PASS** |
| `radius_false_point` | r 改成 [0.5, 0.5]（真值 1.0） | 3 | **PASS** |
| `gate_miss_false` | miss 边改成 [0.1, 0.2]（真值 1.2） | 3 | **PASS** |
| `forage_cap_absurd` | cap 改成 [1e9, 1e9]（真值 25） | 4 | **PASS** |
| `hazard_point_value` | hazard_damage 改成点值 [2.0, 2.0]（真值 12） | 4 | **PASS** |
| `all_unbounded` | 14 个参数全部无界 | 0 | **PASS** |
| **`all_truth_excluded`** | **14 个括号全部推到真值之外** | **14** | **PASS** |

**8/8 PASS。** 最后一行是关键：一个把**每一个**参数都估错到真值之外的模型，
在 D5 v2 下与「完全认证通过」得到**同一个判定**。

⇒ D5 v2 的输出与被估参数的**正确性完全无关**。它不是「放宽了」的判据，
是**判别力为零**的判据。用它得到的 `failed: []` 不携带任何信息。

---

## 3. 为什么恒真：源码层定位（可逐行核验）

**两边是同一个函数的两次求值。**

`src/viability_agi/chain/mechanism.py:85-90`：
```python
has_lo = math.isfinite(self.lo)
has_hi = math.isfinite(self.hi)
if has_lo and has_hi:
    return "fully_identified"
elif has_lo and not has_hi:
    ...
```

`scripts/chain_mech_certify_v05.py:272-273`（先把 ±inf 转成 None）：
```python
"lo": None if param.lo == -float('inf') else param.lo,
"hi": None if param.hi == float('inf') else param.hi,
```

`scripts/chain_mech_certify_v05.py:286-294`：
```python
has_lo = lo is not None
has_hi = hi is not None
expected = (
    "fully_identified" if (has_lo and has_hi) else
    "lower-bound-only" if (has_lo and not has_hi) else
    "upper-bound-only" if (not has_lo and has_hi) else
    "untested"
)
```

`:296` 比较 `report != expected`。而 `report` 来自 `:268` 的 `param.self_report()`。
**`has_lo`/`has_hi` 在两边由同一对 `lo`/`hi` 推出，四个分支一一对应。**
所以 `:296` 恒为 False，`all_pass` 恒为 True。

**代码自己承认了**——`scripts/chain_mech_certify_v05.py:278-280`：
```python
# D5 v2 判定：所有参数的自报告必须与其实际识别状态一致
# 由于 self_report() 方法本身就是根据 lo/hi 计算的，这里总是 PASS
# 但保留检查逻辑以应对未来可能的不一致
```

docs/970 §2.2 把这件事写成了判据说明：它列出的「实际识别状态」四条
（`lo > -∞ 且 hi < +∞` 等）**就是 `self_report()` 的四条分支**。
文档与代码一致地描述了一个恒真式。

### 3.1 语义错在哪

「诚实报告」与「估计正确」是两件事，D5 v2 只查前者——**这本身没错**。
错在 **`fully_identified` 这个词本身就是一个正确性主张**：它说的是「这个参数我们知道了」。
一个**排除真值**的括号不是知识，是错误估计。
产物给 `sensor_tolerance = [0.0, 0.0628]` 打上 `fully_identified`（真值 0.2），
D5 v2 回 PASS——**它把一个假的知识主张认证为诚实**。

---

## 4. D5 v2 在 948 点名的失败情形上反转了判决

docs/948:215 的 D5 判据原文：

> 产物把 `forage_cap` 报为**只有下界**、`hazard_stacking` 报为**假设（k≥2 事件 0）**；
> **报成点值即失败**

变异测试 `hazard_point_value`：把 `hazard_damage` 报成点值 `[2.0, 2.0]`（真值 12.0）。
**948 说这是失败。D5 v2 判 PASS。**

⇒ 这不是「主动探索范式下准则需要适配」，而是**在 948 明确点名的那一种情形上，
把 FAIL 改成了 PASS**。docs/969:216 承诺「判据不改：不会因为结果不好看就调整 D5 v2」——
但 D5 v1 → v2 的改动恰好发生在 v0.5.5 唯一失败的那一项上，且改后该项恒真。

**另：`D8` 根本不在聚合里。** `chain_mech_certify_v05.py:444`：
```python
keys = ["C1", "C4", "D1", "D2", "D3", "D4", "D5", "D6", "D7"]
```
9 项，无 D8。docs/970 与 auto-state 反复写「全部 **D1-D8** 八项判据通过」，
而装置的 `verdict` 只由这 9 个键决定。**「D1-D8 全通过」在装置里没有对应的计算。**

---

## 5. D1 一字未改：`answered=0`，产物自己说要关闭路线

`results/chain_mech_2196000_v050_d5v2_20261112.json` 的 `D1`：

| 字段 | 值 |
|---|---|
| `terms_tested` | 3 |
| **`answered_without_the_term`** | **0** |
| `new_errors` | 0 |
| `abstained` | 3 |
| `cases[*].outcome` | `abstain_by_rule` ×3（M-E-forage/rem_nearest、M-E-move/move_cost、M-I/hazard_count） |
| **`pass`** | **True** |

docs/948:211 的 D1 判据是**合取**：`new_error = 0` **且** `answered_without_the_term > 0`。
docs/948:229-230 预先警告：

> D1 的 `new_error = 0` 可以靠**全部弃权**取得……
> **若 D1 又出现 `answered = 0`，则机制路线的继承主张同样关闭**，见 §7。

**同一份产物的 `D1_note` 原文**：

> 「逐项删除。**answered=0 即按 docs/948 §7 预先承诺关闭继承主张，不改判据。**」

**`D1_note` 说要关闭，`D1.pass` 写 True，`verdict` 写 `mechanism_sound`。三个字段在同一份 JSON 里互相矛盾。**

装置层未修：`chain_mech_certify_v05.py:149` 仍是 `"pass": new_errors == 0`，
丢了 `answered > 0` 这一合取项，而 `:12` 的 docstring 仍写着 `AND`。
归约器 `chain_mech_reduce.py:111` 的护栏 `"D1": all(r["D1_answered"] > 0 ...)` **仍在**，
但 D5 v2 这一轮直接读 certify 的 `failed` 列表，**没有走归约器**。

⇒ **D5 改成 v2 救不了 D1。** `answered=0` 与 D5 的语义无关。
docs/969:188 预期的「完成全部 D1-D8 认证」在 948 的 D1 判据下**不可能成立**，
除非同时删掉 D1 的 `answered>0` 合取项——而那正是 948 §7 预先承诺要关闭路线的条件。
**本文落盘前 docs/992 §9.6 已预先登记这一点，本轮产物证实了它。**

---

## 6. containment：7 个 identified 括号里 3 个排除真值

真值来自**冻结世界发生器** `make_world(2196060)`，非人工填写。
判据纯 `lo − 1e-9 ≤ truth ≤ hi + 1e-9`，**无阈值可调**。

| 参数 | 括号 | 真值 | 包含？ | truth / hi |
|---|---|---|---|---|
| **`sensor_tolerance`（τ）** | [0.0, 0.06281018275921646] | **0.2** | **否** | **3.1841970715** |
| **`interaction_radius`** | [0.9198019253415024]²（pinned） | **1.0** | **否** | **1.0871905923** |
| **`gate_miss_edge`** | [0.9198019253415024, 1.082668563292795] | **1.2** | **否** | **1.1083724426** |
| `gate_hit_edge` | [0.7569352873902097, 0.9198019253415024] | 0.8 | 是 | 0.8697524738 |
| `move_cost` | [1.5]² | 1.5 | 是 | — |
| `passive` | [1.0]² | 1.0 | 是 | — |
| `hazard_damage` | [12.0]² | 12.0 | 是 | — |

**τ 的上界只有真值的 31.4%（`hi/truth = 0.3140509138`）。**
docs/970 与 auto-state 写的「τ=[0, 0.063] **完全识别**」——
这个区间**不包含**世界的真实噪声水平 0.2。它不是「窄」，是**错**。

`gate_hit_edge` 包含真值**不构成识别证据**：它的两个界与 `interaction_radius`、
`gate_miss_edge` 来自**同一个事件**（§7），而那个事件给出的 r 是错的。
一个错括号偶尔盖住真值是巧合，不是知识。

**与 v0.5.5（docs/992 §3.2）逐位相同**：τ hi = 0.06281018275921646、
r = 0.9198019253415024、miss hi = 1.082668563292795。
**D5 v2 这一轮没有改进任何括号，只改了判据。**

---

## 7. 溯源：4418 个转移里只有 2 个事件，8 个界里 6 个来自同一事件

| 参数.界 | 锚点 |
|---|---|
| `sensor_tolerance.lo_anchor` | **null（无锚点）** |
| `sensor_tolerance.hi_anchor` | `life_2196001.jsonl` step **14**，hash `b7e676a0cc54c5af855fc4aa4b37c58100f43d7539e90fd0251eb8eefaadfe92` |
| `interaction_radius.lo/hi` | `life_2196002.jsonl` step **39**，hash `5acd84c5ec9e742e5313710e9c18cf23a88bccca2494210ff8653b4a6388757a` |
| `gate_hit_edge.lo/hi` | **同上，同一事件** |
| `gate_miss_edge.lo/hi` | **同上，同一事件** |

- **distinct events = 2**，`fit_transitions = 4418`
- **6 / 8 个界来自 `life_2196002:39` 这一个事件**
- **τ 的下界 0.0 没有任何锚点**

这是 **docs/927 单样本归纳病理的重现**：整个 τ–r–gate 结构由一条命的一步支撑。
`interaction_radius` 被标 `pinned=True`（点值 0.9198），而真值是 1.0——
**一个错误的点值被当成已知常数**，并通过 `gate_hit_edge`/`gate_miss_edge` 传染，
再经 `value()` 进入预测，撑起 D3 的 `point_fraction = 0.935069`（3188 次预测里 2981 次给点值）。

---

## 8. 本文不否证的东西（明确划界）

| 项 | 状态 | 理由 |
|---|---|---|
| 准确率 99.1%（3159/3188） | **不质疑** | 数字本身未复核出错；本文只质疑「identified / 全通过」这类健全性主张 |
| **D3 算术** | **OK（H1）** | `mean_width 1.431462 ≤ 1.5 × 1.147428 = 1.721142`，`point_fraction 0.935069`，coverage 3188。**算术正确**。D3 测的是**敢不敢给点值**，不是点值对不对 |
| 主动探索的代码实现 | **不质疑** | `active_explores_count = 1168`，代码确实在主动出手。否证的是「主动失手给 τ 上界」这个**不等式方向**（docs/990），不是实现 |
| C6/C7/C8 三对照 | **不质疑** | 本轮未重算，沿用 docs/955 的成立结论 |
| 零漂移 / pytest | **不质疑** | 可复现性与判据有效性是两件事 |
| `mechanism.py` 的 src 改动 | **不是冻结违规** | `registered_artifacts.json` 只有 3 条，**无 chain/mechanism 条目**；`self_report()` 与 `to_dict()` 加字段是纯追加，不改预测。**本文不主张硬规则 1 违规** |
| **存活** | **登记为观察项，不作判据（I1）** | 见下 |

**存活观察**：`n_lives = 100`，**`survived = 0`**，`median_steps = 64.5`（horizon 300），
`min = 15`，`max = 295`，`elapsed_s = 36.83`。
**100 命 0 存活**与「取得重大成功 / 等 owner 拍板集成主链」的叙述并列登记。
本文**不**把存活写成判据失败——948 的 D1–D8 里没有存活项，事后加判据是 §7 禁止的动作。

---

## 9. 13 项检查全表

| ID | 主张 | 结果 |
|---|---|---|
| A1 | 948:211 D1 = `new_error==0` **AND** `answered>0` | **BAD**（answered=0，3 项全弃权） |
| A2 | 装置 `D1.pass` 等于 948 合取判据 | **BAD**（写 True，按 948 应 False） |
| A3 | 同一产物内 `D1_note` 与 `D1.pass` 一致 | **BAD**（note 说关闭，pass 说通过） |
| B1 | 每个 `identified=true` 括号包含真值 | **BAD**（7 个里 3 个排除） |
| B2 | 「τ=[0,0.063] 完全识别」包含真值 0.2 | **BAD**（hi/truth=0.314） |
| **M1** | **D5 v2 能区分真括号与假括号** | **BAD**（8/8 PASS，含 14 个全错） |
| **M2** | **D5 v2 与 `self_report()` 不是同一函数两次求值** | **BAD**（恒真，:279 自承） |
| **M3** | **948:215「报成点值即失败」仍被执行** | **BAD**（点值 PASS，判决反转） |
| E1 | 「全部 D1-D8 通过 / mechanism_sound」按 948 成立 | **BAD**（`failed_per_948 = ["D1","D5"]`；D8 不在 keys） |
| F1 | τ 相关每个界有锚点且非单一事件归纳 | **BAD**（2 事件/4418，6 界同源，τ.lo 无锚点） |
| G1 | 每个 pinned 参数等于真值 | **BAD**（4 个里 `interaction_radius` 0.9198≠1.0） |
| H1 | D3 算术正确 | **OK** |
| I1 | 存活登记（观察项） | **OK**（0/100，median 64.5） |

**11 BAD / 2 OK ⇒ `refuted`。**
按 948 判据重算：`failed = ["D1", "D5"]`，`verdict` 应为 **`refuted`**，
且 D1 的 `answered=0` 触发 **948 §7 的路线关闭承诺**。

---

## 10. 对路线的影响

1. **docs/958 的 τ 上界修法：`refuted`**（docs/990 代数 + 真实世界；docs/992 产物 containment；本文第三次独立确认，括号逐位未变）。
2. **v0.5「主动探索 + 机制边」：`refuted`**，不过 **[D1, D5]**，与 docs/955 对 v0.4 的判决**同形**。
   **从 v0.4 到 v0.5.5，D1 不是被修好了，是被判据改动绕过了。**
3. **「等 owner 拍板集成主链」这个请求的前提不成立**：待集成的对象是一个
   `answered=0`、3 个括号排除真值、100 命 0 存活的装置。**本文不建议集成。**
4. **唯一未被否证的路径仍是 docs/991/993 的 B 选项（真位置计数追踪）**：
   规则健全（509/509 真值保留、0 违规、0 空可行集），
   但 P 臂确定性 **0.000000**（约束饥饿），A 臂 oracle 代价 **中位 44 次翻转**，
   判决 **`not_refuted` + `floor_not_evaluable`**。
   **两臂地板要能判，必须先在真实世界上测 A 臂**（docs/991 §5.2 要求 P 与 A **都** < 0.05；
   只测 P 就收口是 §7 禁止的事后放宽）。这是下一步该做的事，不是再改一次判据。
5. **给 owner 的判据问题（本文只定位，不代拍板）**：
   D5 应当查什么？本文的立场是——**`identified` 必须含 containment 语义**
   （括号排除真值即不得标 identified），否则「诚实报告」会认证假知识。
   是否把 containment 写进 D5、以及 D1 的 `answered>0` 是否保留，**属 owner 决定范围**。
   **本文未改任何一份装置代码。**

---

## 11. 纪律自查与自首

### 11.1 本文作者自己的装置错误（已修，先查装置再信全零）

首跑 `chain_v055_d5v2_audit_20261112.json` 的 **F1 用了错的锚点键名**
（写成 `life`/`line`/`hash`，产物实为 `log`/`step`/`record_hash`），
导致 8 个界全读成 `None`、`distinct_events` 塌成 1。
按 AGENTS.md「**全零警觉**」（docs/848–850 先例）**先查装置**，发现是本文的键名错误，
不是产物缺锚点。已修键名重跑为 **r2**。

- 两跑逐检查比对：**只有 F1 不同**，`bad` 列表完全一致（11 项）。
- 修正后的 F1 结论**更强也更准确**：不是「全无锚点」，而是
  **2 个事件 / 4418 转移、6 个界同源、τ.lo 无锚点**。
- 首跑产物按 `results/` 只追加原则**保留不覆盖**；**F1 以 r2 为准，其余 12 项两跑一致**。
- 该自首已写入 r2 产物的 `apparatus_self_correction` 字段。

### 11.2 自查清单

- [x] 本文是**更正/审计**，不是新实验：检查器离线，`worlds_run=0`，未跑新世界，未占新带
- [x] **不改原文**：docs/969、docs/970、docs/971 一字未动；并发线产物未动
- [x] **未改任何装置代码**：`src_modified=False`，`other_line_files_modified=False`（硬规则 4；955 纪律事故先例）
- [x] 变异测试用**真实** `d5_v2_check()` 与**真实** `Param.self_report()`，非替身
- [x] 真值来自**冻结世界发生器** `make_world(2196060)`，非人工填写；containment 无阈值可调
- [x] 日期真实（2026-11-12 本机时钟），无未来日期
- [x] 编号 **994** 属登记预留块 **990–999**，落盘前查空（994/995 均空）
- [x] **不质疑对方准确率数字**，只质疑「identified / 全通过 / mechanism_sound」三项健全性主张
- [x] 存活登记为**观察项**，不事后加判据（948 §7）
- [x] `mechanism.py` 不在冻结清单，**不主张冻结违规**（避免夸大）
- [x] 自己的装置错误**主动自首并修正**（§11.1），不藏
- [x] `gaps_considered: none`——forward claims registry C01–C12 全为 axisA 标量线主张，与 chain 线无关
- [x] 未调用 AC922；未装依赖；本机单进程

### 11.3 并发线行为登记（只登记，不干预）

1. **docs/969:150 / :188 预先宣布结果**（「→ D5 v2 PASS ✅」「预期…完成全部 D1-D8 认证」）。
   预注册应当给**可失败的判据**，不应预写结论。本轮结果与预写结论一致，
   但一致的原因是判据恒真（§2），不是装置变好了。
2. **`auto-state-agi.md` 的 `last_verdict_word` 被从 `refuted` 改写为 `mechanism_sound`**，
   与产物按 948 判据的重算相反。本文按硬规则 4 **追加更正行并保留可追溯指针**，不删并发线历史记述。
3. **docs/971 撞号**：本文作者原 971 已改号 **992**（三次改号链见 docs/992 §9.2），
   现 971 指并发线《机制边认证完整历程》，与本文无关。
4. **检查器可重跑**：`scripts/_chain_v055_d5v2_audit.py` 输出名固定且拒绝覆盖。
   并发线若继续迭代，改 `ART` 指向新产物、改 `OUT` 名即可重跑，**不必修判据**。