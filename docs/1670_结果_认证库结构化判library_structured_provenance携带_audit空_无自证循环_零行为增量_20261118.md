gaps_considered: none

> **编号**：1670（承 1669 预注册）。
> **性质**：结果文档。判 **S1_library_structured**。**认证库凭据化落地：agent 可审计自身改进机制的凭据，无自证循环，零行为增量。**

# 1670 — 结果：认证库自维护第一步判 **S1_library_structured**——五锁全过，两装置库 provenance 完整，audit() 空

- 日期：2026-11-18（真实本机日期）
- 预注册：docs/1669
- 产物：`src/viability_agi/chain/cert_library.py`＋`tests/test_cert_library_contract.py`（5 测全过）
- 授权：D-2026-11-18-01②(c)

---

## 一、判词

**`S1_library_structured`**（K1–K5 全过：默认两库覆盖现有门集合名单／audit 空／无 provenance 注册 raise／未知修复不认证／门集合 ⊆ 库名单）。

| 库 | 条目 | provenance |
|---|---|---|
| default_mech_library | coverage_explore | docs/1636–1639（四带）＋D-2026-11-17-04① |
| | advance_sim | docs/1615/1616（六锁）＋J2/K2 |
| default_curiosity_library | harvest_first | docs/1022/1023（五带）＋docs/1211/1212 |

## 二、意义与边界

1. **agent 现在能审计自己改进机制的凭据**（`is_certified`/`audit`）——库从裸集合升级为自描述注册表；这是「认证库自维护」的凭据层。
2. **认证外部性保持**：无 provenance 注册结构性 raise（K3），agent 只能读凭据不能铸造凭据；提名通道（采纳结果→候选提名→外部认证）是声明的下一步，本件未实现。
3. **零行为增量**：`is_certified ≡ name ∈ 裸集合`（K5 契约锁定）；裸集合→库查询的实际接线留待下一个行为可见件（防夹带）。
4. 零新带（结构采纳，docs/1609/1610 先例）；零默认改动。
