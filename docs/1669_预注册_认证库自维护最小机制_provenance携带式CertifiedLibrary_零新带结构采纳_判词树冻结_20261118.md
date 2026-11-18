gaps_considered: 考虑过的替代方案——(a)让 agent 用自身采纳结果给自己认证修复（自证循环）：拒绝，认证必须来自外部多带预注册证据，agent 自评只能产生「提名」不能产生认证——本件明确不实现提名通道（声明为下一步）；(b)把库做成可变并在运行中增删：拒绝，库的变更只能随外部认证文档走（预注册+多带），运行时变动等于绕过认证；(c)只对 MechAgent 装 provenance：拒绝，②a 已把结构扩到 CuriosityAgent，两个装置的库一起升级；(d)不落地只写设计文档：拒绝，D-2026-11-18-01②(c) 授权最小机制落地；本件零行为增量的结构改造（契约+语义锚，docs/1609/1610 零新带采纳先例）。

> **编号**：1669（docs_cursor 现为 1668）。
> **授权**：D-2026-11-18-01②(c)（认证库自维护最小机制）。
> **性质**：预注册＋结构实现。**先落盘再接线**。零新带（结构采纳：契约+语义锚，docs/1609/1610 先例）、零默认值改动、零行为增量。

# 1669 — 预注册：认证库自维护第一步——provenance 携带式 CertifiedLibrary（agent 可审计自己的改进机制凭据）

- 日期：2026-11-18（真实本机日期）
- 前序：1648–1657/1665–1666（RSI 三件＋跨装置）、1609/1610（零新带结构采纳先例）。

## 一、目的与防循环边界

RSI 闭环的自采纳门目前查裸集合（`CERTIFIED_FIXES`/`CERTIFIED_FIXES_V2`/`CERTIFIED_FIXES_C`）。自维护的第一步不是让库可变，而是**让库自带凭据**：每条修复携带其认证 provenance（证据 docs、带、认证线、装置域），采纳门升级为「触发 ∧ 库内 ∧ **凭据完整**」。**认证本身保持外部性**（多带预注册证据）；agent 只能**审计凭据**、不能**铸造凭据**——无自证循环。缺 provenance 的注册直接 raise（结构性禁止自认证）。

## 二、实现（src，零行为增量）

- 新增 `src/viability_agi/chain/cert_library.py`：`LibraryEntry`（fix/provenance_docs/bands/certified_by/device）＋`CertifiedLibrary`（register/is_certified/audit）＋`default_mech_library()`（coverage_explore←1636–1639；advance_sim←1615/1616）＋`default_curiosity_library()`（harvest_first←1022/1023）。
- **接线（本件只读不改判定）**：门集合与库的 certified 名单**契约锁定一致**（K5）——即 `is_certified(name)` ≡ `name in 裸集合`；实际把两处裸集合替换为库查询**留待下一个行为可见件**（避免本件夹带行为变更；本件先立结构与契约）。
- audit()＝凭据不完整条目列表（健康库必须为空）；无 provenance 注册 raise。

## 三、契约（冻结，tests/test_cert_library_contract.py）

```
K1 默认两库完整覆盖现有门集合名单
K2 audit() 为空（健康库）
K3 无 provenance 注册 raise（禁止自认证）
K4 未知修复 is_certified=False（跨装置不串库）
K5 门集合 ⊆ 库 certified 名单（接线安全前置）
```

## 四、判词树（冻结）

```
S1_prereg_violation   预注册未先落盘
S1_contract_fail      任一契约锁 FAIL
S1_library_structured 五锁全过 ⇒ 库结构成立；agent 侧库自审计能力落地
```

## 五、可行性三件套
1. 效应量：结构改造，无统计效应；验证方式＝契约+audit 空断言。
2. 地板：K5 保证接线前等价。
3. 先验与真值距离：provenance 全部引用已入库的认证 docs；无世界真值。

## 六、诚实边界
本件不改变任何采纳判定（行为零增量）；「自维护」声明限定为「凭据可审计」——提名通道（agent 采纳结果→候选提名→外部认证）是声明的下一步，本件不实现；不声称完整 RSI。
