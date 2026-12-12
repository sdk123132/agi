# PROGRESS — 条件承接 RSI

> 更新时间：2026-12-01 23:55  
> 最高纲领：`00_CHARTER.md`

---

## 1. 当前状态

- C0–C6：**PASS**
- C7：**PASS（scoped）**：C7-1 族内 `C7_REPRESENTATION_PASS_SCOPED`（总增益 22.1）；C7-2 族外 `C7_GENERALIZATION_BOUNDED`（三族增益 0）
- C8：**PASS（scoped）**：C8-1 E1/E2/E3 族内 `C8_BRANCH_PASS_SCOPED`（总增益 11.103391 / 30.259432 / 28.484028）；C8-2 族外 `C8_GENERALIZATION_BOUNDED`；门级 `C8_GAIN_PASS_SCOPED`
- 当前单元：**C8-1 执行完成**（`docs/0038`）
- 下一单元：**C9-0 新表示假设预注册（须源自族外失败形状；先预注册后执行）**

---

## 2. 门状态

| 门 | 状态 | 关键结论 |
|---|---|---|
| C0 | PASS | 三臂可区分 |
| C1 | PASS | 歧义弃权、先验不压证据 |
| C2 | PASS | 负迁移抑制 |
| C3 | PASS | 严格正迁移 |
| C4 | PASS | 两代跨代承接 |
| C5 | PASS（边界） | G1 后饱和 |
| C5b | PASS（scoped） | B2 有理表示，总增益 33.95 |
| C6 | PASS（审计） | 三个族外世界增益全 0，`B2_GENERALIZATION_BOUNDED` |
| C7 | PASS（scoped） | C7-1 `rational_quad_v1` 族内增益 22.1；C7-2 族外 BOUNDED |
| C8 | PASS（scoped） | C8-1 E1/E2/E3 族内 `C8_BRANCH_PASS_SCOPED`（总增益 69.846851）；C8-2 族外 `C8_GENERALIZATION_BOUNDED` |

---

## 3. C7 结果（`docs/0036`）

C7-1 族内（世界由 `rational_quad_v1` 生成）：

| 世界 | RECEIVER-old | RECEIVER-new | 增益 |
|---|---:|---:|---:|
| `c7_quad_ratio_a` | 8.025 | 0.0 | 8.025 |
| `c7_quad_ratio_b` | 6.05 | 0.0 | 6.05 |
| `c7_quad_ratio_c` | 8.025 | 0.0 | 8.025 |

总增益 22.1；判词 `C7_REPRESENTATION_PASS_SCOPED`。

C7-2 族外（独立实现）：

| 世界 | 旧 MAE | 新 MAE | 增益 |
|---|---:|---:|---:|
| `c7_denom_shift_quad_world` | 7.777678571429 | 7.777678571429 | 0 |
| `c7_exp_shift_world` | 8.262249514597 | 8.262249514597 | 0 |
| `c7_sqrt_shift_world` | 10.690690672686 | 10.690690672686 | 0 |

判词 `C7_GENERALIZATION_BOUNDED`：族内通过不外推。

确定性：本地/云端 run1/run2/replication SHA `2c8cb49f0344bf5a1dc923f8d0bbdccee22cd3c40e685b9ea9d1dba667d9c7c4`；C7-2 本地/云端 SHA `0caf29ed940da7c0312d547b407f49a631b3e2218072aa26319169da7e2d3508`；本地与云端各 `139 passed`；历史 C5/B1/B2/C6 SHA 未漂移。

---

## 4. C6 结果（背景）

四份 SHA 相同：`22d1b0cedf4d624aabdeac9bca64e79a5ea65a6467bee08f122dcbf725f823ea`。三个族外世界增益全 0，判 `B2_GENERALIZATION_BOUNDED`（`docs/0033`）。

---

## 5. 边界

- C5b 仍是限定 PASS；
- C7 的族内通过（22.1）是**构造族内**证据，C7-2 已判族外 `BOUNDED`；
- 不证明开放域、通用表示、通用 RSI；
- B3–B8 未进入正式组合（首个通过即停，组合 `PASSED` 非 `EXHAUSTED`）；
- C6/C7 负结果不削弱 C0–C5。

---

## 6. 下一步

C8-0（须先预注册）：

1. 不再扩大有理族，也不新增族内生成世界刷同类增益；
2. 新表示只能来自 C7-2 的失败形状：指数 / 根式 / 分母平移；
3. 先预注册，再做族外验证；
4. 禁止用增加预算、增加候选数或加探针翻案；
5. 备选假设来源见 `exploratory/c7_0_alt_prereg_20261201/`（非正式，需重新预注册）。

---

## 7. 并发冲突更正（2026-12-01 22:25）

本轮收到陈旧任务快照（称 C5b-0 未开始、要求写 `docs/0023`）。实际仓库在 22:01–22:05 已由另一写者完成：

- C7-0 预注册 `docs/0035_预注册_C7_分母固定分子升一阶_2026-12-01.md`；
- C7-1/C7-2 执行 `docs/0036_结果_C7_族内增益与族外审计_2026-12-01.md`、`results/C7_*`；
- `gates.json` 的 C7 已置 `PASS`。

本会话在发现冲突前，于 22:16–22:20 另写了 5 假设预注册 `docs/0035_预注册_C7-0_新表示假设_2026-12-01.md`，并一度用陈旧快照覆盖了 `PROGRESS.md` 与 `auto-state.json`。更正如下：

- 该 5 假设预注册**不构成 C7 判词**，已移入 `exploratory/c7_0_alt_prereg_20261201/PREREG_H1-H5.md`，不占用正式编号；
- `docs/0035_预注册_C7_分母固定分子升一阶`、`docs/0036`、`results/C7_*`、`gates.json`（C7 PASS）**均未改动**；
- `PROGRESS.md` 与 `auto-state.json` 已回填到真实状态（C7 完成，下一单元 C8-0）；
- `logs/automation/iterations.jsonl` 只追加，未删除历史行；
- 未重跑 C5、未重跑 28.17% 扫描、未执行 B3–B8、未覆盖 `docs/0023`/`docs/0025`。

---

## 8. C8-0 预注册完成（2026-12-01）

- 文档：`docs/0037_预注册_C8_族外失败形状新表示_2026-12-01.md`（新编号，未改 `0023/0025/0035/0036`）；
- 来源：C7-2 失败形状 F8 分母平移 / F9 指数 / F10 根式；F11（族内≠族外）强制 C8-2 审计；
- 冻结 3 条表示（顺序固定，不得新增第 4 条）：
  - E1 `exp_basis_v1`：`y = a·e^(−λx) + b`，`λ ∈ {−1,−0.5,0.5,1,2}`；
  - E2 `sqrt_basis_v1`：`y = a·√(x+c) + b`，`c ∈ {1,2,3}`；
  - E3 `pole_shift_v1`：`y = (x²+bx+c)/(x+d)`，`d ∈ {2,3,4}`；
- 每条 3 个全新世界（共 9 个）+ C8-2 交叉矩阵与统一族外三世界；
- 解析预测（仅推导，未执行）：E1 总增益 11.103391；E2 30.259432；E3 28.484028；C8-2 预期 `C8_GENERALIZATION_BOUNDED`；
- 推导工件（探索性、非判词）：`exploratory/c8_0_prereg_derivation_20261201/`；
- 本轮未执行 C8-1，未改 `gates.json`（无 C8 门），未重跑 C5/B3–B8/C7，未触碰 13 号项目。

---

## 9. C5b 陈旧快照对账（2026-12-02）

本轮收到**陈旧任务快照**（称当前单元为 `C5b-0 表示扩展预注册`，要求写 `docs/0023`）。经只读核验，真实状态与快照不符，按“结果只追加、不覆盖历史”处理，**未改写任何历史文档**：

- `docs/0023_预注册_C5b_表示扩展_2026-12-01.md`（SHA-256 `af1534d4…9248`）与 `docs/0025_预注册_C5b_表示扩展组合_2026-12-01.md`（SHA-256 `dcc91e79…abf3`）**已存在并冻结 B1–B8**；
- C5b 已由 B2 `rational_linear_v1` 判定 `C5B_GAIN_PASS_SCOPED`（总增益 33.95，`docs/0029`；`results/c5b_portfolio_ledger.json` verdict `PASSED`，B1 `C5B_NO_GAIN / AMBIGUOUS_VARIANT_SET`），`gates.json` C5b 已 `PASS`；
- 项目实际已推进至 **C8-0**（`docs/0037`）；真实下一单元为 **C8-1a**（实现 `c8_design` / `experiment_c8` + 独立复现 + 契约测试 + 本地双跑），**非 C5b-0**。

冻结工件 SHA 只读复核（全部与历史值一致，未漂移）：

| 工件 | SHA-256 | 结果 |
|---|---|---|
| C5 run1/run2/replication | `ccb0672c…d286` | 一致 |
| C5b B1 run1/run2/replication | `5122d324…8f376` | 一致 |
| C5b B2 cloud run1/run2/replication | `a0de652e…476f9` | 一致 |
| C6 generalization run1 | `22d1b0ce…23ea` | 一致 |
| C7 run1/run2/replication | `2c8cb49f…c7c4` | 一致 |
| C7 out_of_family | `0caf29ed…3508` | 一致 |

测试：`139 passed`（`python -m pytest -q`，与历史基线一致）。本轮未重跑 C5、未重跑 28.17% 扫描、未执行 B3–B8、未改 `gates.json`、未覆盖 `docs/0023/0025`、未触碰 13 号项目。

判词：`SNAPSHOT_RECONCILED_NO_OVERWRITE`。

---

## 10. C5b 陈旧快照第二次对账（2026-12-02）

本轮再次收到同一陈旧任务快照（称当前为 C5b 第一轮，要求写 `docs/0023_..._表示扩展组合_...` 冻结 8 条分支）。经只读核验，与仓库真实状态冲突，按“结果只追加、不覆盖历史”处理，**未改写任何历史文档、未新增第 9 条分支、未执行 B3–B8**。

- 真实状态：`docs/0023`（框架+B1）与 `docs/0025`（8 分支组合宪法）**已存在并冻结 B1–B8**；任务所称“表示扩展组合”实为 `docs/0025`，无需也无法另写；
- C5b 组合：`results/c5b_portfolio_ledger.json` 判词 `PASSED`；B1=`C5B_NO_GAIN / AMBIGUOUS_VARIANT_SET`，B2=`C5B_GAIN_PASS_SCOPED`（总增益 33.95）；B3–B8 因 `docs/0025 §8.1` 停规则未运行（合法结果，不是遗漏）；
- 项目实际已推进至 C8-0（`docs/0037`），真实下一单元 **C8-1a**（实现 `c8_design`/`experiment_c8`+复现+契约测试+本地双跑）；
- 冻结 SHA 只读复核（未漂移）：`docs/0023`=`af1534d4…9248`，`docs/0025`=`dcc91e79…abf3`；测试 `139 passed`（anaconda python，`python -m pytest -q`）。

本轮未重跑 C5 / 28.17% 扫描、未执行 B3–B8、未改 `gates.json`、未覆盖 `docs/0023/0025`、未触碰 13 号项目。判词：`SNAPSHOT_RECONCILED_NO_OVERWRITE`。

---

## 11. C8-1 执行完成（2026-12-02）

- 结果文档：`docs/0038_结果_C8_族内增益与族外审计_2026-12-02.md`；预注册 `docs/0037`（未改）；
- 实现：`src/conditional_receiver/c8_design.py`、`experiment_c8.py`、`experiment_c8_replication.py`（独立复现）、`experiment_c8_out_of_family.py`（C8-2 独立审计）、`scripts/c8_round.py`、`tests/test_c8_design.py`；契约测试先红后绿；
- 三条表示（顺序固定）：E1 `exp_basis_v1`、E2 `sqrt_basis_v1`、E3 `pole_shift_v1`；各 3 个全新世界，共 9 个；六列、每臂探针 ≤1、同预算/同信息/同评价器；
- **判词**：
  - E1/E2/E3 均 `C8_BRANCH_PASS_SCOPED`，总增益 `11.103391 / 30.259432 / 28.484028`（`RECEIVER-new` MAE 全 0）；
  - 组合 `C8_PORTFOLIO_PASSED_SCOPED`（三支 pass + 交叉矩阵无回归）；
  - C8-2 族外 `C8_GENERALIZATION_BOUNDED`（交叉矩阵 18 格 + 统一族外三世界 9 格增益全 0）；
  - 门级 `C8_GAIN_PASS_SCOPED`；`gates.json` C8 `PASS`（scoped）；
- **确定性**：run1/run2/replication 本地/云端同 SHA `b7c90c8e95420bed129377feed46b728918d9c8edfb78f2919e8d878d08d9ea9`；C8-2 本地/云端同 SHA `11a2b81ed3d3af982265f8b4882456f36946f7776be37441d8fe3342271bc40f`；本地 `149 passed`、云端 `149 passed`；历史 C5/B1/B2/C6/C7-1/C7-2 SHA 全部未漂移；
- **边界**：C8-1 的通过是**构造族内**证据，族外判 `BOUNDED`，与 C6/C7 同型，不外推开放域；不改 C5b/C6/C7 判词；只追加，未覆盖历史、未触碰 13 号项目。

---

## 12. C8-1a 陈旧快照第三次对账（2026-12-02，只读重算核验）

本轮任务快照称当前单元为 **C8-1a**（要求实现 `c8_design`/`experiment_c8`/复现/契约测试并双跑）。经只读核验，**该单元已完成**（`docs/0038`、`results/C8_*` 十个工件、`gates.json` C8 PASS scoped），按「以 docs/0037 与 gates 为真、登记漂移、不覆盖历史」处理。这是本项目继 2026-12-01 22:25、2026-12-02 09:40、2026-12-02 10:30 之后**第四次**陈旧快照。

本轮做的是**只读重算核验**（不写 `results/`、不重跑云端）：

1. **独立重算**（`exploratory/c8_verify_recompute_20261202/recompute.py`，临时目录、不改任何现有结果文件）：`build_result()` 两次构建 + `replicate()` 独立复现 + `audit()` 族外审计全部相等；主结果 SHA `b7c90c8e95420bed129377feed46b728918d9c8edfb78f2919e8d878d08d9ea9`、审计 SHA `11a2b81ed3d3af982265f8b4882456f36946f7776be37441d8fe3342271bc40f`，与冻结工件**逐字节一致**；
2. **判词重算一致**：E1/E2/E3 `C8_BRANCH_PASS_SCOPED`（总增益 11.103391 / 30.259432 / 28.484028）、C8-2 `C8_GENERALIZATION_BOUNDED`、门级 `C8_GAIN_PASS_SCOPED`；
3. **本地全量 pytest**：`149 passed`（anaconda Python 3.13.9）；
4. **云端证据**：`results/C8_cloud_*` 五个文件在库，SHA 与本地一致（`b7c90c8e…`/`11a2b81e…`）；
5. **历史 SHA 未漂移**：C5/B1/B2/C6/C7-1/C7-2 六组冻结 SHA 复核一致。

本轮未重跑 C5/C5b、未写 `docs/0023`、未改 `gates.json`（C8 已 PASS，无需补 OPEN）、未重写任何 `results/` 工件、未触碰 13 号项目。判词：`SNAPSHOT_STALE_VERIFIED_APPEND_ONLY`。报告：`exploratory/c8_verify_recompute_20261202/recompute_report.json`。

真实下一单元：**C9-0 新表示假设预注册**（须源自 C8-2 族外失败形状，先预注册后执行）。