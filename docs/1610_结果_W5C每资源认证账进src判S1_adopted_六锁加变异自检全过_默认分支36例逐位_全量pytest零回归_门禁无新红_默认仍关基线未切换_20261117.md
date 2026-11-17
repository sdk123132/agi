gaps_considered: none

> **编号**：1610（承 1609 预注册；1600–1619 块内）。
> **性质**：结果文档。**默认关 flag 已进 src；默认值仍 False，基线未切换。**

# 1610 — 结果：W5C per-resource 认证账进 src 判 **S1_adopted**——六契约锁＋变异自检全过、默认分支 36 例逐位、全量 pytest exit 0、门禁无新红

- 日期：2026-11-17（真实本机日期）
- 预注册：docs/1609（改动清单、六锁、判词树跑前冻结）
- 授权：owner 本会话直接指示「嗯，然后开始src」
- 产物：`results/perres_gate_baseline_1609.json`（改前基准 36 例）、`results/perres_src_anchor_1609.json`（语义锚）
- 新增：`tests/test_per_resource_gate_contract.py`、`scripts/_perres_baseline_1609.py`、`scripts/_perres_src_anchor_1609.py`

---

## 一、判词

**`S1_adopted`**

按 1609 §三冻结判词树逐条核对：

| 分支 | 是否触发 | 依据 |
|---|---|---|
| S1_prereg_violation | 否 | 1609 先落盘，判词树跑后未改 |
| S1_default_drift | 否 | L1 对 36 例基准逐位相等 |
| S1_contract_fail | 否 | 六锁＋变异自检 **7 passed** |
| S1_gate_red_new | 否 | 4 红全为已知项，见 §五 |
| **S1_adopted** | **是** | 上述全过 ＋ 变体锚三项见证全过 |
| S1_partial | 否 | 锚未失败 |

**判词含义（1609 §三预声明，此处照抄不得放大）**：per-resource 认证账**已作为默认关选项进入 src 且默认分支零漂移**。**不意味着基线已切换**——`PER_RESOURCE_GATE = False` 仍是出厂默认，切换默认属另一次 owner 决策。

## 二、实际改动（与 1609 §二清单逐项对照）

| 文件 | 实际改动 | 与清单一致 |
|---|---|---|
| `src/viability_agi/chain/mechanism.py` | 新增 `PER_RESOURCE_GATE=False`、`PER_RESOURCE_PRIOR_HIT=0.0`、`PER_RESOURCE_PRIOR_MISS=INF`、`_edge_key(base, eid)`；`gate_edges` 增可选 `eid` 参数并在 flag 开时缺账回退**先验**；`resource_gate` 在 flag 开时传 target.entity_id | 是 |
| `tests/test_per_resource_gate_contract.py` | 六锁 ＋ 变异自检 | 是（新增） |
| `registered_artifacts.json` | **未改** | 是 |
| `registered_configs/*`、其他 src 模块、世界装置 | **未改** | 是 |

**冻结制品处置（1609 §二预声明的条件未触发）**：实测 `registered_artifacts.json` 的 `frozen` 字典 **41,641 条目中 `mechanism` 零命中** ⇒ 本文件**不在冻结清单内**，改动不产生冻结漂移，**无需重新冻结**。门禁 registered artifacts 的唯一 CHANGED 项是 `src/viability_agi/perturbations.py`（已知 CRLF 红，docs/859），与本轮无关。

## 三、六契约锁 ＋ 变异自检

`.venv\Scripts\python.exe -m pytest tests\test_per_resource_gate_contract.py -q` ⇒ **7 passed, exit 0**

| 锁 | 内容 | 结果 |
|---|---|---|
| L1 | flag 关时对改前基准 **36 例**（6 store × 6 obs）的 hit_edge/miss_edge/gate/plausible/store_dict **全部逐位相等** | PASS |
| L2 | 对 food-10 写证据（lo 0.6→0.95）**不改变** food-12 的读数；food-10 自身确实移动 | PASS |
| L3 | **1585 污染见证切除**：同一证据写全局账＋flag 关 ⇒ food-10 判 `hit`（已知误认证）；写 food-12 自身账＋flag 开 ⇒ **非 hit** | PASS |
| L4 | flag 开且某资源无账时回退**先验**（0.0 / INF），**不等于**被污染的全局值 0.8137 | PASS |
| L5 | 含 `@eid` 键的 ParamStore `to_dict/from_dict` 往返逐位，且两资源读数各自保持 | PASS |
| L6 | flag 开/关两态下 `tighten` 单调性（lo 0.6 不被 0.4 拉低、被 0.8 抬高）、`TOL==1e-9`、三值形状（hit/ambiguous/miss 均可达）全部成立 | PASS |
| **变异自检** | M1 把 `_edge_key` 改成恒返回原键 ⇒ L2 隔离被破（检出）；M2 回退读全局账 ⇒ 与先验不等（检出） | **PASS（锁非恒真）** |

### 三·补 两处测试夹具自伤（如实披露，非实现漂移）

首跑 2 项 FAIL，**均为我写的夹具错，不是 src 漂移**，已修后全过：
1. **L1**：夹具 anchor 的 `log` 写 `"contract"` 而基准捕获用 `"baseline"` ⇒ `store_dict` 差在**溯源字段**而非语义。修法：夹具按基准同名同 note 构造。
2. **L6**：夹具只给 hit 账未给 miss 账 ⇒ ambiguous 带不存在。**顺带查明一项既有行为**：无 miss 账时 `gate_edges` 的 miss 边界经 `Param.value()` 回退 **0.0**（mechanism.py:76 的 `value()` 末支），故任何 d>0 都判 miss。**这是改动前就有的行为，本 flag 未改变它**；L1 的 36 例已把该行为逐位锁住。

## 四、变体锚（语义对照，非逐位对账）

1609 §五已预声明：scripts 层 W5C 变体与 src chain 是**两套装置**，本锚只验语义。

| 见证 | 读数 | 判定 |
|---|---|---|
| **A** 全局账＋flag 关 | hit_edge 0.8137，food-10（真 r=0.603）判 `hit` | **误认证复现** ✅ |
| **B** 同证据写 food-12 自身账＋flag 开 | food-10 的 hit_edge 回退 0.0，判 `ambiguous` | **误认证切除** ✅ |
| **C** food-10 自身证据 lo=0.7＋flag 开 | hit_edge 0.7，判 `hit` | **自身证据仍认证（非弃权）** ✅ |

`anchor_pass = True`（三项合取）。

### 四·补 合成扫格投降比 0.609 的诚实定性（**不得与 1587 的 1.008 相比**）

我另跑了 80 格合成扫格（own_lo × other_lo × d），得 cert_global 46 / cert_perres 28，**投降比 0.609 < 1**，global_overclaim_cells 11。

**必须明确**：该网格**只建模了「他资源证据抬高下界」这一条向上污染通道**，结构上**不可能**产生比值 >1——per-resource 账在此构造中只能减少认证。故：
- 这个 0.609 是**我的合成构造物的性质**，**不是对真实机制的证据**；
- **不构成对 1587「投降比 1.008–1.009（认证更多）」的反证**，两者装置与证据分布不同，不可比；
- 真实机制的非弃权证据仍以 **1587 三带实测**与本轮 **见证 C** 为准。

把它写在这里是为了**不隐藏一个看起来不利的数字**，同时不让它被误读成结论。

## 五、门禁与全量测试

**全量 pytest**：`exit 0`（无回归）。

**`run_all_gates.py --strict`**：9 项 **5 绿 4 红**，**4 红全为已知项，无新红**：

| 门 | 结果 |
|---|---|
| tests | **PASS** |
| replay | **PASS 400/400** episode logs verified and replayed cleanly |
| doc numbers | **PASS ALL CONSISTENT** |
| block vectors | **PASS**（files 30 / ok 55 / legacy 36 / violations 0） |
| symbols | **PASS** verdict symbol_gate_online |
| prereg criteria | **PASS**（docs≥1362 = 122；formalized 1 GREEN 3；回归自检 3/3 病理仍 RED） |
| registered artifacts | FAIL — **唯一 CHANGED = perturbations.py**（已知 CRLF，docs/859，待 owner） |
| axis-A identity | FAIL — 已知 anchor 词表缺口（docs/861，待 owner） |
| avoidable gaps | FAIL — 已知历史缺 `gaps_considered:` 行（待 owner） |
| strict digests | FAIL — 上一条级联 |

**时序诚实披露**：本次全量门禁运行期间我落盘了 docs/1608（W5F 测量当时已终态）。门禁 doc numbers 报 ALL CONSISTENT，未见假红。本件（1610）落盘在全量门禁**之后**，故文档敏感门（doc numbers / avoidable gaps）在本件落盘后**另行重跑核对**，读数见 §七。

## 六、边界（不得越过）

1. **默认值仍 False，基线未切换**。不得写「D7 已修复」「per-resource 账已上线」「基线已升级」。
2. **src 采纳不自动继承 scripts 层的统计结论**。1587 的「三带 133,677 认证 0 wrong」是 W5 世界探针装置的实测，**不是 src chain 学习器的实测**；本件只证语义保真与默认零漂移。
3. **σ=0.2 未测**；σ=0.10 的结论见 docs/1608（旗舰格 strict 已失守，n=12 才有 18 格）。
4. **健全性论证仍是 W1 per-resource 世界族专属**（先验 ≤ r_min ∧ 0.75·d_hit < r），不外推一般世界。
5. 合成扫格投降比 0.609 不得当作机制证据（§四·补）。
6. 未改冻结清单、未下调任何门槛、未改世界装置。

## 七、文档敏感门重跑（本件落盘后）

见本轮收口记录；若出现新红，先按 1435/1486 先例核是否为计数漂移假红，再定性。

## 八、下一步（属 owner 决策，不自行推进）

- **是否把 `PER_RESOURCE_GATE` 默认改 True**（即真正切换基线）：需另一次采纳预注册 ＋ 主线装置（p_body / stage13）上的实测，**本轮未测**。
- src chain 学习器上开 flag 的**存活/能力实测**尚未做——本轮只做契约与语义，未主张任何存活增益。